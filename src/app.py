"""
The Nyame dashboard.
Run from the project folder with:   python3 -m streamlit run src/app.py
"""
import streamlit as st

st.set_page_config(page_title="Nyame", layout="wide")
st.sidebar.markdown("## NYAME")
st.sidebar.caption("Sees the whole picture.")

page = st.navigation([
    st.Page("views/case_view.py", title="Case analysis", icon=":material/search:", default=True),
    st.Page("views/explore_view.py", title="Explore any data", icon=":material/hub:"),
    st.Page("views/compare_view.py", title="Compare documents", icon=":material/fact_check:"),
])
page.run()
