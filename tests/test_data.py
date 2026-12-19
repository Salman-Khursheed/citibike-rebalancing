import duckdb

from bikeshare import data


def test_one_decimal_ids_get_a_trailing_zero():
    assert data.normalize_station_id("5980.1") == "5980.10"
    assert data.normalize_station_id("5980.10") == "5980.10"
    assert data.normalize_station_id("HB103") == "HB103"
    assert data.normalize_station_id("6000") == "6000"
    assert data.normalize_station_id(None) is None


def test_cleaning_rules(trips_csv):
    con = duckdb.connect()
    data.register_trips(con, [trips_csv])
    assert con.execute("SELECT COUNT(*) FROM trips").fetchone()[0] == 6
    kept = {r[0] for r in con.execute("SELECT ride_id FROM trips_clean").fetchall()}
    # r3 started in August, r4 lasted more than 24 hours
    assert kept == {"r1", "r2", "r5", "r6"}


def test_station_ids_stay_text_and_merge(trips_csv):
    con = duckdb.connect()
    data.register_trips(con, [trips_csv])
    types = con.execute("SELECT DISTINCT typeof(start_station_id) FROM trips_clean").fetchall()
    assert types == [("VARCHAR",)]
    ids = con.execute(
        "SELECT start_station_id FROM trips_clean WHERE ride_id IN ('r1', 'r2') ORDER BY 1"
    ).fetchall()
    assert ids == [("5980.10",), ("5980.10",)]


def test_missing_station_is_kept_as_null(trips_csv):
    con = duckdb.connect()
    data.register_trips(con, [trips_csv])
    end = con.execute("SELECT end_station_id FROM trips_clean WHERE ride_id = 'r6'").fetchone()
    assert end == (None,)
