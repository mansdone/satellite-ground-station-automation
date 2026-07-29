from config import SAFETY


class SafetyController:
    """
    Decides whether it is safe to command the rotator to follow the
    satellite right now.

    This is the software equivalent of the manual rule described in the
    investigation report:

        If satellite enters safe range  -> Track
        If satellite exits  safe range  -> Stop

    The "safe range" is an azimuth / elevation window (mechanical limits
    or safe line-of-sight sector) defined in config.SAFETY.
    """

    def __init__(self, rules=None):
        self.rules = rules or SAFETY

    def evaluate(self, az, el):
        """
        Return (safe: bool, reason: str) for the given look angles.
        """
        r = self.rules

        if el < r["min_elevation"]:
            return False, f"elevation {el:.1f}° below min {r['min_elevation']:.1f}°"

        if el > r["max_elevation"]:
            return False, f"elevation {el:.1f}° above max {r['max_elevation']:.1f}°"

        if not self._az_allowed(az):
            return (
                False,
                f"azimuth {az:.1f}° outside sector "
                f"{r['az_min']:.0f}-{r['az_max']:.0f}°",
            )

        return True, "in safe range"

    def _az_allowed(self, az):
        az = az % 360.0
        lo = self.rules["az_min"] % 360.0
        hi = self.rules["az_max"] % 360.0
        if lo == hi:                 # full circle allowed
            return True
        if lo < hi:
            return lo <= az <= hi
        # wrapped sector, e.g. 300° .. 60°
        return az >= lo or az <= hi
