"""
The Nyame dashboard.
Run from the project folder with:   python3 -m streamlit run src/app.py
"""
import streamlit as st

from ui import apply_theme, brand

st.set_page_config(page_title="Nyame", page_icon=":material/hub:", layout="wide")
apply_theme()
brand()

page = st.navigation({
    "Workspace": [
        st.Page("views/workspace_view.py", title="Data workspace", icon=":material/dataset:", default=True),
    ],
    "Investigate": [
        st.Page("views/explore_view.py", title="Link explorer", icon=":material/hub:"),
        st.Page("views/case_view.py", title="Case analysis", icon=":material/search:"),
        st.Page("views/compare_view.py", title="Compare documents", icon=":material/fact_check:"),
    ],
})
page.run()
