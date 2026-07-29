import threading
import time
from datetime import datetime, timezone

from config import (
    ROTCTLD_HOST,
    ROTCTLD_PORT,
    UPDATE_INTERVAL,
)
from tracker import SatelliteTracker
from rotator import RotatorController, RotatorError
from safety import SafetyController
from utils import fmt_hms


class TrackingEngine:
    """
    Autonomous ground-station controller.

    Watches every satellite in tle_2project/, finds the next one to rise
    above the safety elevation, tracks it across the sky by streaming
    azimuth / elevation to rotctld, parks the dish at LOS, then
    automatically advances to the next upcoming satellite -- forever.

    It is UI-agnostic: everything it does is reported through two
    callbacks, so the SAME engine drives the Tkinter window, a future web
    page, or the plain command line.

        log_callback(level, message)      # level: info/aos/los/track/hold/warn/error
        status_callback(status_dict)      # snapshot of the current situation
    """

    def __init__(self, log_callback=None, status_callback=None,
                 tracker=None, safety=None):
        self.tracker = tracker or SatelliteTracker()
        self.safety = safety or SafetyController()
        self.rotator = RotatorController(ROTCTLD_HOST, ROTCTLD_PORT)
        self.satellites = self.tracker.all_satellites()

        self._log_cb = log_callback or (lambda level, msg: print(f"[{level}] {msg}"))
        self._status_cb = status_callback or (lambda status: None)

        self._thread = None
        self._stop = threading.Event()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self):
        if self.is_running():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    # ------------------------------------------------------------------
    # Small helpers
    # ------------------------------------------------------------------
    def _log(self, level, msg):
        self._log_cb(level, msg)

    def _status(self, **kw):
        self._status_cb(kw)

    def _sleep(self, seconds):
        """Sleep that wakes up immediately when stop() is called."""
        end = time.time() + seconds
        while time.time() < end:
            if self._stop.is_set():
                return
            time.sleep(min(0.2, max(0.0, end - time.time())))

    @staticmethod
    def _now():
        return datetime.now(timezone.utc)

    def _park_safe(self):
        try:
            self.rotator.park(self.safety.rules["park_az"], self.safety.rules["park_el"])
        except (RotatorError, OSError):
            pass

    # ------------------------------------------------------------------
    # Scheduling
    # ------------------------------------------------------------------
    def _select_target(self):
        """Across all watched satellites, pick the earliest upcoming pass."""
        floor = self.safety.rules["min_elevation"]
        best = None
        for sat in self.satellites:
            try:
                p = self.tracker.next_pass(sat, floor)
            except Exception as e:
                self._log("warn", f"pass calc failed for {sat.name}: {e}")
                continue
            if p and (best is None or p["aos"] < best["aos"]):
                best = p
        return best

    # ------------------------------------------------------------------
    # Main loop
    # ------------------------------------------------------------------
    def _connect_rotator(self, attempts=30, delay=2):
        """
        Connect to rotctld, retrying for ~1 minute.

        This makes start-up order not matter: if the rotator daemon (or
        the simulator) is started a moment later, the engine picks it up
        instead of failing outright.
        """
        for attempt in range(1, attempts + 1):
            if self._stop.is_set():
                return False
            try:
                self.rotator.connect()
                return True
            except OSError as e:
                if attempt == 1:
                    self._log("warn",
                              f"rotctld not reachable at {ROTCTLD_HOST}:{ROTCTLD_PORT} "
                              f"— waiting for it. Start it with: "
                              f"python3 fake_rotctld.py   ({e})")
                    self._status(state="WAITING", target="rotctld…")
                self._sleep(delay)

        self._log("error",
                  f"Gave up: nothing listening on {ROTCTLD_HOST}:{ROTCTLD_PORT}. "
                  f"Start the rotator daemon, then press Start again.")
        self._status(state="ERROR", target="—")
        return False

    def _reconnect_rotator(self, attempts=15, delay=2):
        """Try to re-establish a dropped link (~30s) without giving up early."""
        for _ in range(attempts):
            if self._stop.is_set():
                return False
            try:
                self.rotator.reconnect()
                return True
            except OSError:
                self._sleep(delay)
        return False

    def _run(self):
        if not self._connect_rotator():
            return

        floor = self.safety.rules["min_elevation"]
        self._log("info", f"Engine started. Watching {len(self.satellites)} "
                          f"satellites, elevation floor {floor:.0f}°.")

        try:
            while not self._stop.is_set():
                target = self._select_target()
                if not target:
                    self._log("warn", f"No pass above {floor:.0f}° in the next "
                                      f"{PASS_SEARCH_HOURS}h. Rescanning in 60s.")
                    self._status(state="IDLE", target="—",
                                 watched=len(self.satellites))
                    self._sleep(60)
                    continue
                self._track_pass(target)
        finally:
            self._park_safe()
            self.rotator.close()
            self._log("info", "Engine stopped. Rotator parked and disconnected.")
            self._status(state="STOPPED", target="—")

    def _track_pass(self, target):
        sat = target["sat"]
        aos, los = target["aos"], target["los"]

        self._log("info", f"NEXT ► {sat.name}   AOS {fmt_hms(aos)} → LOS {fmt_hms(los)} "
                          f"IST   (max el {target['max_el']:.0f}°)")

        # Wait for AOS (satellite still climbing toward the floor)
        while not self._stop.is_set() and self._now() < aos:
            secs = int((aos - self._now()).total_seconds())
            self._status(state="WAITING", target=sat.name,
                         next_aos=fmt_hms(aos), countdown=secs,
                         watched=len(self.satellites))
            self._sleep(1)
        if self._stop.is_set():
            return

        # Track until LOS
        self._log("aos", f"AOS ► now tracking {sat.name}")
        while not self._stop.is_set() and self._now() < los:
            az, el, rng = self.tracker.look_angles(sat)
            safe, reason = self.safety.evaluate(az, el)
            try:
                if safe:
                    self.rotator.set_position(az, el)
                    self._status(state="TRACKING", target=sat.name,
                                 az=az, el=el, rng=rng, next_los=fmt_hms(los))
                    self._log("track", f"{sat.name:<16} az={az:6.1f}°  "
                                       f"el={el:5.1f}°  range={rng:6.0f} km")
                else:
                    self._status(state="HOLD", target=sat.name, az=az, el=el)
                    self._log("hold", f"{sat.name:<16} HOLD  el={el:5.1f}° ({reason})")
            except (RotatorError, OSError) as e:
                # The rotator link dropped mid-pass (daemon restarted, cable
                # glitch…). Never let that kill the engine — report it, try
                # to re-establish the link, and carry on with the pass.
                self._log("warn", f"rotator link lost: {e} — reconnecting…")
                self._status(state="RECONNECTING", target=sat.name)
                if self._reconnect_rotator():
                    self._log("info", "rotator link restored — resuming tracking.")
                else:
                    self._log("error", "could not restore rotator link; "
                                       "stopping. Restart the rotator daemon, "
                                       "then press Start again.")
                    self._status(state="ERROR", target="—")
                    return
            self._sleep(UPDATE_INTERVAL)

        if self._stop.is_set():
            return                     # stopped by user; _run() will park & clean up
        self._log("los", f"LOS ► {sat.name} complete. Parking, then next satellite.")
        self._park_safe()
