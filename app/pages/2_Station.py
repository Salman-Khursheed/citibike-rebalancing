import altair as alt
import pandas as pd
import streamlit as st
import ui

ui.setup("One station, hour by hour")

df = ui.stations().sort_values("station_name").reset_index(drop=True)
ids = df["station_id"].tolist()
default_id = st.session_state.get("station_id")
if default_id not in ids:
    match = df.loc[df["station_name"] == "E 17 St & Broadway", "station_id"]
    default_id = match.iloc[0] if len(match) else ids[0]
labels = {r["station_id"]: ui.station_label(r) for _, r in df.iterrows()}
sid = st.selectbox(
    "Station", ids, index=ids.index(default_id), format_func=labels.get, key="station_pick"
)
st.session_state["station_id"] = sid
r = df[df["station_id"] == sid].iloc[0]


def figure(peak: str, title: str) -> str:
    net = r[f"avg_{peak}_net"]
    cls = "empty" if r[f"{peak}_role"] == "Runs empty" else (
        "fill" if r[f"{peak}_role"] == "Fills up" else "")  # fmt: skip
    pct = r[f"pct_days_{peak}_loss"] if net < 0 else r[f"pct_days_{peak}_gain"]
    return (
        f'<div><p class="label">{title}, {ui.PEAK_HOURS[peak]}</p>'
        f'<p class="figure {cls}">{ui.signed(net)}</p>'
        f'<p class="note">{r[f"{peak}_role"]}. Same direction on '
        f'<span class="num">{pct:.0f}%</span> of workdays.</p></div>'
    )


ranks = []
for col, text in [("am_drain_rank", "morning drain"), ("am_fill_rank", "morning fill"),
                  ("pm_drain_rank", "evening drain")]:  # fmt: skip
    if pd.notna(r[col]):
        ranks.append(f"number {int(r[col])} of 15 on the {text} list")
rank_text = ("It is " + " and ".join(ranks) + ".") if ranks else ""
pattern = {"Office": "an office station", "Home": "a home station"}.get(r["pattern"])
pattern_text = f"An {pattern[3:]} pattern." if pattern else ""
st.html(
    f"""<div class="sheet"><h3>{r["station_name"]}</h3>
<p class="note">Average bikes gained (+) or lost (&minus;) on a workday. Station {r["station_id"]},
{r["trip_ends"]:,} trip starts and ends in September.</p>
<div class="figures">{figure("am", "Morning")}{figure("pm", "Evening")}</div>
<p class="note">{pattern_text} {rank_text}</p></div>"""
)

prof = ui.hourly()
p = prof[prof["station_id"] == sid].copy()
grid = pd.MultiIndex.from_product([list(ui.DAY_TYPES), range(24)], names=["day_type", "hour"])
p = p.set_index(["day_type", "hour"]).reindex(grid).reset_index()
p["avg_net"] = p["avg_net"].fillna(0)
p["avg_departures"] = p["avg_departures"].fillna(0)
p["avg_arrivals"] = p["avg_arrivals"].fillna(0)
p["day"] = p["day_type"].map(ui.DAY_TYPES)
p["direction"] = p["avg_net"].map(lambda v: "Gains bikes" if v >= 0 else "Loses bikes")

limit = max(5.0, float(p["avg_net"].abs().max()) * 1.1)
y = alt.Y("avg_net:Q", title="Net bikes per hour", scale=alt.Scale(domain=[-limit, limit]))
x = alt.X("hour:O", title="Hour the trip started or ended", axis=alt.Axis(labelAngle=0,
          values=list(range(0, 24, 3))))  # fmt: skip
bands = (
    alt.Chart(pd.DataFrame({"start": [7, 16], "end": [10, 19]}))
    .mark_rect(color=ui.RULE, opacity=0.25)
    .encode(x=alt.X("start:O"), x2="end:O")
)
bars = (
    alt.Chart()
    .mark_bar(width={"band": 0.8}, cornerRadiusEnd=2)
    .encode(
        x=x,
        y=y,
        color=alt.Color(
            "direction:N",
            scale=alt.Scale(domain=["Loses bikes", "Gains bikes"], range=[ui.EMPTY, ui.FILL]),
            legend=alt.Legend(title=None, orient="top", direction="horizontal"),
        ),
        tooltip=[
            alt.Tooltip("hour:O", title="Hour"),
            alt.Tooltip("avg_net:Q", title="Net", format="+.1f"),
            alt.Tooltip("avg_arrivals:Q", title="Arrivals", format=".1f"),
            alt.Tooltip("avg_departures:Q", title="Departures", format=".1f"),
        ],
    )
)
zero = alt.Chart().mark_rule(color=ui.MUTED).encode(y=alt.datum(0))
chart = (
    alt.layer(bands, bars, zero, data=p)
    .properties(width=520, height=220)
    .facet(column=alt.Column("day:N", sort=list(ui.DAY_TYPES.values()), title=None))
    .properties(
        title=ui.chart_title(
            "Net flow by hour",
            "Arrivals minus departures, per day. Shaded: the 7-10am and 4-7pm peaks.",
        )
    )  # fmt: skip
)
st.altair_chart(ui.chart_config(chart), use_container_width=False)
with st.expander("Table view"):
    t = p.pivot(index="hour", columns="day", values="avg_net").reset_index()
    st.dataframe(t, hide_index=True, use_container_width=True)
