"""Page: give Nyame your files (or paste text), and look at what he read."""
import os

import pandas as pd
import streamlit as st

from intake import read_any, read_text
from pipeline import profile
from ui import pill
from workspace import (KIND_COLORS, KIND_WORDS, SAMPLES, add_results, datasets, explain, load_sample,
                       pick_dataset, show, state)

explain("1", "Bring in data",
        "Give Nyame your files. He reads them like a book and sorts what's inside into neat tables, "
        "and writes down every name, phone number, place and amount he finds in the writing.",
        ["Drop in any files: spreadsheets, PDFs, notes, logs, JSON, databases… as many as you like at once.",
         "Or paste text you copied from anywhere.",
         "Or load a practice set: a made-up **case file**, or a made-up **water plant**'s maintenance records.",
         "Then look at the tables below, and go to **The web** to see how it all connects."])

up, paste, practice = st.columns([5, 4, 3])
with up:
    st.markdown("<div class='nx-card-h'>Upload files</div>", unsafe_allow_html=True)
    uploads = st.file_uploader("Any kind of file", accept_multiple_files=True, key="ws-upload",
                               label_visibility="collapsed")
    if uploads and st.button("Read these files", type="primary", width="stretch"):
        added = []
        with st.spinner("Reading…"):
            for f in uploads:
                added += add_results(read_any(f.name, f.getvalue()))
        st.success(f"Read {len(uploads)} file(s) into {len(added)} table(s).")
with paste:
    st.markdown("<div class='nx-card-h'>Paste text or a table</div>", unsafe_allow_html=True)
    pasted = st.text_area("Paste", height=110, key="ws-paste", label_visibility="collapsed",
                          placeholder="Paste CSV, JSON, a web table, or any writing…")
    pasted_name = st.text_input("Give it a name", value="pasted", key="ws-paste-name")
    if st.button("Read pasted text", width="stretch") and pasted.strip():
        add_results(read_text(pasted_name or "pasted", pasted))
        st.rerun()
with practice:
    st.markdown("<div class='nx-card-h'>Practice files</div>", unsafe_allow_html=True)
    for which, (folder, label, words) in SAMPLES.items():
        if os.path.isdir(folder) and st.button(label, key=f"sample-{which}", width="stretch", help=words):
            load_sample(which)
            st.rerun()
    st.caption("Everything in them is invented.")

if not datasets:
    st.stop()

st.markdown("<div class='nx-section'>What Nyame read</div>", unsafe_allow_html=True)
m = st.columns(4)
m[0].metric("Tables", len(datasets))
m[1].metric("Rows", f"{sum(len(d['frame']) for d in datasets.values()):,}")
m[2].metric("From files", len({d['source'] for d in datasets.values() if not d['parent']}))
m[3].metric("Things found in writing", f"{sum(len(d['frame']) for d in datasets.values() if d['kind'] == 'entities'):,}")

active = pick_dataset("Look at a table")
current = datasets[active]
frame = current["frame"]
kind = "derived" if current["parent"] else current["kind"]
st.markdown(f"{pill(KIND_WORDS.get(kind, kind), KIND_COLORS.get(kind, '#8d99ae'))} from `{current['source']}` · {current['note']}",
            unsafe_allow_html=True)
if frame.empty:
    st.warning(f"Nothing inside: {current['note']}.")
else:
    left, right = st.columns([3, 2])
    with left:
        st.caption("The table, first 1,000 rows")
        show(frame.head(1000), height=400)
    with right:
        st.caption("Each column, and what Nyame thinks it holds")
        show(profile(frame), height=400)
with st.expander(f"Reading log: every file and what happened to it ({len(state['ws_log'])})"):
    show(pd.DataFrame(state["ws_log"]))
st.page_link("views/web_page.py", label="Next: see how it all connects in The web", icon=":material/hub:")
