import pytest

from bikeshare import config
from bikeshare.roles import pattern, role


@pytest.mark.parametrize(
    ("net", "loss", "gain", "expected"),
    [
        (-10.0, 80, 20, config.RUNS_EMPTY),  # both edges met exactly
        (-9.9, 95, 5, config.BALANCED),  # just under 10 bikes
        (-40.0, 79, 21, config.BALANCED),  # just under 80% of workdays
        (10.0, 20, 80, config.FILLS_UP),
        (9.9, 5, 95, config.BALANCED),
        (40.0, 21, 79, config.BALANCED),
        (0.0, 50, 50, config.BALANCED),
    ],
)
def test_role_edges(net, loss, gain, expected):
    assert role(net, loss, gain) == expected


def test_patterns():
    assert pattern(config.FILLS_UP, config.RUNS_EMPTY) == "Office"
    assert pattern(config.RUNS_EMPTY, config.FILLS_UP) == "Home"
    assert pattern(config.RUNS_EMPTY, config.RUNS_EMPTY) == "Other"
    assert pattern(config.BALANCED, config.FILLS_UP) == "Other"
