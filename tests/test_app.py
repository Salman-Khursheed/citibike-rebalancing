"""Every page renders without an exception. The live feed is mocked."""

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from bikeshare import config, gbfs

PAGES = ["1_Map.py", "2_Station.py", "3_Truck_plan.py", "4_About.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(page):
    at = AppTest.from_file(str(config.ROOT / "app" / "pages" / page), default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    assert at.title


def test_map_evening_toggle_and_search():
    at = AppTest.from_file(str(config.ROOT / "app" / "pages" / "1_Map.py"), default_timeout=60)
    at.run()
    at.selectbox[0].select_index(0).run()
    assert not at.exception
    assert at.button[0].label == "Open its hourly profile"


def test_station_page_defaults_to_e17():
    at = AppTest.from_file(str(config.ROOT / "app" / "pages" / "2_Station.py"), default_timeout=60)
    at.run()
    assert "E 17 St & Broadway" in at.selectbox[0].format_func(at.selectbox[0].value)


def test_entry_point_runs():
    at = AppTest.from_file(str(config.ROOT / "app" / "streamlit_app.py"), default_timeout=60)
    at.run()
    assert not at.exception


LIVE = str(config.ROOT / "app" / "pages" / "5_Live_now.py")


def _live(monkeypatch, fetch):
    monkeypatch.setattr(gbfs, "fetch", fetch)
    st.cache_data.clear()
    at = AppTest.from_file(LIVE, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_live_page_with_feed(monkeypatch):
    ok = {"bikes": 5, "docks": 5, "installed": True, "renting": True, "returning": True}
    stations = {"6765.01": {**ok, "bikes": 0}, "5659.05": {**ok, "docks": 0}, "5659.11": ok}
    at = _live(monkeypatch, lambda: gbfs.Snapshot(last_updated=1797688800, stations=stations))
    html = " ".join(str(h.proto.body) for h in at.get("html"))
    assert "Feed time" in html
    assert gbfs.EMPTY in html and gbfs.FULL in html and gbfs.MISSING in html


def test_live_page_when_feed_is_down(monkeypatch):
    def down():
        raise gbfs.GbfsError("timed out")

    at = _live(monkeypatch, down)
    html = " ".join(str(h.proto.body) for h in at.get("html"))
    assert "not answering" in html
    assert "Each pilot station" not in html
