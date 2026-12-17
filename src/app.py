"""
The Nyame dashboard.
Run from the project folder with:   python3 -m streamlit run src/app.py
"""
import streamlit as st

from emblem import watching_emblem_html, write_emblem_file
from ui import apply_theme
from workspace import sidebar_datasets

st.set_page_config(page_title="Nyame", page_icon=write_emblem_file(), layout="wide")
apply_theme()
st.logo(write_emblem_file(), size="large")
with st.sidebar:
    st.iframe(watching_emblem_html(size=64), height=72)

page = st.navigation([
    st.Page("views/home.py", title="Home", icon=":material/home:", default=True),
    st.Page("views/data_in.py", title="1 · Bring in data", icon=":material/upload:"),
    st.Page("views/review_page.py", title="File review", icon=":material/fact_check:"),
    st.Page("views/web_page.py", title="2 · The web", icon=":material/hub:"),
    st.Page("views/compare.py", title="Compare records", icon=":material/compare_arrows:"),
    st.Page("views/clean.py", title="3 · Clean up", icon=":material/tune:"),
    st.Page("views/charts.py", title="4 · Charts & search", icon=":material/bar_chart:"),
    st.Page("views/save.py", title="5 · Save & history", icon=":material/download:"),
    st.Page("views/maintenance_page.py", title="6 · Maintenance", icon=":material/build:"),
    st.Page("views/about.py", title="How it works", icon=":material/info:"),
])
from assistant_ui import open_chat
if st.sidebar.button("Ask Nyame", icon=":material/auto_awesome:", width="stretch", type="primary"):
    open_chat(page.title)
sidebar_datasets()
page.run()
