"""Read Citi Bike's live GBFS feed and say which stations are empty or full right now.

Standard library only, so the scheduled collector runs without installing anything.

The trip data's station ID (e.g. `6560.01`) is the feed's `short_name`; the feed's own
`station_id` is an internal code used to join `station_information` to `station_status`.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from bikeshare import config

EMPTY = "Empty"
FULL = "Full"
OFFLINE = "Not in service"
OK = "Has bikes and docks"
MISSING = "Not in the live feed"


class GbfsError(RuntimeError):
    """The feed could not be read or did not look like GBFS."""


@dataclass(frozen=True)
class Snapshot:
    last_updated: int  # feed time, seconds since 1970 (UTC)
    stations: dict[str, dict]  # trip-data station ID (short_name) -> status fields


def _get_json(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "bikeshare-rebalancing-demo"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 (https only)
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise GbfsError(f"could not read {url}: {exc}") from exc


def feed_urls(discovery: dict, language: str = config.GBFS_LANGUAGE) -> dict[str, str]:
    try:
        feeds = discovery["data"][language]["feeds"]
        return {f["name"]: f["url"] for f in feeds}
    except (KeyError, TypeError) as exc:
        raise GbfsError("discovery file has no feed list") from exc


def merge(information: dict, status: dict) -> Snapshot:
    """Join station_information to station_status and key the result by short_name."""
    try:
        info = information["data"]["stations"]
        stat = status["data"]["stations"]
        last_updated = int(status["last_updated"])
    except (KeyError, TypeError, ValueError) as exc:
        raise GbfsError("station feeds are missing expected fields") from exc
    names = {s["station_id"]: s for s in info if s.get("short_name")}
    stations = {}
    for s in stat:
        meta = names.get(s.get("station_id"))
        if meta is None:
            continue
        stations[str(meta["short_name"])] = {
            "name": meta.get("name", ""),
            "capacity": meta.get("capacity"),
            "bikes": int(s.get("num_bikes_available", 0)),
            "ebikes": int(s.get("num_ebikes_available", 0)),
            "docks": int(s.get("num_docks_available", 0)),
            "installed": bool(s.get("is_installed", 1)),
            "renting": bool(s.get("is_renting", 1)),
            "returning": bool(s.get("is_returning", 1)),
            "last_reported": s.get("last_reported"),
        }
    return Snapshot(last_updated=last_updated, stations=stations)


def fetch(timeout: float = config.GBFS_TIMEOUT_S) -> Snapshot:
    """One live snapshot of every station. Raises GbfsError if the feed fails."""
    urls = feed_urls(_get_json(config.GBFS_DISCOVERY, timeout))
    try:
        info_url, status_url = urls["station_information"], urls["station_status"]
    except KeyError as exc:
        raise GbfsError("discovery file lists no station feeds") from exc
    return merge(_get_json(info_url, timeout), _get_json(status_url, timeout))


def state(station: dict | None) -> str:
    """Empty (no bike to rent), Full (no dock to return), out of service, or fine."""
    if station is None:
        return MISSING
    if not (station["installed"] and station["renting"] and station["returning"]):
        return OFFLINE
    if station["bikes"] == 0:
        return EMPTY
    if station["docks"] == 0:
        return FULL
    return OK
