import duckdb

from bikeshare import data, netflow


def _con(trips_csv):
    con = duckdb.connect()
    data.register_trips(con, [trips_csv])
    netflow.build_tables(con)
    return con


def test_departures_and_arrivals_balance(trips_csv):
    con = _con(trips_csv)
    dep, arr = con.execute("SELECT SUM(departures), SUM(arrivals) FROM station_day_hour").fetchone()
    assert dep == 4  # r1, r2, r5, r6
    assert arr == 3  # r6 has no end station


def test_merged_station_counts_both_spellings(trips_csv):
    con = _con(trips_csv)
    row = con.execute(
        "SELECT departures FROM station_day_hour WHERE station_id = '5980.10' AND hour = 8"
    ).fetchone()
    assert row == (2,)
    assert con.execute("SELECT COUNT(*) FROM stations WHERE station_id = '5980.1'").fetchone() == (
        0,
    )


def test_charging_location_is_excluded(trips_csv):
    con = _con(trips_csv)
    peaks = netflow.peak_summary(con)
    assert "1234.56" in set(peaks["station_id"])
    labelled = netflow.label_stations(peaks)
    assert "1234.56" not in set(labelled["station_id"])
    assert {"am_role", "pm_role", "pattern", "pilot", "lon"} <= set(labelled.columns)


def test_peak_average_counts_days_without_trips(trips_csv):
    con = _con(trips_csv)
    peaks = netflow.peak_summary(con).set_index("station_id")
    # the fixture's only workday is September 2: 5980.10 lost 2 bikes that morning
    assert peaks.loc["5980.10", "avg_am_net"] == -2.0
    assert peaks.loc["5980.10", "pct_days_am_loss"] == 100
    # HB103 had no morning trips: it still gets a zero for that workday, not a missing row
    assert peaks.loc["HB103", "avg_am_net"] == 0
    assert peaks.loc["HB103", "pct_days_am_loss"] == 0
