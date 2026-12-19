"""Every page renders without an exception."""

import pytest
from streamlit.testing.v1 import AppTest

from bikeshare import config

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
