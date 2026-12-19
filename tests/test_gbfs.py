"""The live feed reader, with the network mocked."""

import urllib.request

import pytest

from bikeshare import config, gbfs

DISCOVERY = {
    "data": {
        "en": {
            "feeds": [
                {"name": "station_information", "url": "https://x/info.json"},
                {"name": "station_status", "url": "https://x/status.json"},
            ]
        }
    }
}
INFO = {
    "data": {
        "stations": [
            {"station_id": "uuid-1", "short_name": "6560.01", "name": "Broadway & W 41 St",
             "capacity": 55},
            {"station_id": "uuid-2", "short_name": "5980.10", "name": "E 17 St & Broadway"},
            {"station_id": "uuid-3", "name": "No short name"},
        ]
    }
}  # fmt: skip


def status(*stations, last_updated=1797663089):
    return {"last_updated": last_updated, "data": {"stations": list(stations)}}


def st(sid, bikes, docks, installed=1, renting=1, returning=1):
    return {
        "station_id": sid,
        "num_bikes_available": bikes,
        "num_docks_available": docks,
        "is_installed": installed,
        "is_renting": renting,
        "is_returning": returning,
    }


def fake_feed(monkeypatch, status_doc):
    docs = {config.GBFS_DISCOVERY: DISCOVERY, "https://x/info.json": INFO,
            "https://x/status.json": status_doc}  # fmt: skip
    monkeypatch.setattr(gbfs, "_get_json", lambda url, timeout: docs[url])


def test_stations_are_keyed_by_trip_data_id(monkeypatch):
    fake_feed(monkeypatch, status(st("uuid-1", 0, 55), st("uuid-2", 12, 0), st("uuid-9", 3, 3)))
    snap = gbfs.fetch()
    assert snap.last_updated == 1797663089
    assert set(snap.stations) == {"6560.01", "5980.10"}  # unknown uuid-9 is dropped
    assert snap.stations["6560.01"]["name"] == "Broadway & W 41 St"


def test_states():
    ok = {"bikes": 3, "docks": 4, "installed": True, "renting": True, "returning": True}
    assert gbfs.state(ok) == gbfs.OK
    assert gbfs.state({**ok, "bikes": 0}) == gbfs.EMPTY
    assert gbfs.state({**ok, "docks": 0}) == gbfs.FULL
    assert gbfs.state({**ok, "bikes": 0, "renting": False}) == gbfs.OFFLINE
    assert gbfs.state(None) == gbfs.MISSING


def test_empty_feed_does_not_crash(monkeypatch):
    fake_feed(monkeypatch, status())
    snap = gbfs.fetch()
    assert snap.stations == {}
    assert gbfs.state(snap.stations.get("6560.01")) == gbfs.MISSING


def test_timeout_becomes_gbfs_error(monkeypatch):
    def slow(*args, **kwargs):
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", slow)
    with pytest.raises(gbfs.GbfsError):
        gbfs.fetch(timeout=0.01)


def test_malformed_feed_becomes_gbfs_error(monkeypatch):
    fake_feed(monkeypatch, {"data": {}})
    with pytest.raises(gbfs.GbfsError):
        gbfs.fetch()
    monkeypatch.setattr(gbfs, "_get_json", lambda url, timeout: {"data": {"en": {"feeds": []}}})
    with pytest.raises(gbfs.GbfsError):
        gbfs.fetch()
