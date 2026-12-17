"""Page: take your data home, and see where every table came from."""
import io
import json

import streamlit as st

from graph import CaseGraph
from graph_view import graph_html
from pipeline import OPS, describe
import storage
from workspace import KIND_COLORS, datasets, explain, need_data, pick_dataset, state

explain("5", "Save & history",
        "Download your tables to use anywhere, keep a whole workspace in the database so it's there next time, "
        "and see a family tree of your data: which file each table came from, and which tables you made from others.",
        ["Pick a table and press a download button (CSV opens in Excel and Google Sheets).",
         "**Database** saves everything you've loaded under a name, and loads it back later (when a database is connected).",
         "A **recipe** saves your clean-up steps so you can replay them on new data.",
         "**Where it came from** draws the family tree. Click a box to see its details."])

def database_tab():
    if not storage.available():
        st.info("No database is connected here, so your data lives only in this browser tab. "
                "Run Nyame with Docker (`docker compose up`) to get a PostgreSQL database, or set DATABASE_URL.")
        return
    left, right = st.columns(2)
    with left:
        st.markdown("**Save this workspace**")
        name = st.text_input("Name", value="my workspace", key="db-name")
        if st.button("Save to database", type="primary", disabled=not datasets):
            with st.spinner("Saving…"):
                wid = storage.save_workspace(name, datasets)
            st.success(f"Saved {len(datasets)} tables as workspace #{wid}.")
    with right:
        st.markdown("**Saved workspaces**")
        saved = storage.list_workspaces()
        if not saved:
            st.caption("Nothing saved yet.")
        for w in saved[:20]:
            a, b, c = st.columns([4, 1, 1])
            a.markdown(f"**{w['name']}** · {w['tables']} tables · {w['rows']:,} rows  \n"
                       f"<span style='color:#7d8796'>{w['saved_at']:%d %b %Y %H:%M}</span>", unsafe_allow_html=True)
            if b.button("Load", key=f"db-load-{w['id']}"):
                loaded = storage.load_workspace(w["id"])
                datasets.clear()
                datasets.update(loaded)
                state.pop("insight_cache", None)
                st.rerun()
            if c.button("Delete", key=f"db-del-{w['id']}"):
                storage.delete_workspace(w["id"])
                st.rerun()


if not datasets and storage.available():
    database_tab()
    st.stop()
if need_data():
    st.stop()
tab_dl, tab_db, tab_tree = st.tabs(["Download", "Database", "Where it came from"])
with tab_db:
    database_tab()
with tab_dl:
    active = pick_dataset()
    current = datasets[active]
    frame = current["frame"]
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

with tab_tree:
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

