"""The original eye animation and short routes into each part of the workspace."""

import streamlit as st

from head_view import head_html
from workspace import datasets, load_sample

left, right = st.columns([5, 4], vertical_alignment="center")
with left:
    st.iframe(head_html(560), height=570)
with right:
    st.markdown(
        "<div class='nx-hero'><div class='nx-word'>NYAME</div>"
        "<div class='nx-lede'>Read your files. Check what stands out. Follow each connection back to its source.</div></div>",
        unsafe_allow_html=True,
    )
    a, b = st.columns(2)
    if a.button("Bring in files", type="primary", icon=":material/upload:", width="stretch"):
        st.switch_page("views/data_in.py")
    if b.button("Explore the web", icon=":material/hub:", width="stretch"):
        st.switch_page("views/web_page.py")
    if datasets:
        st.caption(f"{len(datasets)} datasets in this session")
        st.page_link("views/review_page.py", label="Continue file review", icon=":material/fact_check:")
        st.page_link(
            "views/compare.py", label="Search, compare and trace records", icon=":material/compare_arrows:"
        )
    else:
        st.caption("TRY A FICTIONAL WORKSPACE")
        for k, label, desc, icon in [
            ("shop", "PC shop", "Check prices, payments and stock.", "storefront"),
            ("case", "Case file", "Read statements and examine gaps in the timeline.", "folder_open"),
            (
                "plant",
                "Water plant",
                "Compare service records and recurring faults.",
                "precision_manufacturing",
            ),
        ]:
            if st.button(label, icon=f":material/{icon}:", width="stretch", help=desc):
                load_sample(k)
                st.switch_page("views/review_page.py")
            st.caption(desc)
    st.page_link("views/about.py", label="How Nyame works", icon=":material/info:")
