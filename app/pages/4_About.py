import streamlit as st
import ui

ui.setup("About the data")
card = (ui.ROOT / "DATA_CARD.md").read_text(encoding="utf-8")
st.markdown(card.split("\n", 1)[1])  # drop the card's own title; the page has one
