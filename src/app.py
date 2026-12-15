"""
Layer 5: the Nyame dashboard.
Run from the project folder with:   python3 -m streamlit run src/app.py
"""
import os
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st

from analyze import build_case

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES_FOLDER = os.path.join(PROJECT_FOLDER, "data", "raw")
UPLOADS_FOLDER = os.path.join(PROJECT_FOLDER, "data", "uploads")

KIND_COLORS = {
    "Place conflict": "#d1495b",
    "Clothing conflict": "#edae49",
    "Time disagreement": "#00798c",
}

st.set_page_config(page_title="Nyame", layout="wide")


def record_id(r):
    """One record's address: its file and line. Used to spot which events are flagged."""
    return f"{r['source_file']}:{r['line']}"


def short_path(path):
    return os.path.relpath(path, PROJECT_FOLDER)


def list_cases(folder):
    if not os.path.isdir(folder):
        return []
    return sorted(name for name in os.listdir(folder) if os.path.isdir(os.path.join(folder, name)))


# ---------- Sidebar: upload files or pick a case ----------
st.sidebar.title("Nyame")
st.sidebar.caption("Sees the whole case.")

st.sidebar.subheader("Upload case files")
uploaded = st.sidebar.file_uploader(
    "Drop in any mix of files: spreadsheets, notes, statements, images",
    accept_multiple_files=True,
)
if uploaded and st.sidebar.button("Analyze these files", type="primary"):
    new_folder = os.path.join(UPLOADS_FOLDER, datetime.now().strftime("upload-%Y%m%d-%H%M%S"))
    os.makedirs(new_folder, exist_ok=True)
    for file in uploaded:
        safe_name = os.path.basename(file.name)
        with open(os.path.join(new_folder, safe_name), "wb") as out:
            out.write(file.getbuffer())
    st.session_state["case"] = "Uploaded: " + os.path.basename(new_folder)

st.sidebar.subheader("Or open a saved case")
choices = ["Example: " + c for c in list_cases(EXAMPLES_FOLDER)] + ["Uploaded: " + c for c in list_cases(UPLOADS_FOLDER)]
if st.session_state.get("case") not in choices:
    st.session_state["case"] = choices[0]
choice = st.sidebar.selectbox("Case", choices, key="case")
kind, name = choice.split(": ", 1)
case_folder = os.path.join(EXAMPLES_FOLDER if kind == "Example" else UPLOADS_FOLDER, name)

case_day = st.sidebar.date_input("Date the case starts", date(2026, 3, 14))
case_date = datetime(case_day.year, case_day.month, case_day.day)
st.sidebar.caption("Times written without a date are placed on this day.")

st.sidebar.divider()
st.sidebar.warning("Use synthetic practice data only. Example cases are fictional.")

case = build_case(case_folder, case_date)
timeline = case["timeline"]
flags = case["flags"]

# ---------- Header ----------
st.title(name)

flagged_ids = {record_id(r) for flag in flags for r in flag["records"]}

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Files read", sum(f["kind"] in ("sightings", "tips", "document") for f in case["files"]))
col2.metric("Events on the timeline", len(timeline))
col3.metric("Flags for human review", len(flags))
col4.metric("Connected details", len(case["connections"]))
col5.metric("Data problems", len(case["problems"]) + len(case["unreadable"]))

# ---------- Files ----------
with st.expander(f"What Nyame found in the {len(case['files'])} files", expanded=False):
    st.caption("Nyame decides what each file is by looking inside it, not by its name.")
    st.dataframe(
        pd.DataFrame([{"file": f["name"], "Nyame thinks it is": f["kind"], "notes": f["note"]} for f in case["files"]]),
        hide_index=True, width="stretch",
    )

# ---------- Visual timeline ----------
st.subheader("Timeline")
st.caption(
    "Circles are sightings from tables: red ones are part of a flag. "
    "Diamonds are times mentioned in statements and notes. Hover anything for details."
)

points = []
for r in timeline:
    points.append({
        "time": r["time"], "source": r["source"], "place": r["place"], "what": r["description"],
        "clothing": r["clothing"] or "not stated",
        "as written": r["time_as_written"] + (" (approximate)" if r["approximate"] else ""),
        "file": short_path(r["source_file"]), "line": r["line"],
        "type": "Sighting, flagged" if record_id(r) in flagged_ids else "Sighting",
    })
for m in case["mentions_with_time"]:
    note = " (approximate)" if m["approximate"] else ""
    note += " (pm assumed)" if m["assumed_pm"] else ""
    points.append({
        "time": m["time"], "source": m["source"], "place": "", "what": m["text"][:120],
        "clothing": m["clothing"] or "not stated", "as written": m["time_as_written"] + note,
        "file": short_path(m["source_file"]), "line": m["line"], "type": "Statement",
    })

if points:
    table = pd.DataFrame(points)
    chart = (
        alt.Chart(table)
        .mark_point(size=240, filled=True, opacity=0.9)
        .encode(
            x=alt.X("time:T", title="Time", axis=alt.Axis(format="%a %I:%M %p")),
            y=alt.Y("source:N", title="Source", sort=None),
            color=alt.Color(
                "type:N",
                scale=alt.Scale(domain=["Sighting, flagged", "Sighting", "Statement"],
                                range=["#d1495b", "#8d99ae", "#2a9d8f"]),
                legend=alt.Legend(title=None, orient="top"),
            ),
            shape=alt.Shape(
                "type:N",
                scale=alt.Scale(domain=["Sighting, flagged", "Sighting", "Statement"],
                                range=["circle", "circle", "diamond"]),
                legend=None,
            ),
            tooltip=["time:T", "as written", "place", "what", "clothing", "source", "file", "line"],
        )
        .properties(height=max(260, 34 * table["source"].nunique()))
    )
    st.altair_chart(chart, width="stretch")
else:
    st.info("No times found in these files yet.")

# ---------- Flags ----------
st.subheader(f"Flags for human review ({len(flags)})")
st.caption("A flag means sources disagree. It is not a conclusion: a person decides what it means.")

for number, flag in enumerate(flags, start=1):
    color = KIND_COLORS.get(flag["kind"], "#555555")
    with st.expander(f"{number}. {flag['kind']}: {flag['message']}", expanded=(number == 1)):
        st.markdown(f"<span style='color:{color}; font-weight:600'>{flag['kind']}</span>", unsafe_allow_html=True)
        st.dataframe(
            pd.DataFrame([
                {"time": f"{r['time']:%a %I:%M %p}", "source": r["source"], "place": r["place"],
                 "what": r["description"], "clothing": r["clothing"],
                 "file": short_path(r["source_file"]), "line": r["line"]}
                for r in flag["records"]
            ]),
            hide_index=True, width="stretch",
        )

# ---------- Connections ----------
st.subheader(f"Connected details ({len(case['connections'])})")
st.caption("The same clothing or vehicle described by different sources: sightings, tips and statements. "
           "A connection is a lead to check, not proof.")

for c in case["connections"]:
    with st.expander(f"{c['detail']}: {len(c['entries'])} mentions from {c['sources']} sources"):
        st.dataframe(
            pd.DataFrame([
                {"type": e["kind"], "when": e["when"], "source": e["source"], "what it says": e["text"],
                 "file": short_path(e["source_file"]), "line": e["line"]}
                for e in c["entries"]
            ]),
            hide_index=True, width="stretch",
        )

# ---------- Tips ----------
st.subheader(f"Tips from the public ({len(case['tips'])})")
if case["tips"]:
    st.dataframe(
        pd.DataFrame([
            {"tip": t["tip_id"], "received": f"{t['date']:%b %d}" if t["date"] else "unknown",
             "from": t["caller"], "what they said": t["tip"], "rating": t["rating"],
             "file": short_path(t["source_file"]), "line": t["line"]}
            for t in case["tips"]
        ]),
        hide_index=True, width="stretch",
    )
else:
    st.info("No tips table found in these files.")

# ---------- Statements ----------
with st.expander(f"From statements and notes ({len(case['mentions'])} lines with a time, clothing or vehicle)"):
    st.dataframe(
        pd.DataFrame([
            {"source": m["source"], "time": f"{m['time']:%a %I:%M %p}" if m["time"] else "",
             "clothing": m["clothing"], "vehicle": m["vehicle"], "line text": m["text"],
             "file": short_path(m["source_file"]), "line": m["line"]}
            for m in case["mentions"]
        ]),
        hide_index=True, width="stretch",
    )

# ---------- Problems ----------
problems = case["problems"] + [f"{name}, line {line}: couldn't read the time '{value}'" for name, line, value in case["unreadable"]]
if problems:
    st.subheader(f"Data problems ({len(problems)})")
    st.caption("Nyame never drops data silently. Everything it skipped or doubted is listed here.")
    for p in problems:
        st.warning(p)
