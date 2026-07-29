import os
from pathlib import Path
from datetime import timezone, timedelta

# ==========================================================
# BASE PROJECT DIRECTORY
# ==========================================================

BASE_DIR = Path(__file__).resolve().parent

# ==========================================================
# SATNOGS CONFIGURATION
# ==========================================================

SATNOGS_URL = "https://db.satnogs.org/api/tle/?format=json"

# ==========================================================
# CACHE DIRECTORY
# Stores the downloaded SatNOGS JSON database
# ==========================================================

CACHE_DIR = BASE_DIR / "cache"
CACHE_DIR.mkdir(exist_ok=True)

JSON_FILE = CACHE_DIR / "satellites.json"

# ==========================================================
# LOG DIRECTORY
# Stores execution reports
# ==========================================================

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

# ==========================================================
# OUTPUT DIRECTORY
#
# IMPORTANT:
# If your professor already has a tle_2project directory,
# simply change the path below to point to it.
#
# Example (Ubuntu):
#
# OUTPUT_DIR = Path("/home/professor/Gpredict/tle_2project")
#
# Example (Windows):
#
# OUTPUT_DIR = Path(r"C:\Users\Professor\Documents\tle_2project")
#
# ==========================================================

OUTPUT_DIR = BASE_DIR / "tle_2project"

OUTPUT_DIR.mkdir(exist_ok=True)

# ==========================================================
# INPUT FILES
# ==========================================================

SATELLITE_LIST_FILE = BASE_DIR / "satellites.txt"

ALIASES_FILE = BASE_DIR / "aliases.json"


# ==========================================================
# PHASE 2 : GPREDICT / ROTATOR AUTOMATION
# ==========================================================

# ----------------------------------------------------------
# GROUND STATION (QTH)
#
# IMPORTANT:
# Set these to match the ground station configured inside
# Gpredict (Edit -> Preferences -> Ground Stations) so that
# Python and Gpredict compute IDENTICAL azimuth / elevation.
#
# The default below is approximate for PES University,
# Bengaluru. Replace with your exact station coordinates.
# ----------------------------------------------------------

GROUND_STATION = {
    "name": "PES",
    "latitude": 12.9351,        # degrees North (+) / South (-)
    "longitude": 77.5350,       # degrees East (+)  / West  (-)
    "elevation_m": 900,         # metres above sea level
}

# ----------------------------------------------------------
# ROTATOR CONTROL (Hamlib rotctld)
#
# Python connects to a rotctld daemon over TCP and streams
# azimuth / elevation exactly like Gpredict's "Engage" does.
#
# For testing WITHOUT hardware, run the bundled simulator:
#     python fake_rotctld.py
#
# Or, once you install Hamlib, its real dummy rotator:
#     rotctld -m 1 -T 127.0.0.1 -t 4533
# ----------------------------------------------------------

ROTCTLD_HOST = "127.0.0.1"
ROTCTLD_PORT = 4533

# ----------------------------------------------------------
# SAFETY WINDOW
#
# The rotator is only commanded to follow a satellite while
# it stays inside this Az/El window. Outside it, the
# controller HOLDS (and parks). This is the software version
# of the manual "only track inside the safe range" rule.
#
# Tune to your antenna's mechanical limits / safe
# line-of-sight sector.
# ----------------------------------------------------------

SAFETY = {
    "min_elevation": 25.0,      # deg - HARD mechanical floor: never point the
                                #       dish below this (weight / balance limit)
    "max_elevation": 90.0,      # deg - upper elevation limit
    "az_min": 0.0,              # deg - allowed azimuth sector start
    "az_max": 360.0,            # deg - allowed azimuth sector end
    "park_az": 0.0,             # deg - where to park / idle
    "park_el": 25.0,            # deg - idle elevation also honours the 25° floor
}

# ----------------------------------------------------------
# TRACKING LOOP
# ----------------------------------------------------------

UPDATE_INTERVAL = 1.0           # seconds between rotator updates
PASS_SEARCH_HOURS = 24          # look-ahead window for pass prediction

# ----------------------------------------------------------
# DISPLAY TIME ZONE
#
# All operational displays (UI + `predict`) show times in this
# zone. India Standard Time is a fixed UTC+5:30 (no daylight
# saving), so a fixed offset is exact and needs no extra
# packages. Change here to run the station in another zone.
# ----------------------------------------------------------

DISPLAY_TZ = timezone(timedelta(hours=5, minutes=30), name="IST")
DISPLAY_TZ_LABEL = "IST"

# ----------------------------------------------------------
# GPREDICT DATABASE (for automatic TLE sync)
#
# Where this Gpredict install keeps its data. The portable
# Windows build stores it under the user's home as ~/gpredict,
# with the satellite database in the satdata/ subfolder
# (one <norad-catalog-number>.sat file per satellite).
#
# If your Gpredict data lives elsewhere, change this path.
# ----------------------------------------------------------

def _gpredict_candidates():
    """
    Every place a Gpredict install might keep its data, in priority order.
    Covers a normal Linux install, a Windows portable build, and the
    sandboxed Snap / Flatpak layouts (which hide it under their own tree).
    """
    home = Path.home()
    paths = []

    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        paths += [Path(xdg) / "Gpredict", Path(xdg) / "gpredict"]

    paths += [
        home / ".config" / "Gpredict",              # Linux, standard install
        home / ".config" / "gpredict",
        home / "gpredict",                          # Windows portable build
        home / "Gpredict",
        home / "snap" / "gpredict" / "current" / ".config" / "Gpredict",
    ]

    flatpak = home / ".var" / "app"                 # Flatpak sandbox
    if flatpak.is_dir():
        try:
            paths += sorted(flatpak.glob("*[Gg]predict*/config/[Gg]predict"))
        except OSError:
            pass

    return paths


GPREDICT_CANDIDATES = _gpredict_candidates()


def _find_gpredict_data_dir():
    """
    Locate Gpredict's data folder. It differs by platform / build:

        Linux  (normal install)  ~/.config/Gpredict
        Windows (portable build) ~/gpredict

    The first candidate that actually contains a satdata/ folder wins.
    If none is found, the TLE sync is skipped with a warning and
    tracking still runs normally (tracking reads tle_2project/, not
    Gpredict). To force a specific location, replace this with e.g.:

        GPREDICT_DATA_DIR = Path("/home/pesu/.config/Gpredict")
    """
    for path in GPREDICT_CANDIDATES:
        if (path / "satdata").is_dir():
            return path
    return GPREDICT_CANDIDATES[0]


GPREDICT_DATA_DIR = _find_gpredict_data_dir()
GPREDICT_SATDATA_DIR = GPREDICT_DATA_DIR / "satdata"