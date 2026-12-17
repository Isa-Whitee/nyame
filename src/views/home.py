"""Page: the front door."""
import streamlit as st

from head_view import head_html
from workspace import datasets

left, right = st.columns([5, 4], vertical_alignment="center")
with left:
    st.iframe(head_html(560), height=570)
with right:
    st.markdown(
        "<div class='nx-hero'>"
        "<div class='nx-word'>NYAME</div>"
        "<div class='nx-lede'>Turns a pile of messy files into one clear picture: who and what is in them, "
        "how it all connects, and in what order it happened.</div>"
        "<div class='nx-sub2'>Named for Nyame, the Akan sky god who sees everything.</div>"
        "</div>", unsafe_allow_html=True)
    steps = [
        ("views/data_in.py", "1 · Bring in data", "Give Nyame your files. He reads them and sorts them into tables.", ":material/upload:"),
        ("views/web_page.py", "2 · The web", "See everything as one picture. Click anything to hear how it connects.", ":material/hub:"),
        ("views/clean.py", "3 · Clean up", "Keep what you want, drop what you don't, one small step at a time.", ":material/tune:"),
        ("views/charts.py", "4 · Charts & search", "Pictures that count for you, and one search box for everything.", ":material/bar_chart:"),
        ("views/save.py", "5 · Save & history", "Download your tables, save them to the database, see where each came from.", ":material/download:"),
        ("views/maintenance_page.py", "6 · Maintenance", "Which machine will break next, and why. Reads work orders, alarms and notes.", ":material/build:"),
    ]
    for page, label, words, icon in steps:
        st.page_link(page, label=label, icon=icon)
        st.markdown(f"<div class='nx-home-step nx-sub2' style='margin:-10px 0 10px 34px'>{words}</div>",
                    unsafe_allow_html=True)
    st.page_link("views/about.py", label="How it works: speed, database, Docker and the AI", icon=":material/info:")
    if datasets:
        st.success(f"You have {len(datasets)} table(s) loaded. Open **The web** to see them connected.")
