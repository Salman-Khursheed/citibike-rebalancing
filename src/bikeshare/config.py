"""Project paths and fixed settings, in one place.

Paths are built from this file's location, so they work no matter which
folder a script or the app is started from.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
ASSETS = ROOT / "app" / "assets"

# Citi Bike system data: September 2026 trips, five CSV parts (about 970 MB unzipped)
RAW_GLOB = "202609-citibike-tripdata_*.csv"
MONTH_START = "2026-09-01"
MONTH_END = "2026-10-01"

# Cleaning rules (notebook 03)
MAX_TRIP_MINUTES = 24 * 60
# Labor Day counts with weekends as a non-workday (notebook 04)
HOLIDAYS = ("2026-09-07",)
# "Morgan HCT Charging" is a charging location, not a public dock
EXCLUDED_STATIONS = ("1234.56",)

# Peaks (notebook 03 chart): morning 7:00-9:59, evening 16:00-18:59
AM_HOURS = (7, 8, 9)
PM_HOURS = (16, 17, 18)

# Role rule (notebook 04): wrong way on at least 80% of workdays, by at least 10 bikes on average
CONSISTENCY_PCT = 80
MIN_BIKES = 10

RUNS_EMPTY = "Runs empty"
FILLS_UP = "Fills up"
BALANCED = "Balanced / mixed"
ROLES = (RUNS_EMPTY, FILLS_UP, BALANCED)

# Extracts the app reads
STATIONS_PARQUET = ASSETS / "stations.parquet"
HOURLY_PARQUET = ASSETS / "hourly_profile.parquet"
SUMMARY_JSON = ASSETS / "summary.json"
MAX_ASSETS_MB = 10

# Live feed (GBFS 2.3). Official discovery URL, linked from https://citibikenyc.com/system-data.
# Data use: NYCBS Data Use Policy, https://citibikenyc.com/data-sharing-policy
GBFS_DISCOVERY = "https://gbfs.citibikenyc.com/gbfs/2.3/gbfs.json"
GBFS_TIMEOUT_S = 8
GBFS_LANGUAGE = "en"
# The 27 pilot stations, for the live page and the collector (written by the pipeline)
PILOT_JSON = ASSETS / "pilot_stations.json"
# The collector keeps only derived daily counts per pilot station, dated in New York time
COLLECTOR_TZ = "America/New_York"
