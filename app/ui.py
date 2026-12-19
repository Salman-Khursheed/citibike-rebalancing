"""Shared pieces for the app pages: data loaders, theme, map and chart settings, formatting."""

from __future__ import annotations

import json
import sys
from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

APP = Path(__file__).resolve().parent
ROOT = APP.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from bikeshare import config, gbfs  # noqa: E402

# Almanac tokens as hex, for Altair and pydeck (neither reads oklch). Source values in style.css.
INK = "#060e15"
INK_2 = "#182027"
MUTED = "#3b434b"
RULE = "#a1a9af"
SHEET = "#e5eaef"
ACCENT = "#aa3700"  # signal red-orange, oklch(50% .16 40)
# Role colours, validated as a pair (CVD and contrast) on the paper and sheet surfaces
EMPTY = ACCENT  # loses bikes: runs empty
FILL = "#0062a1"  # gains bikes: fills up, oklch(48% .13 245)
BALANCED = "#8c9399"  # context, drawn small and faint

ROLE_RGB = {
    config.RUNS_EMPTY: [170, 55, 0, 230],
    config.FILLS_UP: [0, 98, 161, 230],
    config.BALANCED: [140, 147, 153, 110],
}
PEAKS = {"Morning": "am", "Evening": "pm"}
PEAK_HOURS = {"am": "7-10am", "pm": "4-7pm"}
DAY_TYPES = {"workday": "Average workday", "weekend_holiday": "Average weekend or holiday"}


def setup(title: str) -> None:
    """Call first on every page."""
    css = (APP / "style.css").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")
    st.title(title)


@st.cache_data
def stations() -> pd.DataFrame:
    return pd.read_parquet(config.STATIONS_PARQUET)


@st.cache_data
def hourly() -> pd.DataFrame:
    return pd.read_parquet(config.HOURLY_PARQUET)


@st.cache_data
def pilot() -> pd.DataFrame:
    return pd.read_json(config.PILOT_JSON, dtype={"station_id": str})


@st.cache_data(ttl=60, show_spinner="Reading the live feed")
def live() -> dict:
    """One live snapshot, kept for 60 seconds (the feed's own refresh time).

    Returns {"ok": True, "snapshot": ...} or {"ok": False, "error": ...}; never raises.
    """
    try:
        return {"ok": True, "snapshot": gbfs.fetch()}
    except gbfs.GbfsError as exc:
        return {"ok": False, "error": str(exc)}


@st.cache_data
def summary() -> dict:
    return json.loads(config.SUMMARY_JSON.read_text(encoding="utf-8"))


def station_label(row: pd.Series) -> str:
    return f"{row['station_name']} ({row['station_id']})"


def signed(x: float, digits: int = 1) -> str:
    """+53.1 / -72.5 with a true minus sign."""
    return f"{x:+.{digits}f}".replace("-", "\u2212")


def minutes_ago(minutes: float) -> str:
    n = round(minutes)
    if n < 1:
        return "Less than a minute ago."
    return f'<span class="num">{n}</span> minute{"s" if n != 1 else ""} ago.'


def key_html(pilot: bool = False) -> str:
    items = [
        ("empty", "Runs empty (loses bikes)"),
        ("fill", "Fills up (gains bikes)"),
        ("balanced", "Balanced or mixed"),
    ]
    if pilot:
        items.append(("pilot", "Pilot station (truck plan)"))
    spans = "".join(f'<span class="{c}"><i></i>{escape(t)}</span>' for c, t in items)
    return f'<p class="key">{spans}</p>'


def station_map(df: pd.DataFrame, peak: str, highlight: pd.DataFrame | None = None,
                height: int = 560) -> pdk.Deck:  # fmt: skip
    """Every station as a dot coloured by its role in `peak` ("am"/"pm"), sized by imbalance."""
    d = df.copy()
    d["role"] = d[f"{peak}_role"]
    d["net"] = d[f"avg_{peak}_net"]
    d["color"] = d["role"].map(ROLE_RGB)
    d["radius"] = 25 + 2.2 * d["net"].abs()
    d["net_text"] = d["net"].map(signed)
    d["pct"] = [
        (r[f"pct_days_{peak}_loss"] if r["net"] < 0 else r[f"pct_days_{peak}_gain"])
        for _, r in d.iterrows()
    ]
    # balanced first, so the coloured stations draw on top
    d = d.sort_values("role", key=lambda s: s != config.BALANCED)
    layers = [
        pdk.Layer(
            "ScatterplotLayer",
            data=d,
            get_position=["lon", "lat"],
            get_fill_color="color",
            get_radius="radius",
            radius_min_pixels=1.5,
            radius_max_pixels=13,
            stroked=True,
            get_line_color=[229, 234, 239, 200],
            line_width_min_pixels=0.5,
            pickable=True,
        )
    ]
    if highlight is not None and len(highlight):
        h = highlight.copy()
        h["radius"] = 60 + 2.2 * h[f"avg_{peak}_net"].abs()
        layers.append(
            pdk.Layer(
                "ScatterplotLayer",
                data=h,
                get_position=["lon", "lat"],
                get_radius="radius",
                filled=False,
                stroked=True,
                get_line_color=[6, 14, 21, 255],
                line_width_min_pixels=2,
                radius_min_pixels=6,
            )
        )
    view = pdk.ViewState(latitude=40.735, longitude=-73.975, zoom=11.3, pitch=0)
    if highlight is not None and len(highlight):
        view = pdk.ViewState(
            latitude=float(highlight["lat"].mean()),
            longitude=float(highlight["lon"].mean()),
            zoom=14 if len(highlight) == 1 else 12.2,
        )
    tooltip = {
        "html": "<b>{station_name}</b><br/>{role}<br/>"
        "Average workday net: <b>{net_text}</b> bikes<br/>Same direction on {pct}% of workdays",
        "style": {"backgroundColor": SHEET, "color": INK_2, "fontFamily": "Newsreader",
                  "fontSize": "14px", "borderTop": f"2px solid {INK}", "borderRadius": "0"},
    }  # fmt: skip
    return pdk.Deck(
        layers=layers,
        initial_view_state=view,
        map_provider="carto",
        map_style=pdk.map_styles.CARTO_LIGHT,
        tooltip=tooltip,
        height=height,
    )


def ledger(
    rows: list[dict], columns: list[tuple[str, str, bool]], point=None, small=None, fill=None
) -> str:
    """A printed table. columns: (key, heading, is_number). point/fill/small: row predicates."""
    head = "".join(
        f'<th class="num">{escape(h)}</th>' if num else f"<th>{escape(h)}</th>"
        for _, h, num in columns
    )
    body = []
    for r in rows:
        cls = (
            "point" if point and point(r)
            else "fill" if fill and fill(r)
            else "small" if small and small(r)
            else ""
        )  # fmt: skip
        cells = "".join(
            f'<td class="num">{escape(str(r[k]))}</td>' if num else f"<td>{escape(str(r[k]))}</td>"
            for k, _, num in columns
        )
        body.append(f'<tr class="{cls}">{cells}</tr>')
    rows_html = "".join(body)
    return f'<table class="ledger"><thead><tr>{head}</tr></thead><tbody>{rows_html}</tbody></table>'


def chart_title(text: str, subtitle: str) -> alt.TitleParams:
    return alt.TitleParams(
        text,
        subtitle=subtitle,
        anchor="start",
        font="Hanken Grotesk",
        fontSize=17,
        fontWeight=600,
        color=INK,
        subtitleFont="Newsreader",
        subtitleFontSize=14,
        subtitleColor=MUTED,
        offset=14,
    )


def chart_config(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(background=SHEET, font="IBM Plex Mono")
        .configure_view(stroke=None)
        .configure_axis(
            labelFont="IBM Plex Mono",
            labelColor=MUTED,
            titleFont="Newsreader",
            titleFontWeight=500,
            titleColor=MUTED,
            titleFontSize=13,
            gridColor=RULE,
            gridOpacity=0.5,
            domainColor=MUTED,
            tickColor=MUTED,
        )
        .configure_header(
            labelFont="Newsreader",
            labelFontSize=14,
            labelColor=INK_2,
            labelAnchor="start",
            title=None,
        )  # fmt: skip
        .configure_legend(labelFont="Newsreader", titleFont="Newsreader", labelColor=INK_2)
    )
