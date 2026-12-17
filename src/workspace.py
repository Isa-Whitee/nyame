"""
What every page shares: the visitor's datasets (kept in their session only), how files are added,
and the small building blocks each page uses (the "what is this page?" box, the dataset picker).
"""
import html
import os

import streamlit as st

from intake import read_any, unique_name
from ui import pill

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_FOLDER = os.path.join(PROJECT_FOLDER, "data", "raw", "case_MOCK-031_homicide")
KIND_COLORS = {"table": "#4c90f0", "document": "#b48ead", "entities": "#f4b942", "file": "#8d99ae", "derived": "#3ddc97"}
KIND_WORDS = {"table": "table", "document": "text", "entities": "found in text", "file": "file", "derived": "made here"}

state = st.session_state   # a proxy: always the current visitor's own session


def _datasets():
    """
    This visitor's datasets. Looked up on every use, never kept in a module variable: this module is loaded
    once per server, so a module-level copy would belong to whichever visitor came first.
    """
    state.setdefault("ws", {})          # name -> {"frame", "kind", "source", "note", "parent", "steps"}
    state.setdefault("ws_steps", {})    # name -> draft pipeline steps for that dataset
    state.setdefault("ws_log", [])      # what happened on intake
    return state["ws"]


def __getattr__(name):
    # `from workspace import datasets` runs on every page run, so each run gets the current visitor's datasets.
    if name == "datasets":
        return _datasets()
    raise AttributeError(name)


def frames():
    datasets = _datasets()
    return {name: d["frame"] for name, d in datasets.items()}


def add_results(results):
    datasets = _datasets()
    added = []
    for r in results:
        name = unique_name(r["name"], datasets)
        datasets[name] = {"frame": r["frame"], "kind": r["kind"], "source": r["source"], "note": r["note"],
                          "parent": None, "steps": []}
        state["ws_log"].append({"dataset": name, "kind": r["kind"], "from": r["source"], "result": r["note"]})
        added.append(name)
    if added:
        state["ws_active"] = next((n for n in added if datasets[n]["kind"] == "table"), added[0])
    state.pop("web_cache", None)
    return added


def load_sample():
    datasets = _datasets()
    for file_name in sorted(os.listdir(SAMPLE_FOLDER)):
        path = os.path.join(SAMPLE_FOLDER, file_name)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                add_results(read_any(file_name, f.read()))
    state["ws_active"] = next((n for n, d in datasets.items() if d["kind"] == "table"), state.get("ws_active"))


def show(frame, height=None):
    st.dataframe(frame, hide_index=True, width="stretch", height=height or "auto")


def explain(step, title, simple, how=None):
    """
    The top of every page: what it is, said simply enough for a five-year-old, and (folded away) how to use it.
    """
    st.markdown(
        f"<div class='nx-explain'><div class='nx-step-no'>{html.escape(step)}</div>"
        f"<div><div class='nx-page-title'>{html.escape(title)}</div>"
        f"<div class='nx-simple'>{html.escape(simple)}</div></div></div>", unsafe_allow_html=True)
    if how:
        with st.expander("How do I use this page?"):
            st.markdown("\n".join(f"{i}. {h}" for i, h in enumerate(how, start=1)))


def need_data():
    """Pages that need data say so plainly, with a way to get some."""
    datasets = _datasets()
    if datasets:
        return False
    st.info("There's no data yet. Go to **Bring in data** first, or load the practice files right here.")
    a, b = st.columns([1, 3])
    if a.button("Load practice files", type="primary"):
        load_sample()
        st.rerun()
    b.page_link("views/data_in.py", label="Bring in data →", icon=":material/upload:")
    return True


def pick_dataset(label="Which table?"):
    datasets = _datasets()
    # The choice is kept in "ws_active" (plain state, which survives page changes); the widget has its own key.
    names = list(datasets)
    if state.get("ws_active") not in names:
        state["ws_active"] = next((n for n in names if len(datasets[n]["frame"])), names[-1])
    state["ws_pick"] = state["ws_active"]

    def keep():
        state["ws_active"] = state["ws_pick"]
    st.selectbox(label, names, key="ws_pick", on_change=keep,
                 format_func=lambda n: f"{n}   ·   {len(datasets[n]['frame']):,} rows × {len(datasets[n]['frame'].columns)} columns")
    return state["ws_active"]


def sidebar_datasets():
    """The visitor's datasets, always visible in the sidebar."""
    datasets = _datasets()
    if not datasets:
        st.sidebar.caption("No data yet.")
        return
    st.sidebar.markdown("<div class='nx-side-h'>YOUR DATA</div>", unsafe_allow_html=True)
    for name, d in list(datasets.items()):
        left, right = st.sidebar.columns([6, 1])
        kind = "derived" if d["parent"] else d["kind"]
        left.markdown(f"{pill(KIND_WORDS.get(kind, kind), KIND_COLORS.get(kind, '#8d99ae'))}<span class='nx-ds'>{html.escape(name)}</span>",
                      unsafe_allow_html=True)
        if right.button("", icon=":material/close:", key=f"rm-{name}", type="tertiary", help=f"Remove {name}"):
            datasets.pop(name)
            state["ws_steps"].pop(name, None)
            state.pop("web_cache", None)
            st.rerun()
