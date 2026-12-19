import math

import streamlit as st
import ui

ui.setup("A fixed daily truck cycle")

df = ui.stations()
home = df[df["pilot"] == "Home"].sort_values("am_drain_rank")
office = df[df["pilot"] == "Office"].sort_values("am_fill_rank")


def whole(x: float) -> int:
    """Round half up, as the published findings do (72.5 -> 73)."""
    return math.floor(abs(x) + 0.5)


def span(series) -> str:
    return f"{whole(series.abs().min())}-{whole(series.abs().max())}"


st.html(
    f"""<p class="lede">The imbalance repeats every workday, so a fixed schedule can handle it.
Pilot it on <span class="num">{len(office) + len(home)}</span> stations: the
<span class="num">{len(home)}</span> worst morning-drain stations (homes) and the
<span class="num">{len(office)}</span> stations on both the top 15 morning-fill and evening-drain
lists (offices). Measure the result as minutes empty or full per day, not trips.</p>"""
)

steps = [
    {"when": "Before 7am", "what": "Stock the home stations",
     "why": f"They lose {span(home['avg_am_net'])} bikes each between 7 and 10am"},
    {"when": "About 9-11am", "what": "Collect surplus bikes from the office stations",
     "why": f"They gain up to {whole(office['avg_am_net'].max())} bikes, so docks fill and "
            "riders cannot return bikes"},
    {"when": "Before 4pm", "what": "Return bikes to those same office stations",
     "why": f"They lose {span(office['avg_pm_net'])} bikes each between 4 and 7pm"},
    {"when": "Evening", "what": "Let home stations refill from commuters",
     "why": "Check each one's evening gain against its morning loss (table below)"},
]  # fmt: skip
st.html(
    '<div class="sheet"><h3>The daily cycle</h3>'
    + ui.ledger(steps, [("when", "When", False), ("what", "Action", False), ("why", "Why", False)])
    + "</div>"
)

left, right = st.columns([7, 5], gap="large")
with left:
    peak_name = st.segmented_control("Peak", list(ui.PEAKS), default="Morning", key="plan_peak")
    peak = ui.PEAKS[peak_name or "Morning"]
    st.pydeck_chart(
        ui.station_map(df, peak, highlight=df[df["pilot"] != ""], height=520), height=520
    )
    st.html(ui.key_html(pilot=True))
with right:

    def rows(part):
        return [
            {"name": r["station_name"], "am": ui.signed(r["avg_am_net"]),
             "pm": ui.signed(r["avg_pm_net"])}
            for _, r in part.iterrows()
        ]  # fmt: skip

    cols = [("name", "Station", False), ("am", "7-10am", True), ("pm", "4-7pm", True)]
    st.html(
        '<div class="sheet"><h3>Office stations: collect at 9-11am, return before 4pm</h3>'
        + ui.ledger(rows(office), cols)
        + "</div>"
    )
    st.html(
        '<div class="sheet"><h3>Home stations: stock before 7am</h3>'
        + ui.ledger(rows(home), cols)
        + '<p class="note">Average bikes gained (+) or lost (&minus;) on a workday.</p></div>'
    )
