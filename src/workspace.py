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
SAMPLES = {
    "shop": (os.path.join(PROJECT_FOLDER, "data", "raw", "shop_MOCK"), "A PC shop",
             "Synthetic orders and payments with a pricing mismatch, repeats and low stock."),
    "case": (SAMPLE_FOLDER, "A case file",
             "A made-up death at a bookstore: a door log, phone records, witness statements and tips."),
    "plant": (os.path.join(PROJECT_FOLDER, "data", "raw", "maintenance_MOCK-M01"), "A water plant",
              "Made-up maintenance records: 355 work orders, alarms and inspection notes, equipment written many ways."),
}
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
    state.pop("insight_cache", None)
    return added


def load_sample(which="case"):
    datasets = _datasets()
    folder = SAMPLES[which][0]
    for file_name in sorted(os.listdir(folder)):
        path = os.path.join(folder, file_name)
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
        f"<div class='nx-intro'><div class='nx-page-title'>{html.escape(title)}</div>"
        f"<div class='nx-simple'>{html.escape(simple)}</div></div>", unsafe_allow_html=True)
    if how:
        with st.expander("How do I use this page?"):
            st.markdown("\n".join(f"{i}. {h}" for i, h in enumerate(how, start=1)))


def need_data():
    """Pages that need data say so plainly, with a way to get some."""
    datasets = _datasets()
    if datasets:
        return False
    st.info("There's no data yet. Go to **Bring in data** first, or load the practice files right here.")
    a, b, c = st.columns([1, 1, 2])
    if a.button("Practice: a case file", type="primary"):
        load_sample("case")
        st.rerun()
    if b.button("Practice: a water plant"):
        load_sample("plant")
        st.rerun()
    c.page_link("views/data_in.py", label="Bring in data", icon=":material/upload:")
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
    if state.get("index_key") != data_key():
        state.pop("word_index", None)
        state.pop("index_key", None)
    if state.get("review_key") != data_key():
        state.pop("review_report", None)
        state.pop("review_notes", None)
        state.pop("review_mode", None)
        old_job = state.pop("review_job",None)
        if old_job:
            old_job.cancel()
    if not datasets:
        st.sidebar.caption("No data yet.")
        return
    st.sidebar.markdown("<div class='nx-side-h'>Your data</div>", unsafe_allow_html=True)
    names = list(datasets)
    if len(names)>12:
        start = 12 * (st.sidebar.selectbox("File group",range(1,(len(names)+11)//12+1))-1)
        names = names[start:start+12]
    for name in names:
        d = datasets[name]
        left, right = st.sidebar.columns([6, 1])
        kind = "derived" if d["parent"] else d["kind"]
        left.markdown(f"{pill(KIND_WORDS.get(kind, kind), KIND_COLORS.get(kind, '#8d99ae'))}<span class='nx-ds'>{html.escape(name)}</span>",
                      unsafe_allow_html=True)
        if right.button("", icon=":material/close:", key=f"rm-{name}", type="tertiary", help=f"Remove {name}"):
            datasets.pop(name)
            state["ws_steps"].pop(name, None)
            state.pop("insight_cache", None)
            st.rerun()


def data_key():
    datasets = _datasets()
    return tuple(sorted((n, id(d["frame"]), len(d["frame"]), len(d["frame"].columns)) for n, d in datasets.items()))


AI_KINDS = [("homicide", ("homicide", "murder", "manslaughter", "killing", "death")),
            ("missing person", ("missing", "disappear")),
            ("bombing / attack", ("bomb", "attack", "terror", "explos")),
            ("fraud", ("fraud", "embezzl", "launder")),
            ("robbery / theft", ("robbery", "theft", "burglary", "stolen")),
            ("assault", ("assault",)),
            ("equipment failure", ("equipment", "maintenance", "failure", "asset", "breakdown"))]


def case_from_ai(reading):
    """Claude's CaseReading in the shape case.read_case returns, so the web can use either."""
    text = reading.kind.lower()
    kind = next((k for k, words in AI_KINDS if any(w in text for w in words)), None)
    if kind is None and "not a case" not in text:
        kind = reading.kind.strip().lower() or None
    return {"kind": kind, "title": reading.title, "subject": reading.subject, "confidence": reading.confidence,
            "evidence": [(e.quote[:60], e.quote, e.source) for e in reading.evidence], "by": "Claude",
            "summary": reading.summary, "open_questions": reading.open_questions, "key_people": reading.key_people}


def understanding():
    """
    What Nyame makes of the visitor's files, worked out once per set of files and shared by every page:
    the case reading (Claude's, if the visitor asked for it, else the built-in one), the maintenance
    analysis when the files are maintenance records, and the web with its main topics.
    """
    from case import read_case
    from maintenance import analyze
    from web import build_web, topic_candidates
    key = data_key()
    ai = state.get("ai_case", {}).get(key)
    cache = state.get("insight_cache")
    if cache and cache["key"] == key and cache["ai"] is ai:
        return cache
    datasets = _datasets()
    try:
        maint = analyze(datasets)
    except Exception:            # unusual columns shouldn't take the whole page down
        maint = None
    case = case_from_ai(ai) if ai is not None else read_case(datasets, maint)
    case.setdefault("by", "Nyame's built-in reading")
    web = build_web(datasets, case)
    cache = {"key": key, "ai": ai, "case": case, "maintenance": maint, "web": web, "topics": topic_candidates(web)}
    state["insight_cache"] = cache
    return cache
