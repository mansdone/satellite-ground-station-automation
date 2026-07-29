from datetime import datetime, timedelta, timezone

from skyfield.api import load, wgs84, EarthSatellite

from config import OUTPUT_DIR, GROUND_STATION, PASS_SEARCH_HOURS
from utils import normalize_name


def _as_utc(dt):
    """Ensure a datetime is timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class SatelliteTracker:
    """
    Computes live azimuth / elevation for a satellite from its TLE, and
    predicts upcoming passes over the configured ground station.

    This replaces Gpredict's internal tracking maths with Skyfield
    (which uses the same SGP4 model), so our Python program can drive
    the rotator directly.
    """

    def __init__(self):
        self.ts = load.timescale()
        self.qth = wgs84.latlon(
            GROUND_STATION["latitude"],
            GROUND_STATION["longitude"],
            elevation_m=GROUND_STATION["elevation_m"],
        )
        self._index = self._build_index()

    # ------------------------------------------------------------------
    # TLE loading
    # ------------------------------------------------------------------
    def _build_index(self):
        """Map normalized name (and filename) -> EarthSatellite."""
        index = {}
        for path in sorted(OUTPUT_DIR.glob("*.tle")):
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) < 3:
                continue
            name, l1, l2 = lines[0].strip(), lines[1].strip(), lines[2].strip()
            sat = EarthSatellite(l1, l2, name, self.ts)
            # index by satellite name and by filename stem, so both
            # "ISS ZARYA" and "ISS_ZARYA.tle" resolve correctly
            index.setdefault(normalize_name(name), sat)
            index[normalize_name(path.stem)] = sat
        return index

    def list_satellites(self):
        return sorted({sat.name for sat in self._index.values()})

    def all_satellites(self):
        """Return the unique EarthSatellite objects, de-duplicated by name."""
        unique = {}
        for sat in self._index.values():
            unique.setdefault(sat.name, sat)
        return list(unique.values())

    def resolve(self, query):
        """Find a satellite by name or TLE filename (fuzzy)."""
        key = normalize_name(query)
        if key in self._index:
            return self._index[key]
        for k, sat in self._index.items():
            if key and key in k:
                return sat
        return None

    # ------------------------------------------------------------------
    # Live look angles
    # ------------------------------------------------------------------
    def look_angles(self, sat, when=None):
        """
        Return (azimuth_deg, elevation_deg, range_km) for the satellite
        at 'when' (a UTC datetime), or right now if 'when' is None.
        """
        t = self.ts.now() if when is None else self.ts.from_datetime(_as_utc(when))
        topocentric = (sat - self.qth).at(t)
        el, az, dist = topocentric.altaz()
        return az.degrees, el.degrees, dist.km

    # ------------------------------------------------------------------
    # Pass prediction
    # ------------------------------------------------------------------
    def next_passes(self, sat, hours=PASS_SEARCH_HOURS, min_elevation=0.0, limit=5):
        """
        Return a list of upcoming passes. Each pass is a dict with
        'aos', 'culmination', 'los' (UTC datetimes) and 'max_el' (deg).
        """
        t0 = self.ts.now()
        t1 = self.ts.from_datetime(
            datetime.now(timezone.utc) + timedelta(hours=hours)
        )
        times, events = sat.find_events(
            self.qth, t0, t1, altitude_degrees=min_elevation
        )

        passes = []
        current = {}
        for t, event in zip(times, events):
            when = t.utc_datetime()
            if event == 0:            # rise  (AOS)
                current = {"aos": when}
            elif event == 1:          # culmination (max elevation)
                _, el, _ = self.look_angles(sat, when)
                current["culmination"] = when
                current["max_el"] = el
            elif event == 2:          # set  (LOS)
                current["los"] = when
                if "aos" in current:
                    passes.append(current)
                current = {}
            if len(passes) >= limit:
                break
        return passes

    def next_pass(self, sat, min_elevation, hours=PASS_SEARCH_HOURS):
        """
        The single next pass for one satellite above `min_elevation`,
        as {sat, aos, los, max_el} (UTC datetimes), or None if it has no
        such pass in the look-ahead window.

        If the satellite is already above the elevation at this instant,
        the pass is treated as in-progress (aos = now).
        """
        t0 = self.ts.now()
        now = datetime.now(timezone.utc)
        t1 = self.ts.from_datetime(now + timedelta(hours=hours))
        times, events = sat.find_events(
            self.qth, t0, t1, altitude_degrees=min_elevation
        )

        _, el_now, _ = self.look_angles(sat)
        if el_now >= min_elevation:                 # pass in progress
            for t, ev in zip(times, events):
                if ev == 2:                         # next set below the floor
                    return {"sat": sat, "aos": now,
                            "los": t.utc_datetime(), "max_el": el_now}
            return None

        aos = los = None
        max_el = 0.0
        for t, ev in zip(times, events):
            when = t.utc_datetime()
            if ev == 0 and aos is None:
                aos = when
            elif ev == 1 and aos is not None:
                _, cel, _ = self.look_angles(sat, when)
                max_el = cel
            elif ev == 2 and aos is not None:
                los = when
                break
        if aos and los:
            return {"sat": sat, "aos": aos, "los": los, "max_el": max_el}
        return None

    def upcoming_passes(self, min_elevation, hours=PASS_SEARCH_HOURS):
        """
        The next pass for EVERY watched satellite above `min_elevation`,
        sorted by AOS. This is the 'what will I see next, and when' list.
        """
        schedule = []
        for sat in self.all_satellites():
            p = self.next_pass(sat, min_elevation, hours)
            if p:
                schedule.append(p)
        schedule.sort(key=lambda p: p["aos"])
        return schedule
