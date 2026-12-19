"""The role rule from notebook 04, stated openly.

A station "runs empty" in a peak when it loses bikes on at least 80% of
workdays and by at least 10 bikes on average; "fills up" is the mirror.
Everything else is balanced or mixed.
"""

from bikeshare import config


def role(avg_net: float, pct_days_loss: float, pct_days_gain: float) -> str:
    if pct_days_loss >= config.CONSISTENCY_PCT and avg_net <= -config.MIN_BIKES:
        return config.RUNS_EMPTY
    if pct_days_gain >= config.CONSISTENCY_PCT and avg_net >= config.MIN_BIKES:
        return config.FILLS_UP
    return config.BALANCED


def pattern(am_role: str, pm_role: str) -> str:
    """Office: fills in the morning, empties in the evening. Home: the reverse."""
    if am_role == config.FILLS_UP and pm_role == config.RUNS_EMPTY:
        return "Office"
    if am_role == config.RUNS_EMPTY and pm_role == config.FILLS_UP:
        return "Home"
    return "Other"
