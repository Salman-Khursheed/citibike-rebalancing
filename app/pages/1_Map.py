import streamlit as st
import ui

from bikeshare import config

ui.setup("Where Citi Bike runs empty, and where it fills up")
s = ui.summary()
st.html(
    f"""<p class="lede">New York, September 2026, {s["clean_trips"]:,} trips. Every workday,
<span class="num">{s["office_pattern"]}</span> stations fill in the morning and empty by evening
(offices), and <span class="num">{s["home_pattern"]}</span> do the reverse (homes).</p>"""
)

df = ui.stations()
left, right = st.columns([4, 8], gap="large")
with left:
    peak_name = st.segmented_control("Peak", list(ui.PEAKS), default="Morning", key="peak")
    peak = ui.PEAKS[peak_name or "Morning"]
    labels = sorted(ui.station_label(r) for _, r in df.iterrows())
    choice = st.selectbox("Find a station", labels, index=None, placeholder="Type a name")
    counts = df[f"{peak}_role"].value_counts()
    rows = [{"r": r, "n": f"{counts.get(r, 0):,}"} for r in config.ROLES]
    rows.append({"r": "Public stations", "n": f"{len(df):,}"})
    st.html(
        f'<div class="sheet"><h3>{peak_name or "Morning"}, {ui.PEAK_HOURS[peak]}</h3>'
        + ui.ledger(
            rows,
            [("r", "Role", False), ("n", "Stations", True)],
            small=lambda r: r["r"] == "Public stations",
        )  # fmt: skip
        + '<p class="note">A station runs empty when it loses bikes on at least 80% of '
        "workdays, by 10 or more on average. Fills up is the mirror.</p></div>"
    )

with right:
    picked = None
    if choice:
        sid = choice.rsplit("(", 1)[1].rstrip(")")
        picked = df[df["station_id"] == sid]
    st.pydeck_chart(ui.station_map(df, peak, highlight=picked), height=560)
    st.html(ui.key_html())
    if picked is not None:
        r = picked.iloc[0]
        st.html(
            f'<p class="note"><b>{r["station_name"]}</b>: {r[f"{peak}_role"].lower()}, '
            f'<span class="num">{ui.signed(r[f"avg_{peak}_net"])}</span> bikes on an average '
            f"workday {ui.PEAK_HOURS[peak]}.</p>"
        )
        if st.button("Open its hourly profile", type="primary"):
            st.session_state["station_id"] = r["station_id"]
            st.switch_page("pages/2_Station.py")
