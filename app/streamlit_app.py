"""Entry point for Streamlit Community Cloud: `streamlit run app/streamlit_app.py`."""

import streamlit as st

st.set_page_config(page_title="Citi Bike rebalancing", layout="wide")

pages = [
    st.Page("pages/1_Map.py", title="Map", default=True),
    st.Page("pages/2_Station.py", title="Station"),
    st.Page("pages/5_Live_now.py", title="Live now"),
    st.Page("pages/3_Truck_plan.py", title="Truck plan"),
    st.Page("pages/4_About.py", title="About the data"),
]
st.navigation(pages, position="top").run()
