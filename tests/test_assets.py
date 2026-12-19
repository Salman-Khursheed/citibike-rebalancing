"""The committed extracts reproduce the published numbers (README and findings.md)."""

from bikeshare import config, pipeline


def test_acceptance_numbers():
    table = pipeline.acceptance()
    failed = table[~table["pass"]]
    assert failed.empty, failed.to_string()


def test_station_ids_are_text_with_two_decimals():
    import pandas as pd

    stations = pd.read_parquet(config.STATIONS_PARQUET)
    assert stations["station_id"].map(type).eq(str).all()
    assert not stations["station_id"].str.match(r"^.*\.[0-9]$").any()
    assert stations["station_id"].is_unique


def test_pilot_is_27_stations():
    import pandas as pd

    stations = pd.read_parquet(config.STATIONS_PARQUET)
    counts = stations["pilot"].value_counts()
    assert counts["Home"] == 15
    assert counts["Office"] == 12
