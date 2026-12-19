"""Scheduled collector: add one live snapshot to the day's counts for the pilot stations.

    python -m bikeshare.collect --out <folder>

Writes <folder>/daily/YYYY-MM-DD.csv (New York date), one row per pilot station:
snapshots seen, and minutes empty, full or out of service. Each snapshot stands for the
15-minute interval it was taken for, so minutes = matching snapshots x 15; when GitHub skips a
run the day has fewer snapshots and the minutes are a floor (see `snapshots`). Only these
derived counts are kept, never a copy of the feed. A snapshot whose feed time was
already counted is skipped, so a retried run does not count twice.

Standard library only (run with PYTHONPATH=src).
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from bikeshare import config, gbfs

INTERVAL_MIN = 15  # the workflow's schedule

FIELDS = [
    "station_id",
    "station_name",
    "pilot",
    "snapshots",
    "minutes_empty",
    "minutes_full",
    "minutes_out_of_service",
    "snapshots_not_in_feed",
    "first_feed_time_utc",
    "last_feed_time_utc",
]


def pilot_stations(path: Path = config.PILOT_JSON) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def day_file(out: Path, feed_time: int) -> Path:
    day = datetime.fromtimestamp(feed_time, tz=ZoneInfo(config.COLLECTOR_TZ)).date()
    return out / "daily" / f"{day.isoformat()}.csv"


def _iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def update(out: Path, snap: gbfs.Snapshot, pilots: list[dict]) -> tuple[Path, bool]:
    """Add `snap` to its day's file. Returns (file, whether anything was added)."""
    path = day_file(out, snap.last_updated)
    rows: dict[str, dict] = {}
    if path.exists():
        with path.open(newline="", encoding="utf-8") as f:
            rows = {r["station_id"]: r for r in csv.DictReader(f)}
    stamp = _iso(snap.last_updated)
    if any(r["last_feed_time_utc"] >= stamp for r in rows.values()):
        return path, False
    for p in pilots:
        r = rows.get(p["station_id"]) or {
            "station_id": p["station_id"],
            "station_name": p["station_name"],
            "pilot": p["pilot"],
            **{k: 0 for k in FIELDS[3:8]},
            "first_feed_time_utc": stamp,
        }
        s = gbfs.state(snap.stations.get(p["station_id"]))
        r["snapshots"] = int(r["snapshots"]) + 1
        for key, hit, step in (
            ("minutes_empty", gbfs.EMPTY, INTERVAL_MIN),
            ("minutes_full", gbfs.FULL, INTERVAL_MIN),
            ("minutes_out_of_service", gbfs.OFFLINE, INTERVAL_MIN),
            ("snapshots_not_in_feed", gbfs.MISSING, 1),
        ):
            r[key] = int(r[key]) + step * (s == hit)
        r["last_feed_time_utc"] = stamp
        rows[p["station_id"]] = r
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for p in pilots:
            w.writerow(rows[p["station_id"]])
    return path, True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    try:
        snap = gbfs.fetch()
    except gbfs.GbfsError as exc:
        print(f"feed unavailable, nothing written: {exc}", file=sys.stderr)
        return 0  # a missed snapshot is not a failure worth an alert
    path, added = update(args.out, snap, pilot_stations())
    print(
        f"{'added to' if added else 'already counted in'} {path} (feed {_iso(snap.last_updated)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
