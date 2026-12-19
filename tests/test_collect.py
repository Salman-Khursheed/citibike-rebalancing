"""The scheduled collector keeps derived daily counts only, with the network mocked."""

import csv
import json

from bikeshare import collect, config, gbfs

PILOTS = [
    {"station_id": "6560.01", "station_name": "Office one", "pilot": "Office"},
    {"station_id": "5980.10", "station_name": "Home one", "pilot": "Home"},
    {"station_id": "5886.13", "station_name": "Gone", "pilot": "Home"},
]
OK = {"bikes": 3, "docks": 4, "installed": True, "renting": True, "returning": True}


def snap(t, **stations):
    return gbfs.Snapshot(last_updated=t, stations={k.replace("_", "."): v
                                                   for k, v in stations.items()})  # fmt: skip


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return {r["station_id"]: r for r in csv.DictReader(f)}


# 2026-12-19 14:00 UTC = 09:00 in New York
T = 1797688800


def test_counts_accumulate_per_station(tmp_path):
    collect.update(tmp_path, snap(T, **{"6560_01": {**OK, "docks": 0}, "5980_10": OK}), PILOTS)
    path, added = collect.update(
        tmp_path, snap(T + 900, **{"6560_01": OK, "5980_10": {**OK, "bikes": 0}}), PILOTS
    )
    assert added
    rows = read(path)
    assert path.name == "2026-12-19.csv"
    assert rows["6560.01"]["snapshots"] == "2" and rows["6560.01"]["minutes_full"] == "15"
    assert rows["6560.01"]["minutes_empty"] == "0"
    assert rows["5980.10"]["minutes_empty"] == "15"
    assert rows["5886.13"]["snapshots_not_in_feed"] == "2"
    assert list(rows["6560.01"]) == collect.FIELDS  # derived counts only, no feed fields


def test_same_feed_time_is_not_counted_twice(tmp_path):
    collect.update(tmp_path, snap(T, **{"6560_01": OK}), PILOTS)
    path, added = collect.update(tmp_path, snap(T, **{"6560_01": OK}), PILOTS)
    assert not added
    assert read(path)["6560.01"]["snapshots"] == "1"


def test_day_is_the_new_york_date(tmp_path):
    # 2026-12-19 03:00 UTC is still December 18 in New York
    path, _ = collect.update(tmp_path, snap(T - 11 * 3600, **{"6560_01": OK}), PILOTS)
    assert path.name == "2026-12-18.csv"


def test_feed_failure_writes_nothing(tmp_path, monkeypatch):
    def down():
        raise gbfs.GbfsError("down")

    monkeypatch.setattr(gbfs, "fetch", down)
    assert collect.main(["--out", str(tmp_path)]) == 0
    assert not (tmp_path / "daily").exists()


def test_pilot_list_is_the_27_truck_plan_stations():
    pilots = json.loads(config.PILOT_JSON.read_text(encoding="utf-8"))
    assert len(pilots) == 27
    assert sum(p["pilot"] == "Home" for p in pilots) == 15
    assert all(isinstance(p["station_id"], str) for p in pilots)
