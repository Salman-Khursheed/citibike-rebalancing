from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pandas as pd
import pydeck as pdk
import streamlit as st
import ui

from bikeshare import config, gbfs

ui.setup("Pilot stations right now")
st.html(
    """<p class="lede">Which of the 27 truck-plan stations have no bike to rent (empty) or no
free dock to return one (full) at this moment, from Citi Bike's live feed. The feed updates every
minute; this page reads it at most once a minute.</p>"""
)

pilot = ui.pilot()
result = ui.live()

if not result["ok"]:
    st.html(
        """<div class="sheet"><h3>The live feed is not answering right now</h3>
<p class="note">Nothing below can be shown until it is back. The rest of the app does not depend
on it; try this page again in a minute.</p></div>"""
    )
    st.caption(f"Detail: {result['error']}")
    st.stop()

snap = result["snapshot"]
ny = ZoneInfo(config.COLLECTOR_TZ)
feed_time = datetime.fromtimestamp(snap.last_updated, tz=UTC)
age_min = max(0, (datetime.now(tz=UTC) - feed_time).total_seconds() / 60)

rows = []
for _, p in pilot.iterrows():
    s = snap.stations.get(p["station_id"])
    rows.append(
        {
            "station_id": p["station_id"],
            "name": p["station_name"],
            "group": p["pilot"],
            "lat": p["lat"],
            "lon": p["lon"],
            "bikes": "" if s is None else s["bikes"],
            "docks": "" if s is None else s["docks"],
            "state": gbfs.state(s),
        }
    )
df = pd.DataFrame(rows)
counts = df["state"].value_counts()
n_empty, n_full = int(counts.get(gbfs.EMPTY, 0)), int(counts.get(gbfs.FULL, 0))

local = feed_time.astimezone(ny)
stamp = f"{local.day} {local:%B %Y, %H:%M}"
st.html(
    f"""<div class="sheet"><h3>Feed time {stamp} New York</h3>
<p class="note">{ui.minutes_ago(age_min)}</p>
<div class="figures">
<div><p class="label">Empty: no bike to rent</p><p class="figure empty">{n_empty}</p></div>
<div><p class="label">Full: no dock free</p><p class="figure fill">{n_full}</p></div>
<div><p class="label">Pilot stations</p><p class="figure">{len(df)}</p></div>
</div></div>"""
)

order = {gbfs.EMPTY: 0, gbfs.FULL: 1, gbfs.OFFLINE: 2, gbfs.MISSING: 3, gbfs.OK: 4}
table = df.sort_values(["state", "group", "name"], key=lambda c: c.map(order) if c.name == "state"
                       else c)  # fmt: skip
left, right = st.columns([7, 5], gap="large")
with left:
    st.html(
        '<div class="sheet"><h3>Each pilot station</h3>'
        + ui.ledger(
            table.to_dict("records"),
            [
                ("name", "Station", False),
                ("group", "Group", False),
                ("bikes", "Bikes", True),
                ("docks", "Docks", True),
                ("state", "Now", False),
            ],  # fmt: skip
            point=lambda r: r["state"] == gbfs.EMPTY,
            fill=lambda r: r["state"] == gbfs.FULL,
            small=lambda r: r["state"] in (gbfs.OFFLINE, gbfs.MISSING),
        )
        + '<p class="note">Home stations should have bikes before the 7-10am drain; office '
        "stations should have free docks before it.</p></div>"
    )
with right:
    colour = {
        gbfs.EMPTY: [170, 55, 0, 235],
        gbfs.FULL: [0, 98, 161, 235],
        gbfs.OK: [140, 147, 153, 200],
        gbfs.OFFLINE: [229, 234, 239, 255],
        gbfs.MISSING: [229, 234, 239, 255],
    }
    m = df.copy()
    m["color"] = m["state"].map(colour)
    layer = pdk.Layer(
        "ScatterplotLayer",
        data=m,
        get_position=["lon", "lat"],
        get_fill_color="color",
        get_radius=90,
        radius_min_pixels=6,
        stroked=True,
        get_line_color=[6, 14, 21, 255],
        line_width_min_pixels=1.5,
        pickable=True,
    )
    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(
            latitude=float(m["lat"].mean()), longitude=float(m["lon"].mean()), zoom=11.8
        ),
        map_provider="carto",
        map_style=pdk.map_styles.CARTO_LIGHT,
        tooltip={
            "html": "<b>{name}</b><br/>{state}<br/>{bikes} bikes, {docks} docks",
            "style": {
                "backgroundColor": ui.SHEET,
                "color": ui.INK_2,
                "fontFamily": "Newsreader",
                "borderRadius": "0",
            },
        },  # fmt: skip
        height=520,
    )
    st.pydeck_chart(deck, height=520)
    st.html(
        '<p class="key"><span class="empty"><i></i>Empty</span>'
        '<span class="fill"><i></i>Full</span><span class="balanced"><i></i>Has bikes and docks'
        '</span><span class="pilot"><i></i>Not in service or not in the feed</span></p>'
    )
st.caption(
    "Live data: Citi Bike's public [GBFS feed](https://citibikenyc.com/system-data), "
    "used under the [NYCBS Data Use Policy](https://citibikenyc.com/data-sharing-policy). "
    "This app is not affiliated with or endorsed by Citi Bike or Lyft."
)
