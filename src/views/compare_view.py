"""Nyame dashboard page: compare documents. Upload any files and Nyame checks whether they add up."""
import os
import uuid
from datetime import datetime

import pandas as pd
import streamlit as st

from documents import DOC_STYLES, build_doc_graph, compare, read_document
from graph_view import graph_html
from ui import header

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UPLOADS_ROOT = os.path.join(PROJECT_FOLDER, "data", "uploads")
# Each visitor gets their own private uploads folder, so nobody can see anyone else's files.
if "session_folder" not in st.session_state:
    st.session_state["session_folder"] = os.path.join(UPLOADS_ROOT, uuid.uuid4().hex)
UPLOADS_FOLDER = st.session_state["session_folder"]


def list_sets(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(n for n in os.listdir(folder) if n.startswith("docs-"))


def table(rows):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ---------- Sidebar ----------
st.sidebar.markdown("#### Upload files to compare")
uploaded = st.sidebar.file_uploader("PDFs, text, CSV or JSON: a resume and a LinkedIn PDF, two reports, anything",
                                    accept_multiple_files=True, key="compare-upload")
if uploaded and st.sidebar.button("Compare these files", type="primary"):
    new_folder = os.path.join(UPLOADS_FOLDER, datetime.now().strftime("docs-%Y%m%d-%H%M%S"))
    os.makedirs(new_folder, exist_ok=True)
    for file in uploaded:
        with open(os.path.join(new_folder, os.path.basename(file.name)), "wb") as out:
            out.write(file.getbuffer())
    st.session_state["doc_set"] = os.path.basename(new_folder)

sets = list_sets(UPLOADS_FOLDER)
if not sets:
    header("Investigate", "Compare documents", "Find the facts in any files and flag what doesn't add up.")
    st.info("No files yet. Upload two or more files in the sidebar, then click **Compare these files**. "
            "Nyame pulls out the facts in each one (names, companies, job titles, dates, GPA, emails, links) "
            "and shows what adds up and what doesn't.")
    st.caption("Tip: on LinkedIn you can save your own profile as a PDF (More → Save to PDF) and compare it to your resume.")
    st.stop()
if st.session_state.get("doc_set") not in sets:
    st.session_state["doc_set"] = sets[-1]
st.sidebar.markdown("#### Your uploads")
chosen = st.sidebar.selectbox("File set", sets, key="doc_set")
folder = os.path.join(UPLOADS_FOLDER, chosen)
st.sidebar.divider()
st.sidebar.caption("Nyame only compares the files you give it. It never looks anyone up online.")

docs = [read_document(os.path.join(root, name), folder)
        for root, _, names in os.walk(folder) for name in sorted(names) if not name.startswith(".")]
result = compare(docs)
readable = [d for d in docs if d["status"] == "read"]

# ---------- Header ----------
header("Investigate", "Compare documents")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Files read", f"{len(readable)} of {len(docs)}")
c2.metric("Facts found", len(result["facts"]))
c3.metric("Agree across files", len(result["agree"]))
c4.metric("Don't add up", len(result["conflicts"]))
c5.metric("Only in one file", len(result["only_one"]))

verdict = result["verdict"]
if verdict == "adds up":
    st.success(f"**This adds up.** {len(result['agree'])} facts match across the files, and nothing Nyame checks "
               "contradicts (dates, job titles, GPA, emails, phone numbers).")
elif verdict == "conflicts":
    st.error(f"**{len(result['conflicts'])} thing(s) don't add up.** See below. Each one shows exactly where "
             "each file says it, so you can check it yourself.")
elif verdict == "nothing shared":
    st.warning("These files don't share any facts, so there is nothing to check against each other.")
else:
    st.info("Only one readable file. Upload at least two to compare them. Facts found in this file are listed below.")

tab_conflicts, tab_agree, tab_graph, tab_only, tab_all, tab_files = st.tabs(
    ["Doesn't add up", "Adds up", "Link graph", "Only in one file", "All facts", "Files"])

with tab_conflicts:
    if not result["conflicts"]:
        st.info("No contradictions found.")
    for c in result["conflicts"]:
        with st.container(border=True):
            st.markdown(f"**{c['problem']}**")
            table([{"says": d["says"], "where": d["where"], "the line": d["line"]} for d in c["details"]])

with tab_agree:
    if not result["agree"]:
        st.info("No facts appear in more than one file.")
    else:
        st.caption("Facts that show up in two or more files. Names are matched even when written a little differently "
                   "(for example 'Brightline Robotics' and 'Brightline Robotics Inc').")
        table([{"fact": g["label"], "kind": g["kind"], "files": len(g["docs"]),
                "found at": " | ".join(sorted({f["where"] for f in g["facts"]}))} for g in result["agree"]])

with tab_graph:
    graph = build_doc_graph(result, shared_only=True)
    st.caption("Files are grey squares. Facts they share link them together. Red stars are things that don't add up. "
               "Hover for where each link comes from.")
    if len(graph.nodes) <= len(readable):
        st.info("No shared facts to draw yet.")
    else:
        st.iframe(graph_html(graph, styles=DOC_STYLES), height=640)

with tab_only:
    if not result["only_one"]:
        st.info("Every fact appears in more than one file." if len(readable) >= 2 else "Upload a second file to see this.")
    for d in readable:
        mine = [g for g in result["only_one"] if g["docs"] == [d["name"]]]
        if mine:
            st.markdown(f"**Only in {d['name']}** ({len(mine)})")
            table([{"fact": g["label"], "kind": g["kind"], "where": g["facts"][0]["where"]} for g in mine])

with tab_all:
    kinds = sorted({f["kind"] for f in result["facts"]})
    picked = st.multiselect("Kinds of facts", kinds, default=kinds)
    table([{"fact": f["as_written"], "kind": f["kind"], "where": f["where"], "the line": f["text"]}
           for f in result["facts"] if f["kind"] in picked])

with tab_files:
    table([{"file": d["name"], "status": d["status"], "note": d["note"],
            "facts": sum(f["doc"] == d["name"] for f in result["facts"])} for d in docs])
