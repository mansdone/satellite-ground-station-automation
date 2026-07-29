import argparse
import sys
import time
from datetime import datetime, timezone

# Make emoji / degree symbols safe on any Windows console (cp1252, etc.)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from config import (
    ROTCTLD_HOST,
    ROTCTLD_PORT,
    UPDATE_INTERVAL,
    SAFETY,
    GROUND_STATION,
)
from tracker import SatelliteTracker
from rotator import RotatorController, RotatorError
from utils import fmt_dt
from safety import SafetyController


# ----------------------------------------------------------------------
# Sub-commands
# ----------------------------------------------------------------------
def cmd_list(tracker):
    print("\nAvailable satellites (from tle_2project/):\n")
    for name in tracker.list_satellites():
        print(f"  • {name}")


def cmd_pos(tracker, query):
    """Instantaneous look angles — the clean way to cross-check Gpredict."""
    sat = tracker.resolve(query)
    if not sat:
        print(f"❌ Satellite not found: {query!r}  (try:  python track.py list)")
        return

    when = datetime.now(timezone.utc)
    az, el, rng = tracker.look_angles(sat, when)

    print(f"\n{sat.name}   @ {when.strftime('%Y-%m-%d %H:%M:%S')} UTC\n")
    print(f"  Azimuth   : {az:7.2f}°")
    print(f"  Elevation : {el:7.2f}°")
    print(f"  Range     : {rng:7.0f} km")
    print(
        "\nCompare these to Gpredict's live info panel for the SAME satellite\n"
        "at the SAME moment (Gpredict shows UTC). They should match to ~0.1°."
    )


def cmd_predict(tracker, query, hours):
    sat = tracker.resolve(query)
    if not sat:
        print(f"❌ Satellite not found: {query!r}  (try:  python track.py list)")
        return

    print(f"\nNext passes for {sat.name} over {GROUND_STATION['name']}  (times in IST):\n")
    # AOS/LOS use the 0° horizon, matching Gpredict's definition, so the
    # times are directly comparable. (The 10° safety limit is applied
    # separately, only while live-tracking.)
    passes = tracker.next_passes(sat, hours=hours, min_elevation=0.0)
    if not passes:
        print("  No passes above the horizon in the search window.")
        return

    for i, p in enumerate(passes, 1):
        print(
            f"  Pass {i}:  AOS {_fmt(p.get('aos'))}"
            f"  ->  LOS {_fmt(p.get('los'))}"
            f"   (max elevation {p.get('max_el', 0.0):.1f}°)"
        )


def cmd_track(tracker, query, once=False):
    sat = tracker.resolve(query)
    if not sat:
        print(f"❌ Satellite not found: {query!r}  (try:  python track.py list)")
        return

    safety = SafetyController()
    rotator = RotatorController(ROTCTLD_HOST, ROTCTLD_PORT)

    try:
        rotator.connect()
    except OSError as e:
        print(f"❌ Could not connect to rotctld at {ROTCTLD_HOST}:{ROTCTLD_PORT}")
        print("   Start the simulator first, in another terminal:")
        print("       python fake_rotctld.py")
        print(f"   ({e})")
        return

    print(f"\n🛰  Tracking {sat.name}   (Ctrl+C to stop)\n")

    tracking = False
    try:
        while True:
            az, el, rng = tracker.look_angles(sat)
            safe, reason = safety.evaluate(az, el)

            if safe:
                rotator.set_position(az, el)
                tracking = True
                print(
                    f"  ➜ TRACK  az={az:6.1f}°  el={el:5.1f}°  range={rng:7.0f} km"
                )
            else:
                if tracking:
                    # just left the safe range -> park the antenna
                    rotator.park(SAFETY["park_az"], SAFETY["park_el"])
                    tracking = False
                print(
                    f"  ⏸ HOLD   az={az:6.1f}°  el={el:5.1f}°  ({reason})"
                )

            if once:
                break
            time.sleep(UPDATE_INTERVAL)

    except KeyboardInterrupt:
        print("\n⏹  Stopped by user. Parking rotator...")
        try:
            rotator.park(SAFETY["park_az"], SAFETY["park_el"])
        except RotatorError:
            pass
    finally:
        rotator.close()
        print("🔌 Disconnected.")


def _run_engine_until_interrupt():
    from engine import TrackingEngine
    engine = TrackingEngine()
    engine.start()
    try:
        while engine.is_running():
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\nStopping…")
        engine.stop()


def cmd_auto():
    """Autonomous multi-satellite tracking, headless (no GUI)."""
    print("Starting autonomous tracker (Ctrl+C to stop)…\n")
    _run_engine_until_interrupt()


def cmd_day():
    """Full daily automation, headless: refresh TLEs + sync Gpredict, then track."""
    from pipeline import DailyPipeline

    if not DailyPipeline().run():
        print("\nAborted — SatNOGS unreachable. Tracking NOT started.")
        return
    print("\nStarting autonomous tracker (Ctrl+C to stop)…\n")
    _run_engine_until_interrupt()


def _fmt(dt):
    if dt is None:
        return "         —         "
    return fmt_dt(dt)          # IST (see config.DISPLAY_TZ)


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Phase 2 - satellite tracking via Hamlib rotctld"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="list available satellites")

    p_pos = sub.add_parser("pos", help="show current Az/El/Range (to cross-check Gpredict)")
    p_pos.add_argument("satellite", help="satellite name, e.g. \"BLUEWALKER 3\"")

    p_pred = sub.add_parser("predict", help="show upcoming passes (no movement)")
    p_pred.add_argument("satellite", help="satellite name, e.g. \"ISS ZARYA\"")
    p_pred.add_argument("--hours", type=int, default=24, help="look-ahead window")

    p_track = sub.add_parser("track", help="live-track a satellite via rotctld")
    p_track.add_argument("satellite", help="satellite name, e.g. \"ISS ZARYA\"")
    p_track.add_argument(
        "--once", action="store_true", help="single update then exit (for testing)"
    )

    sub.add_parser("auto", help="autonomous tracking of all satellites (headless)")
    sub.add_parser("day", help="full daily automation: refresh TLEs + Gpredict, then track")

    args = parser.parse_args()

    if args.command == "auto":
        cmd_auto()
        return
    if args.command == "day":
        cmd_day()
        return

    tracker = SatelliteTracker()

    if args.command == "list":
        cmd_list(tracker)
    elif args.command == "pos":
        cmd_pos(tracker, args.satellite)
    elif args.command == "predict":
        cmd_predict(tracker, args.satellite, args.hours)
    elif args.command == "track":
        cmd_track(tracker, args.satellite, once=args.once)


if __name__ == "__main__":
    main()
