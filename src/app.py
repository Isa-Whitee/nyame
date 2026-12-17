"""
The Nyame dashboard.
Run from the project folder with:   python3 -m streamlit run src/app.py
"""
import streamlit as st

from emblem import watching_emblem_html, write_emblem_file
from ui import apply_theme

st.set_page_config(page_title="Nyame · sees all", page_icon=write_emblem_file(), layout="wide")
apply_theme()
st.logo(write_emblem_file(), size="large")
with st.sidebar:
    st.iframe(watching_emblem_html(), height=96)

page = st.navigation([st.Page("views/workspace_view.py", title="Data workspace", icon=":material/visibility:", default=True)],
                     position="hidden")
page.run()
