"""Read the raw trip CSVs and apply the cleaning rules from notebook 03.

Station IDs are labels, so they are always read as text: as numbers, `5980.10`
would silently become `5980.1`. The raw files do write some IDs with the
trailing zero dropped (`5980.1`), so IDs with exactly one decimal digit get a
`0` added back.
"""

import re
from pathlib import Path

import duckdb

from bikeshare import config

_ONE_DECIMAL = re.compile(r"^.*\.[0-9]$")


def normalize_station_id(station_id: str | None) -> str | None:
    """`5980.1` -> `5980.10`; every other ID is returned unchanged."""
    if station_id is None:
        return None
    return station_id + "0" if _ONE_DECIMAL.match(station_id) else station_id


def _id_sql(column: str) -> str:
    # The same rule as normalize_station_id, in SQL (the notebook used GLOB '*.[0-9]')
    return f"CASE WHEN regexp_matches({column}, '\\.[0-9]$') THEN {column} || '0' ELSE {column} END"


def raw_files(raw_dir: Path = config.DATA_RAW) -> list[Path]:
    files = sorted(raw_dir.glob(config.RAW_GLOB))
    if not files:
        raise FileNotFoundError(
            f"No trip files matching {config.RAW_GLOB} in {raw_dir}. "
            "Download the September 2026 Citi Bike trip data (see README) and unzip it there."
        )
    return files


def register_trips(con: duckdb.DuckDBPyConnection, files: list[Path]) -> None:
    """Create the views `trips` (raw) and `trips_clean` (cleaning rules applied)."""
    paths = ", ".join(f"'{f.as_posix()}'" for f in files)
    con.execute(
        f"""
        CREATE OR REPLACE VIEW trips AS
        SELECT * FROM read_csv([{paths}], header = true,
            types = {{'start_station_id': 'VARCHAR', 'end_station_id': 'VARCHAR',
                      'started_at': 'TIMESTAMP', 'ended_at': 'TIMESTAMP'}})
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE VIEW trips_clean AS
        SELECT ride_id, rideable_type, started_at, ended_at,
               start_station_name, {_id_sql("start_station_id")} AS start_station_id,
               end_station_name, {_id_sql("end_station_id")} AS end_station_id,
               start_lat, start_lng, end_lat, end_lng, member_casual,
               epoch(ended_at - started_at) / 60.0 AS duration_min
        FROM trips
        WHERE started_at >= TIMESTAMP '{config.MONTH_START}'
          AND epoch(ended_at - started_at) / 60.0 <= {config.MAX_TRIP_MINUTES}
        """
    )
