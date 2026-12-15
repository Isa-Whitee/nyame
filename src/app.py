"""
Layer 5: the Nyame dashboard.
Run from the project folder with:   streamlit run src/app.py
"""
import os
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st

from analyze import build_case

PROJECT_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FOLDER = os.path.join(PROJECT_FOLDER, "data", "raw")

KIND_COLORS = {
    "Place conflict": "#d1495b",
    "Clothing conflict": "#edae49",
    "Time disagreement": "#00798c",
}

st.set_page_config(page_title="Nyame", layout="wide")


def record_id(r):
    """One record's address: its file and line. Used to spot which events are flagged."""
    return f"{r['source_file']}:{r['line']}"


# ---------- Sidebar: pick a case ----------
st.sidebar.title("Nyame")
st.sidebar.caption("Sees the whole case.")

case_names = sorted(
    name for name in os.listdir(DATA_FOLDER)
    if os.path.isdir(os.path.join(DATA_FOLDER, name))
)
case_name = st.sidebar.selectbox("Case folder", case_names)
case_day = st.sidebar.date_input("Date the case starts", date(2026, 3, 14))
case_date = datetime(case_day.year, case_day.month, case_day.day)

st.sidebar.divider()
st.sidebar.warning("Synthetic practice data. Every person, place and event is fictional.")

case = build_case(os.path.join(DATA_FOLDER, case_name), case_date)

# ---------- Header ----------
st.title(f"Case {case_name}")
if case is None:
    st.error("No sightings file found in this case folder.")
    st.stop()

timeline = case["timeline"]
flags = case["flags"]

flagged_ids = set()
for flag in flags:
    for r in flag["records"]:
        flagged_ids.add(record_id(r))

col1, col2, col3, col4 = st.columns(4)
col1.metric("Events on the timeline", len(timeline))
col2.metric("Flags for human review", len(flags))
col3.metric("Tips from the public", len(case["tips"]))
col4.metric("Data problems found", len(case["unreadable"]) + len(case["tip_problems"]))

# ---------- Visual timeline ----------
st.subheader("Timeline")
st.caption("Each dot is one event. Red dots are part of at least one flag. Hover a dot for details.")

rows = []
for r in timeline:
    rows.append({
        "time": r["time"],
        "source": r["source"],
        "place": r["place"],
        "what": r["description"],
        "clothing": r["clothing"] or "not stated",
        "as written": r["time_as_written"] + (" (approximate)" if r["approximate"] else ""),
        "line": r["line"],
        "status": "Flagged" if record_id(r) in flagged_ids else "No conflict",
    })
table = pd.DataFrame(rows)

chart = (
    alt.Chart(table)
    .mark_circle(size=260, opacity=0.9)
    .encode(
        x=alt.X("time:T", title="Time", axis=alt.Axis(format="%a %I:%M %p")),
        y=alt.Y("source:N", title="Source", sort=None),
        color=alt.Color(
            "status:N",
            scale=alt.Scale(domain=["Flagged", "No conflict"], range=["#d1495b", "#8d99ae"]),
            legend=alt.Legend(title=None, orient="top"),
        ),
        tooltip=["time:T", "as written", "place", "what", "clothing", "source", "line"],
    )
    .properties(height=320)
)
st.altair_chart(chart, width="stretch")

# ---------- Flags ----------
st.subheader(f"Flags for human review ({len(flags)})")
st.caption("A flag means sources disagree. It is not a conclusion: a person decides what it means.")

for number, flag in enumerate(flags, start=1):
    color = KIND_COLORS.get(flag["kind"], "#555555")
    with st.expander(f"{number}. {flag['kind']}: {flag['message']}", expanded=(number == 1)):
        st.markdown(f"<span style='color:{color}; font-weight:600'>{flag['kind']}</span>", unsafe_allow_html=True)
        evidence = pd.DataFrame([
            {
                "time": f"{r['time']:%a %I:%M %p}",
                "source": r["source"],
                "place": r["place"],
                "what": r["description"],
                "clothing": r["clothing"],
                "file": os.path.relpath(r["source_file"], PROJECT_FOLDER),
                "line": r["line"],
            }
            for r in flag["records"]
        ])
        st.dataframe(evidence, hide_index=True, width="stretch")

for row_number, value in case["unreadable"]:
    st.warning(f"Couldn't read the time on line {row_number}: '{value}'")

# ---------- Tips ----------
st.subheader(f"Tips from the public ({len(case['tips'])})")
st.caption("Tips are unverified. Nyame keeps every tip, even from messy rows, and lists what was wrong with the data.")

if case["tips"]:
    tips_table = pd.DataFrame([
        {
            "tip": t["tip_id"],
            "received": f"{t['date']:%b %d}" if t["date"] else "unknown",
            "from": t["caller"],
            "what they said": t["tip"],
            "rating": t["rating"],
            "line": t["line"],
        }
        for t in case["tips"]
    ])
    st.dataframe(tips_table, hide_index=True, width="stretch")
else:
    st.info("No tips file in this case folder.")

for problem in case["tip_problems"]:
    st.warning(f"Tips file, {problem}")

# ---------- Full table ----------
with st.expander("All events as a table"):
    st.dataframe(table.drop(columns=["status"]), hide_index=True, width="stretch")
