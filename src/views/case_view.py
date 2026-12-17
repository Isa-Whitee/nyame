"""Nyame dashboard page: analyze one case (sightings, tips, statements)."""
import os
import uuid
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st

from analyze import build_case
from graph import STYLES, build_graph
from graph_view import graph_html
from ui import header

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXAMPLES_FOLDER = os.path.join(PROJECT_FOLDER, "data", "raw")
UPLOADS_ROOT = os.path.join(PROJECT_FOLDER, "data", "uploads")
# Each visitor gets their own private uploads folder, so nobody can see anyone else's files.
if "session_folder" not in st.session_state:
    st.session_state["session_folder"] = os.path.join(UPLOADS_ROOT, uuid.uuid4().hex)
UPLOADS_FOLDER = st.session_state["session_folder"]

def record_id(r):
    return f"{r['source_file']}:{r.get('page') or ''}:{r['line']}"


def file_label(r):
    """File name, plus the page for lines that came from a PDF."""
    page = r.get("page")
    return short_path(r["source_file"]) + (f", page {page}" if page else "")


def short_path(path):
    """The file's name inside the case, without the private upload folder in front."""
    return os.path.relpath(path, case_folder)


def list_cases(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(n for n in os.listdir(folder) if os.path.isdir(os.path.join(folder, n)))


def table(rows):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


# ================= Sidebar =================
st.sidebar.markdown("#### Upload case files")
uploaded = st.sidebar.file_uploader("Any mix: spreadsheets, notes, statements, images", accept_multiple_files=True)
if uploaded and st.sidebar.button("Analyze these files", type="primary"):
    new_folder = os.path.join(UPLOADS_FOLDER, datetime.now().strftime("case-%Y%m%d-%H%M%S"))
    os.makedirs(new_folder, exist_ok=True)
    for file in uploaded:
        with open(os.path.join(new_folder, os.path.basename(file.name)), "wb") as out:
            out.write(file.getbuffer())
    st.session_state["case"] = "Uploaded: " + os.path.basename(new_folder)

# Only show what this visitor uploaded. The app starts empty.
choices = ["Uploaded: " + c for c in list_cases(UPLOADS_FOLDER)]
if not choices:
    header("Investigate", "Case analysis", "Sightings, tips and statements in any format, turned into one timeline with contradictions flagged.")
    st.info("No data yet. Upload case files in the sidebar, then click **Analyze these files**.")
    st.stop()
if st.session_state.get("case") not in choices:
    st.session_state["case"] = choices[-1]
st.sidebar.markdown("#### Your uploads")
choice = st.sidebar.selectbox("Case", choices, key="case")
kind, name = choice.split(": ", 1)
case_folder = os.path.join(UPLOADS_FOLDER, name)

default_day = date.today()
case_day = st.sidebar.date_input("Date the case starts", default_day, key=f"day-{name}")
case_date = datetime(case_day.year, case_day.month, case_day.day)
st.sidebar.caption("Times written without a date are placed on this day.")
st.sidebar.divider()
st.sidebar.warning("Synthetic practice data only. Do not upload real people's information.")

case = build_case(case_folder, case_date)
timeline, flags = case["timeline"], case["flags"]
flagged_ids = {record_id(r) for f in flags for r in f["records"]}
graph = build_graph(case)

# ================= Header =================
header("Case analysis", "Your uploaded case" if kind == "Uploaded" else name)
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Files read", sum(f["kind"] in ("sightings", "tips", "document") for f in case["files"]))
c2.metric("Events", len(timeline))
c3.metric("Flags", len(flags))
c4.metric("Connections", len(case["connections"]))
c5.metric("Things in the graph", len(graph.nodes))
c6.metric("Data problems", len(case["problems"]) + len(case["unreadable"]))

tabs = st.tabs(["Overview", "Link graph", "Timeline", "Flags", "Connections", "Tips & statements", "Files & problems"])

# ================= Overview =================
with tabs[0]:
    left, right = st.columns([3, 2])
    with left:
        st.markdown("#### Top flags")
        for number, f in enumerate(flags[:4], start=1):
            st.error(f"**{f['kind']}.** {f['message']}")
        if len(flags) > 4:
            st.caption(f"{len(flags) - 4} more in the Flags tab.")
        if not flags:
            st.success("No conflicts found by the current rules.")
    with right:
        st.markdown("#### Strongest connections")
        for c in case["connections"][:5]:
            st.info(f"**{c['detail']}**: {len(c['entries'])} mentions from {c['sources']} sources")
        st.markdown("#### Last known events")
        for r in timeline[-3:]:
            st.write(f"`{r['time']:%a %I:%M %p}`  {r['description']} at **{r['place']}** ({r['source']})")
    st.caption("Every flag and connection is a lead for a person to review, not a conclusion.")

# ================= Link graph =================
with tabs[1]:
    controls, view = st.columns([1, 4])
    with controls:
        st.markdown("#### Show")
        all_types = list(STYLES.keys())
        default_types = [t for t in all_types if t != "Source"]
        shown = [t for t in all_types if st.checkbox(t, value=t in default_types, key=f"type-{t}")]
        st.markdown("#### Focus on one thing")
        options = ["(whole case)"] + sorted(
            f"{n['type']}: {n['label'].splitlines()[0]}" for n in graph.nodes.values()
            if n["type"] in ("Place", "Source", "Clothing", "Vehicle", "Tip", "Statement", "Flag")
        )
        focus = st.selectbox("Show what connects to", options)
        steps = st.slider("How many links away", 1, 3, 2)

    shown_graph = graph.only_types(set(shown))
    focus_node = None
    if focus != "(whole case)":
        focus_type, focus_label = focus.split(": ", 1)
        focus_node = next(n["id"] for n in graph.nodes.values()
                          if n["type"] == focus_type and n["label"].splitlines()[0] == focus_label)
        shown_graph = graph.around(focus_node, steps).only_types(set(shown) | {focus_type})

    with view:
        st.iframe(graph_html(shown_graph), height=760)

    if focus_node:
        st.markdown(f"#### Everything directly linked to: {focus}")
        table([
            {"linked thing": graph.nodes[other]["label"].replace("\n", " "), "type": graph.nodes[other]["type"],
             "how": edge["label"], "evidence": edge["evidence"]}
            for other, edge in graph.neighbors(focus_node)
        ])

# ================= Timeline =================
with tabs[2]:
    st.caption("Circles are sightings from tables (red = part of a flag). Diamonds are times mentioned in statements. Hover for details.")
    points = [{
        "time": r["time"], "source": r["source"], "place": r["place"], "what": r["description"],
        "clothing": r["clothing"] or "not stated",
        "as written": r["time_as_written"] + (" (approximate)" if r["approximate"] else ""),
        "file": file_label(r), "line": r["line"],
        "type": "Sighting, flagged" if record_id(r) in flagged_ids else "Sighting",
    } for r in timeline] + [{
        "time": m["time"], "source": m["source"], "place": "", "what": m["text"][:120],
        "clothing": m["clothing"] or "not stated",
        "as written": m["time_as_written"] + (" (approximate)" if m["approximate"] else "")
                      + (" (pm assumed)" if m["assumed_pm"] else ""),
        "file": file_label(m), "line": m["line"], "type": "Statement",
    } for m in case["mentions_with_time"]]
    if points:
        df = pd.DataFrame(points)
        types = ["Sighting, flagged", "Sighting", "Statement"]
        chart = (
            alt.Chart(df).mark_point(size=240, filled=True, opacity=0.95)
            .encode(
                x=alt.X("time:T", title=None, axis=alt.Axis(format="%a %I:%M %p")),
                y=alt.Y("source:N", title=None, sort=None),
                color=alt.Color("type:N", scale=alt.Scale(domain=types, range=["#ff5a5f", "#8d99ae", "#2ec4b6"]),
                                legend=alt.Legend(title=None, orient="top")),
                shape=alt.Shape("type:N", scale=alt.Scale(domain=types, range=["circle", "circle", "diamond"]), legend=None),
                tooltip=["time:T", "as written", "place", "what", "clothing", "source", "file", "line"],
            )
            .properties(height=max(300, 30 * df["source"].nunique()))
        )
        st.altair_chart(chart, width="stretch")
    with st.expander("All events as a table"):
        table([{"time": f"{r['time']:%a %I:%M %p}", "place": r["place"], "what": r["description"],
                "source": r["source"], "clothing": r["clothing"], "file": file_label(r),
                "line": r["line"]} for r in timeline])

# ================= Flags =================
with tabs[3]:
    st.caption("A flag means sources disagree. It is not a conclusion: a person decides what it means.")
    for number, f in enumerate(flags, start=1):
        with st.expander(f"{number}. {f['kind']}: {f['message']}", expanded=(number == 1)):
            table([{"time": f"{r['time']:%a %I:%M %p}", "source": r["source"], "place": r["place"],
                    "what": r["description"], "clothing": r["clothing"],
                    "file": file_label(r), "line": r["line"]} for r in f["records"]])

# ================= Connections =================
with tabs[4]:
    st.caption("The same clothing or vehicle described by different sources. A connection is a lead to check, not proof.")
    for c in case["connections"]:
        with st.expander(f"{c['detail']}: {len(c['entries'])} mentions from {c['sources']} sources", expanded=True):
            table([{"type": e["kind"], "when": e["when"], "source": e["source"], "what it says": e["text"],
                    "file": file_label(e), "line": e["line"]} for e in c["entries"]])

# ================= Tips & statements =================
with tabs[5]:
    st.markdown(f"#### Tips ({len(case['tips'])})")
    if case["tips"]:
        table([{"tip": t["tip_id"], "received": f"{t['date']:%b %d}" if t["date"] else "unknown",
                "from": t["caller"], "what they said": t["tip"], "rating": t["rating"],
                "file": file_label(t), "line": t["line"]} for t in case["tips"]])
    st.markdown(f"#### Lines from statements and notes ({len(case['mentions'])})")
    table([{"source": m["source"], "time": f"{m['time']:%a %I:%M %p}" if m["time"] else "",
            "clothing": m["clothing"], "vehicle": m["vehicle"], "line text": m["text"],
            "file": file_label(m), "line": m["line"]} for m in case["mentions"]])

# ================= Files & problems =================
with tabs[6]:
    st.markdown("#### What Nyame found in each file")
    st.caption("Decided by looking inside each file, not by its name.")
    table([{"file": f["name"], "Nyame thinks it is": f["kind"], "notes": f["note"]} for f in case["files"]])
    problems = case["problems"] + [f"{n}, line {l}: couldn't read the time '{v}'" for n, l, v in case["unreadable"]]
    st.markdown(f"#### Data problems ({len(problems)})")
    for p in problems:
        st.warning(p)
