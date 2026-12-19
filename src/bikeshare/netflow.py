"""Net flow per station: the notebook 04 queries, on DuckDB.

Every trip is a departure at its start station (in the hour it started) and an
arrival at its end station (in the hour it ended). net = arrivals - departures.
"""

import duckdb
import pandas as pd

from bikeshare import config
from bikeshare.roles import pattern, role

TOP_N = 15


def build_tables(con: duckdb.DuckDBPyConnection) -> None:
    """Create `stations` and `station_day_hour` from the view `trips_clean`."""
    holidays = ", ".join(f"DATE '{d}'" for d in config.HOLIDAYS)
    con.execute(
        """
        CREATE OR REPLACE TABLE stations AS
        WITH ends AS (
            SELECT start_station_id AS station_id, start_station_name AS name,
                   start_lat AS lat, start_lng AS lng
            FROM trips_clean WHERE start_station_id IS NOT NULL
            UNION ALL
            SELECT end_station_id, end_station_name, end_lat, end_lng
            FROM trips_clean WHERE end_station_id IS NOT NULL
        ),
        name_rank AS (
            SELECT station_id, name,
                   ROW_NUMBER() OVER (PARTITION BY station_id
                                      ORDER BY COUNT(*) DESC, name) AS rn
            FROM ends GROUP BY station_id, name
        )
        SELECT e.station_id, n.name AS station_name,
               AVG(e.lat) AS lat, AVG(e.lng) AS lng, COUNT(*) AS trip_ends
        FROM ends e
        JOIN name_rank n ON n.station_id = e.station_id AND n.rn = 1
        GROUP BY e.station_id, n.name
        """
    )
    con.execute(
        f"""
        CREATE OR REPLACE TABLE station_day_hour AS
        WITH moves AS (
            SELECT start_station_id AS station_id, CAST(started_at AS DATE) AS day,
                   hour(started_at) AS hour, 1 AS dep, 0 AS arr
            FROM trips_clean WHERE start_station_id IS NOT NULL
            UNION ALL
            SELECT end_station_id, CAST(ended_at AS DATE), hour(ended_at), 0, 1
            FROM trips_clean WHERE end_station_id IS NOT NULL
        )
        SELECT station_id, day, hour,
               CASE WHEN dayofweek(day) IN (0, 6) OR day IN ({holidays})
                    THEN 'weekend_holiday' ELSE 'workday' END AS day_type,
               SUM(dep) AS departures, SUM(arr) AS arrivals, SUM(arr) - SUM(dep) AS net
        FROM moves GROUP BY station_id, day, hour
        """
    )


def hourly_profile(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Average departures, arrivals and net per day, by station, day type and hour.

    Divides by the number of days of that type, so days without trips count as zero.
    """
    return con.execute(
        """
        WITH day_counts AS (
            SELECT day_type, COUNT(DISTINCT day) AS n_days
            FROM station_day_hour GROUP BY day_type
        )
        SELECT s.station_id, s.day_type, s.hour,
               ROUND(SUM(s.departures) / d.n_days, 2) AS avg_departures,
               ROUND(SUM(s.arrivals) / d.n_days, 2) AS avg_arrivals,
               ROUND(SUM(s.net) / d.n_days, 2) AS avg_net
        FROM station_day_hour s JOIN day_counts d USING (day_type)
        GROUP BY s.station_id, s.day_type, s.hour, d.n_days
        ORDER BY s.station_id, s.day_type, s.hour
        """
    ).df()


def peak_summary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Per station: average morning and evening net, and the share of workdays it lost or gained.

    Every station x every workday, with days without trips filled as zero.
    """
    am = ", ".join(str(h) for h in config.AM_HOURS)
    pm = ", ".join(str(h) for h in config.PM_HOURS)
    return con.execute(
        f"""
        WITH workdays AS (
            SELECT DISTINCT day FROM station_day_hour WHERE day_type = 'workday'
        ),
        peak_net AS (
            SELECT station_id, day,
                   SUM(CASE WHEN hour IN ({am}) THEN net ELSE 0 END) AS am_net,
                   SUM(CASE WHEN hour IN ({pm}) THEN net ELSE 0 END) AS pm_net
            FROM station_day_hour WHERE day_type = 'workday'
            GROUP BY station_id, day
        ),
        grid AS (
            SELECT st.station_id, w.day,
                   COALESCE(p.am_net, 0) AS am_net, COALESCE(p.pm_net, 0) AS pm_net
            FROM stations st CROSS JOIN workdays w
            LEFT JOIN peak_net p ON p.station_id = st.station_id AND p.day = w.day
        )
        SELECT g.station_id, st.station_name, st.lat, st.lng, st.trip_ends,
               ROUND(AVG(g.am_net), 1) AS avg_am_net,
               ROUND(100.0 * AVG(CAST(g.am_net < 0 AS INTEGER)), 0) AS pct_days_am_loss,
               ROUND(100.0 * AVG(CAST(g.am_net > 0 AS INTEGER)), 0) AS pct_days_am_gain,
               ROUND(AVG(g.pm_net), 1) AS avg_pm_net,
               ROUND(100.0 * AVG(CAST(g.pm_net < 0 AS INTEGER)), 0) AS pct_days_pm_loss,
               ROUND(100.0 * AVG(CAST(g.pm_net > 0 AS INTEGER)), 0) AS pct_days_pm_gain
        FROM grid g JOIN stations st ON st.station_id = g.station_id
        GROUP BY g.station_id, st.station_name, st.lat, st.lng, st.trip_ends
        ORDER BY g.station_id
        """
    ).df()


def label_stations(peaks: pd.DataFrame) -> pd.DataFrame:
    """Public stations with their morning and evening role, pattern and pilot group."""
    df = peaks[~peaks["station_id"].isin(config.EXCLUDED_STATIONS)].copy()
    df["am_role"] = [
        role(n, lo, g)
        for n, lo, g in df[["avg_am_net", "pct_days_am_loss", "pct_days_am_gain"]].values
    ]
    df["pm_role"] = [
        role(n, lo, g)
        for n, lo, g in df[["avg_pm_net", "pct_days_pm_loss", "pct_days_pm_gain"]].values
    ]
    df["pattern"] = [pattern(a, p) for a, p in df[["am_role", "pm_role"]].values]

    cut = config.CONSISTENCY_PCT
    am_drain = df[df["pct_days_am_loss"] >= cut].nsmallest(TOP_N, "avg_am_net")["station_id"]
    am_fill = df[df["pct_days_am_gain"] >= cut].nlargest(TOP_N, "avg_am_net")["station_id"]
    pm_drain = df[df["pct_days_pm_loss"] >= cut].nsmallest(TOP_N, "avg_pm_net")["station_id"]
    office = set(am_fill) & set(pm_drain)
    df["pilot"] = ""
    df.loc[df["station_id"].isin(am_drain), "pilot"] = "Home"
    df.loc[df["station_id"].isin(office), "pilot"] = "Office"
    df["am_drain_rank"] = df["station_id"].map({s: i + 1 for i, s in enumerate(am_drain)})
    df["am_fill_rank"] = df["station_id"].map({s: i + 1 for i, s in enumerate(am_fill)})
    df["pm_drain_rank"] = df["station_id"].map({s: i + 1 for i, s in enumerate(pm_drain)})
    return df.rename(columns={"lng": "lon"}).reset_index(drop=True)
