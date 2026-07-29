import re

from config import DISPLAY_TZ


def fmt_hms(dt):
    """Format a datetime as HH:MM:SS in the display time zone (IST)."""
    return dt.astimezone(DISPLAY_TZ).strftime("%H:%M:%S")


def fmt_dt(dt):
    """Format a datetime as YYYY-MM-DD HH:MM:SS in the display zone (IST)."""
    return dt.astimezone(DISPLAY_TZ).strftime("%Y-%m-%d %H:%M:%S")


def normalize_name(name: str) -> str:
    """
    Normalize satellite names so that different naming
    conventions can still be matched.
    """

    # Remove leading "0 " if present
    name = re.sub(r"^0\s+", "", name)

    # Remove anything inside brackets
    name = re.sub(r"\(.*?\)", "", name)

    # Replace hyphens and underscores with spaces
    name = name.replace("-", " ")
    name = name.replace("_", " ")

    # Remove extra spaces
    name = " ".join(name.split())

    # Convert to uppercase
    name = name.upper()

    return name