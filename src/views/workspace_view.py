"""
Nyame dashboard page: the data workspace.
Bring in ANY data (files of any type, or pasted text), shape it with a step-by-step pipeline,
link it into an object graph, chart it, search across all of it, see where every dataset came from,
and export the result. Everything lives in this visitor's session only.
"""
import io
import json
import os
import re
from collections import Counter

import altair as alt
import pandas as pd
import streamlit as st

from explore import build_data_graph, build_model_graph, discover_links, tables_from_frames
from graph import CaseGraph
from graph_view import graph_html
from nyame_view import nyame_html
from intake import entities_table, read_any, read_text, unique_name
from pipeline import (AGGREGATES, CAST_TYPES, EXTRACT_KINDS, OPERATORS, OPS, apply_pipeline, column_kind, describe,
                      geo_columns, profile, search)
from ui import PALETTE, empty, flow, header, pill

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAMPLE_FOLDER = os.path.join(PROJECT_FOLDER, "data", "raw", "case_MOCK-031_homicide")
MAX_GRAPH_NODES = 400
KIND_COLORS = {"table": "#4c90f0", "document": "#b48ead", "entities": "#f4b942", "file": "#8d99ae", "derived": "#3ddc97"}

state = st.session_state
state.setdefault("ws", {})          # name -> {"frame", "kind", "source", "note", "parent", "steps"}
state.setdefault("ws_steps", {})    # name -> draft pipeline steps for that dataset
state.setdefault("ws_log", [])      # what happened on intake
datasets = state["ws"]


def frames():
    return {name: d["frame"] for name, d in datasets.items()}


def add_results(results):
    added = []
    for r in results:
        name = unique_name(r["name"], datasets)
        datasets[name] = {"frame": r["frame"], "kind": r["kind"], "source": r["source"], "note": r["note"],
                          "parent": None, "steps": []}
        state["ws_log"].append({"dataset": name, "kind": r["kind"], "from": r["source"], "result": r["note"]})
        added.append(name)
    if added:
        state["ws_active"] = added[0]
    return added


def show(frame, height=None):
    st.dataframe(frame, hide_index=True, width="stretch", height=height or "auto")


# ================= Sidebar: intake =================
st.sidebar.markdown("#### Bring in data")
uploads = st.sidebar.file_uploader(
    "Any files: CSV, Excel, JSON, Parquet, XML, HTML, SQLite, PDF, text, logs…",
    accept_multiple_files=True, key="ws-upload")
if uploads and st.sidebar.button("Load into workspace", type="primary", width="stretch"):
    names = []
    with st.spinner("Reading files…"):
        for f in uploads:
            names += add_results(read_any(f.name, f.getvalue()))
    st.sidebar.success(f"Loaded {len(names)} dataset(s).")

with st.sidebar.expander("Paste data or text"):
    pasted_name = st.text_input("Name", value="pasted", key="ws-paste-name")
    pasted = st.text_area("CSV, JSON, HTML table or plain text", height=140, key="ws-paste")
    if st.button("Load pasted data", width="stretch") and pasted.strip():
        add_results(read_text(pasted_name or "pasted", pasted))
        st.rerun()

if os.path.isdir(SAMPLE_FOLDER) and st.sidebar.button("Load a sample (fictional case files)", width="stretch"):
    for file_name in sorted(os.listdir(SAMPLE_FOLDER)):
        path = os.path.join(SAMPLE_FOLDER, file_name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                add_results(read_any(file_name, f.read()))
    state["ws_active"] = next((n for n, d in datasets.items() if d["kind"] == "table"), state.get("ws_active"))
    st.rerun()

if datasets:
    st.sidebar.markdown("#### Datasets")
    for name, d in list(datasets.items()):
        left, right = st.sidebar.columns([5, 1])
        kind = "derived" if d["parent"] else d["kind"]
        left.markdown(f"{pill(kind, KIND_COLORS.get(kind, '#8d99ae'))} `{name}`", unsafe_allow_html=True)
        if right.button("✕", key=f"rm-{name}", help=f"Remove {name}"):
            datasets.pop(name)
            state["ws_steps"].pop(name, None)
            st.rerun()

# ================= Header =================
header("Nyame · the all-seeing", "Nothing in your data is hidden from him.",
       "Drop in any mix of files. Nyame reads each one, types every column, pulls entities out of free text, "
       "links datasets that share values, and lets you build repeatable pipelines on top. Nothing leaves your session.")

if not datasets:
    st.iframe(nyame_html(None, height=640, landing=True), height=650)
    cols = st.columns(4)
    for col, (title, body) in zip(cols, [
        ("He reads anything", "Spreadsheets, databases, JSON, XML, web tables, PDFs, notes and logs. Every Excel sheet and every SQLite table becomes its own dataset."),
        ("He reshapes it", "Filter, join, group, pivot, split, pull emails and money out of text, derive new columns. Each step shows its row count."),
        ("He sees the links", "Every thing in your data becomes a point of light in Nyame's body. Switch to Web to see how it all connects."),
        ("He tells you", "Charts, maps, search across everything and lineage. Export to CSV, Excel, JSON or Parquet, plus the pipeline recipe."),
    ]):
        col.markdown(f"<div class='nx-card'><b>{title}</b><br><span style='color:#8b98a9'>{body}</span></div>",
                     unsafe_allow_html=True)
    st.caption("Upload files or paste data in the sidebar, or load the fictional sample case to try it.")
    st.stop()

# ================= Active dataset + metrics =================
names = list(datasets)
if state.get("ws_active") not in names:
    state["ws_active"] = names[-1]
active = st.selectbox("Active dataset", names, key="ws_active",
                      format_func=lambda n: f"{n}   ·   {len(datasets[n]['frame']):,} rows × {len(datasets[n]['frame'].columns)} cols")
current = datasets[active]
frame = current["frame"]

total_rows = sum(len(d["frame"]) for d in datasets.values())
entity_rows = sum(len(d["frame"]) for d in datasets.values() if d["kind"] == "entities")
m = st.columns(5)
m[0].metric("Datasets", len(datasets))
m[1].metric("Total rows", f"{total_rows:,}")
m[2].metric("Columns", sum(len(d["frame"].columns) for d in datasets.values()))
m[3].metric("Entities found", f"{entity_rows:,}")
m[4].metric("Pipelines saved", sum(1 for d in datasets.values() if d["parent"]))

tabs = st.tabs(["Overview", "Pipeline builder", "Object graph", "Analyze", "Search", "Lineage", "Export"])

# ================= Overview =================
with tabs[0]:
    kind = "derived" if current["parent"] else current["kind"]
    st.markdown(f"{pill(kind, KIND_COLORS.get(kind, '#8d99ae'))} from `{current['source']}` · {current['note']}",
                unsafe_allow_html=True)
    if frame.empty:
        st.warning(f"Nothing to show: {current['note']}.")
    else:
        left, right = st.columns([3, 2])
        with left:
            st.markdown("##### Preview")
            show(frame.head(1000), height=420)
        with right:
            st.markdown("##### Column profile")
            show(profile(frame), height=420)
    with st.expander(f"Intake log ({len(state['ws_log'])} datasets read)"):
        show(pd.DataFrame(state["ws_log"]))


# ================= Pipeline builder =================
def step_form(op, cols, others):
    """The inputs for one kind of step. Returns the step, or None until it's filled in."""
    k = f"pf-{op}"
    if op == "filter":
        a, b, c = st.columns([2, 2, 3])
        column = a.selectbox("Column", cols, key=k + "c")
        operator = b.selectbox("Condition", OPERATORS, key=k + "o")
        value = "" if operator in ("is blank", "is not blank") else c.text_input(
            "Value" + (" (comma-separated)" if operator == "is one of" else ""), key=k + "v")
        return {"op": op, "column": column, "operator": operator, "value": value}
    if op in ("select", "drop", "dedupe"):
        label = "Columns" if op != "dedupe" else "Duplicate when these match (empty = whole row)"
        chosen = st.multiselect(label, cols, key=k + "c")
        return {"op": op, "columns": chosen} if chosen or op == "dedupe" else None
    if op == "rename":
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "new_name": b.text_input("New name", key=k + "n")}
    if op == "cast":
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"), "to": b.selectbox("To", CAST_TYPES, key=k + "t")}
    if op == "derive":
        a, b = st.columns([1, 3])
        name = a.text_input("New column", key=k + "n")
        formula = b.text_input("Formula", placeholder="price * quantity   ·   `unit cost` / 100   ·   score > 80", key=k + "f")
        return {"op": op, "name": name, "formula": formula} if name and formula else None
    if op == "fill":
        a, b, c = st.columns([3, 1, 2])
        chosen = a.multiselect("Columns (empty = all)", cols, key=k + "c")
        method = b.selectbox("With", ["value", "forward", "mean"], key=k + "m")
        value = c.text_input("Value", key=k + "v") if method == "value" else ""
        return {"op": op, "columns": chosen, "method": None if method == "value" else method, "value": value}
    if op == "replace":
        a, b, c = st.columns(3)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "pattern": b.text_input("Find (regex)", key=k + "p"), "replacement": c.text_input("Replace with", key=k + "r")}
    if op == "extract":
        a, b, c = st.columns(3)
        column = a.selectbox("From column", cols, key=k + "c")
        kind = b.selectbox("What", EXTRACT_KINDS, key=k + "k")
        pattern = c.text_input("Regex", key=k + "p") if kind == "custom regex" else ""
        name = c.text_input("New column name", value=f"{column}_{kind.replace(' ', '_')}", key=k + "n")
        return {"op": op, "column": column, "kind": kind, "pattern": pattern, "name": name}
    if op in ("split", "explode"):
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "separator": b.text_input("Separator", value=",", key=k + "s")}
    if op == "sort":
        a, b = st.columns([3, 1])
        chosen = a.multiselect("Sort by", cols, key=k + "c")
        return {"op": op, "columns": chosen, "descending": b.toggle("High to low", key=k + "d")} if chosen else None
    if op == "group":
        by = st.multiselect("Group by", cols, key=k + "b")
        a, b = st.columns(2)
        measures = a.multiselect("Summarize columns", cols, key=k + "m")
        funcs = b.multiselect("With", AGGREGATES, default=["count"], key=k + "f")
        aggs = [{"column": by[0] if by else cols[0], "func": "count"}] if "count" in funcs else []
        aggs += [{"column": c, "func": f} for c in measures for f in funcs if f != "count"]
        return {"op": op, "by": by, "aggregations": aggs} if by else None
    if op == "pivot":
        a, b, c, d = st.columns(4)
        index = a.multiselect("Rows", cols, key=k + "i")
        column = b.selectbox("Columns", cols, key=k + "c")
        values = c.selectbox("Values", [""] + cols, key=k + "v")
        func = d.selectbox("With", ["count", "sum", "mean", "min", "max"], key=k + "f")
        return {"op": op, "index": index, "columns": column, "values": values, "func": func} if index else None
    if op == "join":
        if not others:
            st.info("Load or save another dataset first.")
            return None
        a, b, c, d = st.columns(4)
        other = a.selectbox("Dataset", others, key=k + "d")
        left = b.selectbox("This column", cols, key=k + "l")
        right = c.selectbox("Equals its column", list(datasets[other]["frame"].columns), key=k + "r")
        how = d.selectbox("Keep", ["left", "inner", "outer", "right"], key=k + "h",
                          format_func=lambda h: {"left": "all rows here", "inner": "only matches",
                                                 "outer": "everything", "right": "all rows there"}[h])
        return {"op": op, "dataset": other, "left_on": left, "right_on": right, "how": how}
    if op == "union":
        if not others:
            st.info("Load or save another dataset first.")
            return None
        return {"op": op, "dataset": st.selectbox("Dataset", others, key=k + "d")}
    if op in ("sample", "limit"):
        return {"op": op, "n": st.number_input("Rows", 1, 1_000_000, 100, key=k + "n")}
    return None


with tabs[1]:
    steps = state["ws_steps"].setdefault(active, [])
    result, run_log, error = apply_pipeline(frame, steps, frames())
    others = [n for n in names if n != active]

    chain = [{"n": "SOURCE", "w": active, "r": f"{len(frame):,} rows", "cls": "src"}]
    for entry in run_log:
        chain.append({"n": f"STEP {entry['step']}", "w": entry["what"], "r": f"{entry['rows in']:,} → {entry['rows out']:,} rows"})
    if error:
        chain.append({"n": f"STEP {len(run_log) + 1} · FAILED", "w": describe(steps[len(run_log)]), "r": "see below", "cls": "bad"})
    chain.append({"n": "OUTPUT", "w": f"{len(result.columns)} columns", "r": f"{len(result):,} rows", "cls": "out"})
    flow(chain)
    if error:
        st.error(error)

    left, right = st.columns([2, 3])
    with left:
        st.markdown("##### Add a step")
        op = st.selectbox("Step", list(OPS), format_func=lambda o: f"{o.title()} — {OPS[o]}", key="pf-op")
        cols = [str(c) for c in result.columns] or ["(no columns)"]
        step = step_form(op, cols, others)
        if st.button("Add step", type="primary", disabled=step is None):
            steps.append(step)
            st.rerun()
    with right:
        st.markdown("##### Steps")
        if not steps:
            st.caption("No steps yet. The output is the source as it is.")
        for i, s in enumerate(steps):
            a, b, c = st.columns([8, 1, 1])
            a.markdown(f"`{i + 1}` {describe(s)}")
            if b.button("↑", key=f"up-{active}-{i}", disabled=i == 0, help="Move up"):
                steps[i - 1], steps[i] = steps[i], steps[i - 1]
                st.rerun()
            if c.button("✕", key=f"del-{active}-{i}", help="Remove step"):
                steps.pop(i)
                st.rerun()
        if steps:
            a, b, c = st.columns([3, 2, 1])
            new_name = a.text_input("Save output as", value=f"{active}_v{sum(1 for d in datasets.values() if d['parent'] == active) + 1}",
                                    label_visibility="collapsed")
            if b.button("Save as dataset", type="primary", disabled=bool(error), width="stretch"):
                name = unique_name(new_name.strip() or f"{active}_out", datasets)
                datasets[name] = {"frame": result, "kind": "table", "source": active,
                                  "note": f"{len(result):,} rows from {len(steps)} step(s)", "parent": active,
                                  "steps": list(steps)}
                state["ws_active"] = name
                st.rerun()
            if c.button("Clear", width="stretch"):
                steps.clear()
                st.rerun()
    st.markdown("##### Output preview")
    show(result.head(500), height=360)

# ================= Object graph =================
def draw_web(g, styles, height=740):
    """Nyame's sight (the glowing figure) or the classic network canvas, as the visitor chooses."""
    if look == "Nyame's sight":
        st.iframe(nyame_html(g, styles=styles, height=height), height=height + 10)
    else:
        st.iframe(graph_html(g, height=height, styles=styles), height=height + 10)


with tabs[2]:
    a, b = st.columns([3, 2])
    with a:
        mode = st.segmented_control("Graph", ["Linked records", "Entities in text", "Data model"], default="Linked records",
                                    key="graph-mode") or "Linked records"
    with b:
        look = st.segmented_control("Look", ["Nyame's sight", "Network"], default="Nyame's sight",
                                    key="graph-look") or "Nyame's sight"
    limit = 3000 if look == "Nyame's sight" else MAX_GRAPH_NODES
    usable = [n for n in names if not datasets[n]["frame"].empty]
    # Records link best between real tables; entity mode reads text from anything.
    tables_only = [n for n in usable if datasets[n]["kind"] == "table"]
    with_text = [n for n in usable if datasets[n]["kind"] in ("table", "document")]
    default = (with_text if mode == "Entities in text" else tables_only or usable)[:8]
    chosen = st.multiselect("Datasets in the graph", usable, default=default, key=f"graph-sets-{mode}")
    picked = {n: datasets[n]["frame"] for n in chosen}
    if not picked:
        st.info("Pick at least one dataset.")
    elif mode == "Entities in text":
        # Files become hubs; every email, phone, name, amount... becomes a node. Shared ones bridge files.
        parts = []
        for n, f in picked.items():
            ents = f if datasets[n]["kind"] == "entities" else entities_table(f.head(5000), n)
            if datasets[n]["kind"] == "entities":
                ents = ents.assign(source=n)
            parts.append(ents.head(4000))
        ents = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        if ents.empty:
            st.info("No emails, phones, names, money, dates or links found in these datasets' text.")
        else:
            ents["key"] = ents["kind"] + ":" + ents["value"].str.lower()
            spread = ents.groupby("key")["source"].nunique()
            counts = ents["key"].value_counts()
            only_shared = st.toggle("Only entities found in 2+ datasets", value=len(picked) > 1 and (spread > 1).any())
            keys = spread[spread > 1].index if only_shared else counts.index
            keys = sorted(keys, key=lambda k: (-spread[k], -counts[k]))[:limit]
            g, styles = CaseGraph(), {"Dataset": {"color": "#8d99ae", "shape": "box", "size": 22}}
            for i, kind in enumerate(sorted(ents["kind"].unique())):
                styles[kind] = {"color": PALETTE[i % len(PALETTE)], "shape": ["dot", "diamond", "hexagon", "triangle"][i % 4], "size": 16}
            keep = set(keys)
            for (src, key), group in ents[ents["key"].isin(keep)].groupby(["source", "key"]):
                first = group.iloc[0]
                hub = g.add_node(f"ds:{src}", src, "Dataset", f"dataset: {src}")
                node = g.add_node(f"ent:{key}", first["value"], first["kind"],
                                  f"{first['kind']}: {first['value']}\nfound in: {spread[key]} dataset(s)\nmentions: {counts[key]}")
                rows = ", ".join(str(r) for r in group["row"].head(5))
                g.add_edge(hub, node, "mentions", f"{src}, row {rows}{'…' if len(group) > 5 else ''}")
            draw_web(g, styles)
            st.caption(f"{len(keep):,} entities shown. Entities in more than one dataset link those datasets together.")
    else:
        tables = tables_from_frames(picked)
        kinds, links = discover_links(tables)
        if mode == "Data model" or not kinds:
            g, styles = build_model_graph(tables, kinds)
            if not kinds:
                st.caption("No shared values between these datasets yet, so this is each dataset on its own.")
            draw_web(g, styles, 640)
        else:
            g, styles = build_data_graph(tables, kinds)
            things = sorted(f"{n['type']}: {n['label']}" for n in g.nodes.values() if n["type"] != "Row")
            a, b = st.columns([3, 1])
            focus = a.selectbox("Focus on", ["(everything)"] + things, key="graph-focus")
            hops = b.slider("Links away", 1, 3, 2, key="graph-hops")
            shown = g
            if focus != "(everything)":
                kind, label = focus.split(": ", 1)
                node = next(n["id"] for n in g.nodes.values() if n["type"] == kind and n["label"] == label)
                shown = g.around(node, hops)
            if len(shown.nodes) > limit:
                # Too many to read: keep the best-connected things and the rows around them.
                degree = Counter()
                for e in shown.edges:
                    degree[e["from"]] += 1
                    degree[e["to"]] += 1
                hubs = [n for n, _ in degree.most_common() if shown.nodes[n]["type"] != "Row"][:60]
                keep = set(hubs)
                for e in shown.edges:
                    if len(keep) >= limit:
                        break
                    if e["to"] in hubs or e["from"] in hubs:
                        keep.update((e["from"], e["to"]))
                st.caption(f"{len(shown.nodes):,} things linked; showing the {len(keep):,} around the 60 best-connected. "
                           "Focus on one thing to see all of its links.")
                shown = shown.subgraph(keep)
            draw_web(shown, styles)
        if links:
            with st.expander(f"How the datasets link ({len(links)} joins found from shared values)"):
                show(pd.DataFrame(links))

# ================= Analyze =================
with tabs[3]:
    # Chart fields can't hold dots, colons or brackets (JSON columns like 'owner.name'), so swap them out.
    data = frame.rename(columns=lambda c: re.sub(r"[.:\[\]\"'\\]", "_", str(c))).head(20000)
    if data.empty:
        st.info("This dataset has no rows.")
    else:
        kinds_of = {c: column_kind(data[c]) for c in data.columns}
        numeric = [c for c, k in kinds_of.items() if k == "number"]
        dates = [c for c, k in kinds_of.items() if k == "date"]
        categories = [c for c, k in kinds_of.items() if k in ("category", "text", "true/false")]
        lat, lon = geo_columns(data)
        charts = ["Bar", "Histogram", "Over time", "Scatter", "Heatmap"] + (["Map"] if lat else [])
        a, b, c, d = st.columns(4)
        chart = a.selectbox("Chart", charts, key="an-chart")
        base = alt.Chart(data)
        if chart == "Bar":
            x = b.selectbox("Category", categories or list(data.columns), key="an-x")
            y = c.selectbox("Measure", ["count"] + numeric, key="an-y")
            agg = d.selectbox("As", ["sum", "mean", "max", "min"], key="an-agg", disabled=y == "count")
            measure = alt.X("count():Q", title="rows") if y == "count" else alt.X(f"{agg}({y}):Q")
            tip = alt.Tooltip("count():Q", title="rows") if y == "count" else alt.Tooltip(f"{agg}({y}):Q")
            top = data[x].astype(str).value_counts().head(30).index
            spec = alt.Chart(data[data[x].astype(str).isin(top)]).mark_bar(cornerRadiusEnd=3, color="#4c90f0").encode(
                y=alt.Y(f"{x}:N", sort="-x", title=None), x=measure, tooltip=[x, tip]
            ).properties(height=max(240, 22 * len(top)))
        elif chart == "Histogram":
            x = b.selectbox("Number", numeric or list(data.columns), key="an-hx")
            bins = c.slider("Bins", 5, 80, 30, key="an-bins")
            spec = base.mark_bar(color="#2ec4b6").encode(x=alt.X(f"{x}:Q", bin=alt.Bin(maxbins=bins)),
                                                          y=alt.Y("count():Q", title="rows"),
                                                          tooltip=[alt.Tooltip("count():Q", title="rows")]).properties(height=360)
        elif chart == "Over time":
            if not dates:
                st.info("No date column. Use the pipeline's **Cast** step to turn a column into dates.")
                spec = None
            else:
                x = b.selectbox("Date", dates, key="an-tx")
                unit = c.selectbox("Per", ["yearmonthdate", "yearmonth", "year", "yearweek", "hours"], key="an-unit")
                y = d.selectbox("Measure", ["count"] + numeric, key="an-ty")
                enc = alt.Y("count():Q", title="rows") if y == "count" else alt.Y(f"sum({y}):Q")
                tip = alt.Tooltip("count():Q", title="rows") if y == "count" else alt.Tooltip(f"sum({y}):Q")
                fade = alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                                    stops=[alt.GradientStop(color="#4c90f000", offset=0),
                                           alt.GradientStop(color="#4c90f088", offset=1)])
                spec = base.mark_area(line={"color": "#4c90f0"}, color=fade).encode(
                    x=alt.X(f"{unit}({x}):T", title=None), y=enc,
                    tooltip=[alt.Tooltip(f"{unit}({x}):T", title=x), tip]).properties(height=340)
        elif chart == "Scatter":
            x = b.selectbox("X", numeric or list(data.columns), key="an-sx")
            y = c.selectbox("Y", numeric or list(data.columns), index=min(1, len(numeric) - 1) if numeric else 0, key="an-sy")
            color = d.selectbox("Color", ["(none)"] + categories, key="an-sc")
            enc = {"x": alt.X(f"{x}:Q", scale=alt.Scale(zero=False)), "y": alt.Y(f"{y}:Q", scale=alt.Scale(zero=False)),
                   "tooltip": list(data.columns[:8])}
            if color != "(none)":
                enc["color"] = alt.Color(f"{color}:N", scale=alt.Scale(range=PALETTE))
            spec = base.mark_circle(size=60, opacity=.75, color="#4c90f0").encode(**enc).interactive().properties(height=420)
        elif chart == "Heatmap":
            x = b.selectbox("Across", categories or list(data.columns), key="an-mx")
            y = c.selectbox("Down", categories or list(data.columns), index=min(1, len(categories) - 1) if categories else 0, key="an-my")
            spec = base.mark_rect().encode(x=alt.X(f"{x}:N"), y=alt.Y(f"{y}:N"),
                                           color=alt.Color("count():Q", scale=alt.Scale(scheme="blues")),
                                           tooltip=[x, y, alt.Tooltip("count():Q", title="rows")]).properties(height=420)
        else:
            spec = None
            st.map(data.rename(columns={lat: "lat", lon: "lon"})[["lat", "lon"]].dropna(), color="#4c90f0", size=40)
        if chart != "Map" and spec is not None:
            st.altair_chart(spec.configure_view(strokeWidth=0).configure_axis(gridColor="#1d2633", domainColor="#263140"),
                            width="stretch")

        st.markdown("##### Quick insights")
        notes = []
        for col in numeric[:12]:
            s = data[col].dropna()
            if len(s) > 10 and s.std() > 0:
                z = (s - s.mean()).abs() / s.std()
                outliers = int((z > 3).sum())
                if outliers:
                    notes.append(f"**{col}** has {outliers} outlier(s) more than 3 standard deviations from the mean ({s.mean():,.4g}).")
        for col in categories[:12]:
            s = data[col].dropna().astype(str)
            if len(s) and s.nunique() < len(s):
                top = s.value_counts()
                if top.iloc[0] / len(s) >= 0.5 and s.nunique() > 1:
                    notes.append(f"**{col}** is dominated by `{top.index[0]}` ({top.iloc[0] / len(s):.0%} of rows).")
        for col in dates[:4]:
            s = data[col].dropna()
            if len(s):
                notes.append(f"**{col}** runs from {s.min():%Y-%m-%d} to {s.max():%Y-%m-%d} ({(s.max() - s.min()).days:,} days).")
        blanks = [c for c in data.columns if data[c].isna().mean() > 0.3]
        if blanks:
            notes.append(f"Mostly blank (>30%): {', '.join(f'**{c}**' for c in blanks[:8])}.")
        dupes = int(data.astype(str).duplicated().sum())
        if dupes:
            notes.append(f"{dupes:,} exact duplicate row(s). Add a **Dedupe** step to remove them.")
        st.markdown("\n".join(f"- {n}" for n in notes) or "Nothing unusual stood out.")

# ================= Search =================
with tabs[4]:
    query = st.text_input("Search every dataset", placeholder="a name, an email, a plate, an amount…", key="ws-search")
    if query.strip():
        hits = search(frames(), query)
        if hits.empty:
            st.info("No matches.")
        else:
            st.caption(f"{len(hits):,} matching cell(s) in {hits['dataset'].nunique()} dataset(s)"
                       + (" (first 500)" if len(hits) >= 500 else ""))
            by = hits.groupby("dataset").size().reset_index(name="hits")
            st.altair_chart(alt.Chart(by).mark_bar(color="#4c90f0", cornerRadiusEnd=3).encode(
                y=alt.Y("dataset:N", sort="-x", title=None), x="hits:Q", tooltip=["dataset", "hits"]
            ).properties(height=max(80, 26 * len(by))).configure_view(strokeWidth=0), width="stretch")
            show(hits, height=420)

# ================= Lineage =================
with tabs[5]:
    st.caption("Where every dataset came from: files on the left, datasets read from them, and pipelines that made new ones.")
    g = CaseGraph()
    styles = {"File": {"color": "#8d99ae", "shape": "box", "size": 18}}
    styles.update({k.title(): {"color": c, "shape": "hexagon" if k != "entities" else "diamond", "size": 20}
                   for k, c in KIND_COLORS.items() if k != "file"})
    for name, d in datasets.items():
        kind = "Derived" if d["parent"] else ("Table" if d["kind"] == "file" else d["kind"].title())
        node = g.add_node(f"ds:{name}", f"{name}\n{len(d['frame']):,} rows", kind,
                          f"dataset: {name}\nrows: {len(d['frame']):,}\ncolumns: {len(d['frame'].columns)}\nnote: {d['note']}")
        if d["parent"]:
            recipe = "\n".join(f"{i + 1}. {describe(s)}" for i, s in enumerate(d["steps"]))
            g.add_edge(f"ds:{d['parent']}", node, f"pipeline · {len(d['steps'])} steps", recipe)
            for s in d["steps"]:
                if s["op"] in ("join", "union") and s["dataset"] in datasets:
                    g.add_edge(f"ds:{s['dataset']}", node, s["op"], describe(s))
        else:
            src = g.add_node(f"file:{d['source']}", d["source"], "File", f"file: {d['source']}")
            g.add_edge(src, node, "read into", d["note"])
    st.iframe(graph_html(g, height=560, styles=styles), height=570)

# ================= Export =================
with tabs[6]:
    st.markdown(f"##### Export `{active}`")
    base_name = active.replace(" ", "_")
    a, b, c, d = st.columns(4)
    a.download_button("CSV", frame.to_csv(index=False).encode(), f"{base_name}.csv", "text/csv", width="stretch")
    b.download_button("JSON", frame.to_json(orient="records", date_format="iso", indent=1).encode(),
                      f"{base_name}.json", "application/json", width="stretch")
    try:
        excel = io.BytesIO()
        frame.to_excel(excel, index=False)
        c.download_button("Excel", excel.getvalue(), f"{base_name}.xlsx", width="stretch")
    except ImportError:
        c.button("Excel (needs openpyxl)", disabled=True, width="stretch")
    try:
        parquet = io.BytesIO()
        frame.to_parquet(parquet, index=False)
        d.download_button("Parquet", parquet.getvalue(), f"{base_name}.parquet", width="stretch")
    except (ImportError, ValueError, TypeError):
        d.button("Parquet (unavailable)", disabled=True, width="stretch")

    st.markdown("##### Pipeline recipes")
    st.caption("Save a pipeline as a small JSON file, then load it onto another dataset with the same columns to replay every step.")
    recipe = current["steps"] or state["ws_steps"].get(active, [])
    st.download_button("Download this dataset's recipe", json.dumps(recipe, indent=2, default=str).encode(),
                       f"{base_name}_recipe.json", "application/json", disabled=not recipe)
    loaded = st.file_uploader("Load a recipe onto the active dataset", type=["json"], key="ws-recipe")
    if loaded and st.button("Apply recipe"):
        try:
            steps = json.loads(loaded.getvalue())
            if not isinstance(steps, list) or not all(isinstance(s, dict) and s.get("op") in OPS for s in steps):
                raise ValueError("not a list of Nyame steps")
            state["ws_steps"][active] = steps
            st.success(f"Loaded {len(steps)} step(s). Open **Pipeline builder** to see the result.")
        except (ValueError, json.JSONDecodeError) as problem:
            st.error(f"That file isn't a Nyame recipe: {problem}")
