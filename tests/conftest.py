import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# app pages import the shared `ui` module from app/, as Streamlit does when it runs them
if str(ROOT / "app") not in sys.path:
    sys.path.insert(0, str(ROOT / "app"))

HEADER = (
    "ride_id,rideable_type,started_at,ended_at,start_station_name,start_station_id,"
    "end_station_name,end_station_id,start_lat,start_lng,end_lat,end_lng,member_casual"
)


def trip(rid, start, end, s_id, e_id, s_name="A", e_name="B"):
    where = "40.7,-74.0,40.7,-74.0"
    return f"{rid},classic_bike,{start},{end},{s_name},{s_id},{e_name},{e_id},{where},member"


@pytest.fixture
def trips_csv(tmp_path):
    """Six trips covering each cleaning rule."""
    rows = [
        trip("r1", "2026-09-02 08:00:00.000", "2026-09-02 08:10:00.000", "5980.1", "6000.20"),
        trip("r2", "2026-09-02 08:05:00.000", "2026-09-02 08:20:00.000", "5980.10", "6000.20"),
        trip("r3", "2026-08-31 23:50:00.000", "2026-09-01 00:05:00.000", "5980.10", "6000.20"),
        trip("r4", "2026-09-03 09:00:00.000", "2026-09-04 10:00:00.000", "5980.10", "6000.20"),
        trip(
            "r5",
            "2026-09-02 17:00:00.000",
            "2026-09-02 17:30:00.000",
            "HB103",
            "1234.56",
            e_name="Morgan HCT Charging",
        ),  # fmt: skip
        trip("r6", "2026-09-02 18:00:00.000", "2026-09-02 18:30:00.000", "6000.20", ""),
    ]
    path = tmp_path / "202609-citibike-tripdata_1.csv"
    path.write_text("\n".join([HEADER, *rows]) + "\n", encoding="utf-8")
    return path
