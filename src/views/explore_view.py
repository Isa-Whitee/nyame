"""Nyame dashboard page: explore ANY set of tables. Nyame works out the columns, the links and the clashes."""
import os
import uuid
from datetime import datetime

import altair as alt
import pandas as pd
import streamlit as st

from explore import (DAY_NAMES, DAY_ORDER, build_data_graph, build_model_graph, clock_text, default_calendars,
                     default_exclusive,
                     discover_links, find_overlaps, load_tables, schedule_rows)
from graph_view import graph_html
from ui import header

MAX_NODES = 400

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAMPLES_FOLDER = os.path.join(PROJECT_FOLDER, "data", "examples")
UPLOADS_ROOT = os.path.join(PROJECT_FOLDER, "data", "uploads")
# Each visitor gets their own private uploads folder, so nobody can see anyone else's files.
if "session_folder" not in st.session_state:
    st.session_state["session_folder"] = os.path.join(UPLOADS_ROOT, uuid.uuid4().hex)
UPLOADS_FOLDER = st.session_state["session_folder"]


def list_folders(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(n for n in os.listdir(folder) if os.path.isdir(os.path.join(folder, n)))


def table(rows):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ---------- Sidebar ----------
st.sidebar.markdown("#### Upload any tables")
uploaded = st.sidebar.file_uploader("CSV, TSV or JSON files: schedules, inventories, logs, anything",
                                    accept_multiple_files=True, key="explore-upload")
if uploaded and st.sidebar.button("Explore these files", type="primary"):
    new_folder = os.path.join(UPLOADS_FOLDER, datetime.now().strftime("data-%Y%m%d-%H%M%S"))
    os.makedirs(new_folder, exist_ok=True)
    for file in uploaded:
        with open(os.path.join(new_folder, os.path.basename(file.name)), "wb") as out:
            out.write(file.getbuffer())
    st.session_state["dataset"] = "Uploaded: " + os.path.basename(new_folder)

# Only show what this visitor uploaded. The app starts empty.
choices = ["Uploaded: " + n for n in list_folders(UPLOADS_FOLDER)]
if not choices:
    header("Investigate", "Link explorer", "Upload tables. Nyame profiles every column, discovers joins between files and finds clashes.")
    st.info("No data yet. Upload CSV, TSV or JSON files in the sidebar, then click **Explore these files**.")
    st.stop()
if st.session_state.get("dataset") not in choices:
    st.session_state["dataset"] = choices[-1]
choice = st.sidebar.selectbox("Dataset", choices, key="dataset")
kind, name = choice.split(": ", 1)
folder = os.path.join(UPLOADS_FOLDER, name)

tables = load_tables(folder)
if not tables:
    st.info("No tables found in this folder. Upload CSV, TSV or JSON files.")
    st.stop()

kinds, links = discover_links(tables)
graph, styles = build_data_graph(tables, kinds)
items = schedule_rows(tables, kinds)

table_names = [t["name"] for t in tables]
calendars = st.sidebar.multiselect("Tables that are one calendar (flag any overlap)", table_names,
                                   default=default_calendars(table_names), key=f"calendars-{name}")
kind_names = sorted(set(kinds.values()))
exclusive = st.sidebar.multiselect("Things that can't be in two places at once", kind_names,
                                   default=default_exclusive(kind_names), key=f"exclusive-{name}")
clashes = find_overlaps(items, set(calendars), set(exclusive))

# ---------- Header ----------
header("Link explorer", "Your uploaded files" if kind == "Uploaded" else name.replace("_", " "))
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Tables", len(tables))
c2.metric("Rows", sum(len(t["rows"]) for t in tables))
c3.metric("Kinds of things", len(set(kinds.values())))
c4.metric("Links found between files", len(links))
c5.metric("Clashes", len(clashes))

tabs = st.tabs(["Data model", "Link graph", "Time view", "Clashes", "Tables"])

# ---------- Data model ----------
with tabs[0]:
    st.caption("Nyame read every column and decided what it holds. Then it compared values across files "
               "to find columns that hold the same things, and linked them. Nobody told it the structure.")
    left, right = st.columns(2)
    with left:
        st.markdown("#### Kinds of things it found")
        by_kind = {}
        for (tname, column), k in kinds.items():
            by_kind.setdefault(k, []).append(f"{tname} → {column}")
        table([{"kind": k, "found in": ", ".join(v)} for k, v in sorted(by_kind.items())])
    with right:
        st.markdown("#### Links between files")
        if links:
            table(links)
        else:
            st.info("No shared values between files.")
    st.markdown("#### Every column")
    table([{"table": t["name"], "column": c, "Nyame thinks it holds": t["profile"][c],
            "example": next((row.get(c) for _, row in t["rows"] if row.get(c)), "")}
           for t in tables for c in t["columns"]])

# ---------- Link graph ----------
with tabs[1]:
    controls, view = st.columns([1, 4])
    with controls:
        st.markdown("#### Focus on one thing")
        options = ["(the shape of the data)"] + sorted(f"{n['type']}: {n['label']}" for n in graph.nodes.values() if n["type"] != "Row")
        focus = st.selectbox("Show what connects to", options, key=f"focus-{name}")
        steps = st.slider("How many links away", 1, 3, 1 if len(graph.nodes) > MAX_NODES else 2)
    focus_node = None
    note = ""
    if focus == "(the shape of the data)":
        if len(graph.nodes) > MAX_NODES:
            shown, shown_styles = build_model_graph(tables, kinds)
            note = (f"The full web has {len(graph.nodes):,} things, too many to read at once. This is its shape: "
                    "each table and the kinds of things that connect them. Pick a thing on the left to zoom in.")
        else:
            shown, shown_styles = graph, styles
    else:
        focus_kind, focus_label = focus.split(": ", 1)
        focus_node = next(n["id"] for n in graph.nodes.values() if n["type"] == focus_kind and n["label"] == focus_label)
        shown, shown_styles = graph.around(focus_node, steps), styles
        if len(shown.nodes) > MAX_NODES:
            keep = [focus_node] + [n for n in shown.nodes if n != focus_node][:MAX_NODES - 1]
            note = f"Showing {MAX_NODES} of {len(shown.nodes):,} linked things. Use fewer links away to see all of them."
            shown = shown.subgraph(set(keep))
    with view:
        if note:
            st.caption(note)
        st.iframe(graph_html(shown, styles=shown_styles), height=760)
    if focus_node:
        st.markdown(f"#### Directly linked to {focus}")
        table([{"linked": graph.nodes[o]["label"], "type": graph.nodes[o]["type"], "how": e["label"], "evidence": e["evidence"]}
               for o, e in graph.neighbors(focus_node)])

# ---------- Time view ----------
with tabs[2]:
    if not items:
        st.info("No table here has a start time and an end time, so there's nothing to draw on a clock.")
    else:
        clashing = {(r["table"], r["line"]) for c in clashes for r in c["rows"]}
        has_days = any(d != "*" for it in items for d in it["days"])
        group_options = (["day"] if has_days else []) + kind_names
        default_group = "day" if has_days else (exclusive[0] if exclusive else kind_names[0])
        left, right = st.columns([1, 3])
        group_by = left.selectbox("One row per", group_options, index=group_options.index(default_group),
                                  key=f"group-{name}")
        bars = []
        for it in items:
            keys = [DAY_NAMES[d] for d in it["days"]] if group_by == "day" else [it["things"].get(group_by, "(none)")]
            for key in keys:
                bars.append({"row": key, "start": it["start"] / 60, "end": it["end"] / 60, "what": it["label"],
                             "table": it["table"], "time": f"{clock_text(it['start'])}–{clock_text(it['end'])}",
                             "status": "Clash" if (it["table"], it["line"]) in clashing else "OK"})
        df = pd.DataFrame(bars)
        groups = df["row"].nunique()
        if groups > 40:
            only = right.toggle("Only rows with a clash", value=True, key=f"only-{name}")
            if only:
                df = df[df["row"].isin(set(df[df["status"] == "Clash"]["row"]))]
            st.caption(f"{groups:,} rows in total; showing {df['row'].nunique():,}.")
        order = [DAY_NAMES[d] for d in DAY_ORDER] if group_by == "day" else sorted(df["row"].unique())
        chart = (
            alt.Chart(df).mark_bar(cornerRadius=4, height=12)
            .encode(
                x=alt.X("start:Q", title="Hour of day", scale=alt.Scale(domain=[max(0, df["start"].min() - 0.5), min(24, df["end"].max() + 0.5)])),
                x2="end:Q",
                y=alt.Y("row:N", sort=[o for o in order if o in set(df["row"])], title=None),
                yOffset=alt.YOffset("table:N"),
                color=alt.Color("status:N", scale=alt.Scale(domain=["Clash", "OK"], range=["#ff5a5f", "#4f9cf9"]),
                                legend=alt.Legend(title=None, orient="top")),
                tooltip=["what", "row", "time", "table", "status"],
            )
            .properties(height=max(200, 34 * df["row"].nunique()))
        )
        st.altair_chart(chart, width="stretch")
        st.caption("Each bar is one row with a start and end time. Red bars are part of a clash. Hover for details.")

# ---------- Clashes ----------
with tabs[3]:
    st.caption("Double-booked: two rows overlap in time and share something that can't be in two places at once (pick these "
               "in the sidebar), found by following links between files. Calendar overlap: two rows in a table you marked as one calendar overlap at all.")
    if not clashes:
        st.success("No clashes found.")
    if len(clashes) > 50:
        st.caption(f"Showing the first 50 of {len(clashes):,}.")
    for c in clashes[:50]:
        with st.expander(f"{c['kind']}: {c['message']}", expanded=len(clashes) <= 5):
            table([{**r["row"], "file": r["table"], "line": r["line"]} for r in c["rows"]])

# ---------- Tables ----------
with tabs[4]:
    for t in tables:
        with st.expander(f"{t['name']} ({len(t['rows']):,} rows)"):
            table([row for _, row in t["rows"][:2000]])
            for p in t["problems"]:
                st.warning(p)
