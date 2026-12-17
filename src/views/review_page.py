"""Readable files and evidence-first review."""

import html
import json
import math
import os

import pandas as pd
import streamlit as st

from nyame_metrics import measure
from review import MODES, evidence, page_rows, run_review, suggest, summary
from review_jobs import submit
from workspace import data_key, datasets, explain, need_data, state

explain("", "File review", "Read the records, check what stands out and trace each flag back to its source.")
if need_data():
    st.stop()
source = {k: v for k, v in datasets.items() if v["kind"] != "entities"}
if not source:
    st.info("Load the original files to review the underlying records.")
    st.stop()
key = data_key()
if state.get("review_key") != key:
    state.review_key = key
    state.review_mode = suggest(source)
    state.pop("review_choice", None)
    state.pop("saved_scope", None)
    state.pop("review_scope", None)
    state.pop("review_notes", None)
state.setdefault("review_choice", state.review_mode)
mode = st.radio("Review type", MODES, key="review_choice", horizontal=True)
state.review_mode = mode
case = mode == "Case review"
st.caption(
    {
        "Commercial": "Checks line amounts, payment exceptions, stock and order IDs when those fields exist.",
        "Case review": "Source gaps, ambiguous times and questions for review. A shared value does not establish identity or responsibility.",
        "Maintenance": "Checks recurring faults and data quality. Open Maintenance for equipment-specific history.",
        "Research": "Checks sample IDs, missing observations and unusual measurements. Retain the original observations.",
        "General": "Checks missing fields, repeated records and unusual numeric values. Choose a specialized review for additional rules.",
    }[mode]
)
with st.expander("Choose files for this review"):
    names = st.multiselect(
        "Included datasets", list(source), default=state.get("saved_scope", list(source)), key="review_scope"
    )
    st.caption(
        "Extracted entity lists are excluded to avoid double counting. The web uses the full workspace."
    )
state.saved_scope = names
if not names:
    st.info("Select at least one dataset above.")
    st.stop()
data = {k: source[k] for k in names}
remote = False
if os.getenv("NYAME_REDIS") and not case:
    remote = st.toggle(
        "Use private worker",
        help="Sends these tables through the configured Redis queue. For trusted infrastructure only. Maximum 32 MiB before encoding.",
    )
signature = (key, mode, tuple(names), remote)
total = sum(len(d["frame"]) for d in data.values())
if state.get("report_id") != signature:
    previous = state.pop("review_job", None)
    if previous:
        previous.cancel()
    state.pop("review_report", None)
    state.review_notes = {}
    state.review_number = state.get("review_number", 0) + 1
    state.report_id = signature
if "review_report" not in state:
    if total < 25000 and not remote:
        state.review_report = measure(run_review, data, mode)
    else:
        if "review_job" not in state:
            job = submit(data, mode, remote)
            if job is None:
                st.warning("Review workers are busy. Retry in a moment.")
                st.button("Retry")
                st.stop()
            state.review_job = job

        @st.fragment(run_every=1)
        def poll():
            task = state.get("review_job")
            if task is None:
                return
            if task.done():
                state.pop("review_job")
                if task.exception():
                    st.error("Review stopped. Try a smaller selection or turn off the private worker.")
                    return
                state.review_report = task.result()
                st.rerun()
            st.info(f"Reviewing {total:,} rows in the background. You can use the other pages.")

        poll()
        st.stop()

report = state.review_report
flags, items = report["flags"], report["inventory"]
metrics = st.columns(4)
for cell, label, value in zip(
    metrics,
    ["Source files", "Imported rows", "Flag groups", "Need review"],
    [len({d["source"] for d in items}), total, len(flags), sum(x["priority"] == "Review" for x in flags)],
):
    cell.metric(label, f"{value:,}")
st.caption(
    "These checks do not send files to an AI provider. Row numbers refer to the imported table. Groups can overlap."
)
if flags:
    top = next((x for x in flags if x["title"].startswith("Line amount")), flags[0])
    st.markdown(
        f"""<div style="border-left:3px solid #ff646d;background:#221a21;padding:14px 18px;margin:6px 0 16px">
    <small style="color:#ff939b;letter-spacing:1.6px">FIRST CHECK</small>
    <div style="font-size:19px;font-weight:600">{html.escape(top["title"])} · {html.escape(top["dataset"])}</div>
    <div style="margin:4px 0;color:#efced0">{html.escape(top["why"][:240])}</div>
    {html.escape(top["follow"])}</div>""",
        unsafe_allow_html=True,
    )
else:
    st.info("No flags from the available checks. This does not verify accuracy or completeness.")
files, issues, log = st.tabs(["Files", "Red flags" if not case else "Evidence gaps", "Review log"])
with files:
    st.caption("Select a row to read the file. Use the arrows below to page through all records.")
    table = pd.DataFrame(
        [
            {
                "File": x["source"],
                "Dataset": x["dataset"],
                "Records": x["records"],
                "Flags": x["flags"],
                "Contents": ", ".join(x["fields"][:6]),
            }
            for x in items
        ]
    )
    choice = st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        height=min(277, 38 + 35 * len(table)),
        key="file_list_" + str(hash(signature)),
    )
    n = choice.selection.rows[0] if choice.selection.rows else 0
    active = items[n]["dataset"]
    d = data[active]
    f = d["frame"]
    st.subheader(active)
    st.text(d.get("note") or d["source"])
    if len(f):
        size = 50
        page = st.number_input(
            "Page", 1, max(1, math.ceil(len(f) / size)), key="read_" + str(hash((key, active)))
        )
        start = (page - 1) * size
        view = f.iloc[start : start + size].copy()
        view.index = pd.RangeIndex(start + 1, start + 1 + len(view), name="Imported row")
        if d["kind"] == "document" and "text" in view:
            with st.container(height=390):
                for _, row in view.iterrows():
                    st.text(
                        ("p. " + str(row["page"]) + " · " if "page" in row else "")
                        + str(row["line"])
                        + "   "
                        + str(row["text"])
                    )
        else:
            st.dataframe(view, width="stretch")
            record = st.number_input(
                "Read one record in full",
                start + 1,
                start + len(view),
                key="full_" + str(hash((key, active, start))),
            )
            st.text("\n".join(f"{c}   {v}" for c, v in f.iloc[record - 1].items()))
with issues:
    visible = st.selectbox("Filter by file", ["All datasets"] + names)
    st.caption("Review marks the higher-priority checks. The count includes all matching rows.")
    visible_flags = [
        (i, x) for i, x in enumerate(flags) if visible == "All datasets" or x["dataset"] == visible
    ]
    if visible_flags:
        options = [i for i, _ in visible_flags]
        options.sort(key=lambda i: flags[i] is not top)
        choose = st.radio if len(options) <= 8 else st.selectbox
        selection = choose(
            "Select a flag",
            options,
            format_func=lambda i: (
                f"{flags[i]['priority']}  ·  {flags[i]['title']}  /  {flags[i]['dataset']}  ({flags[i]['count']:,})"
            ),
            key="flag_" + str(hash(signature)),
        )
        x = flags[selection]
        with st.container(border=True):
            st.subheader(x["title"])
            st.text(x["why"])
            st.markdown("**Question to verify**" if case else "**Suggested next step**")
            st.text(x["follow"])
            st.text(
                f"Source   {data[x['dataset']]['source']}  /  {x['dataset']}   ·   {x['count']:,} affected rows"
            )
            if x["rows"]:
                page_no = (
                    st.number_input(
                        "Flag page",
                        1,
                        math.ceil(x["count"] / 12),
                        key=f"flagpage_{selection}_{hash(signature)}",
                    )
                    if x["count"] > 12
                    else 1
                )
                rows = page_rows(x, page_no)
                sample = evidence(data, dict(x, rows=rows))
                st.dataframe(sample, width="stretch")
                st.caption("Up to 12 matching records per page. Relevant fields appear first.")
                row = st.selectbox(
                    "Inspect imported row", rows, key=f"row_{page_no}_{selection}_{hash(signature)}"
                )
                st.text("\n".join(f"{k}   {v}" for k, v in sample.loc[row].items()))
            k = str(hash((state.review_number, selection)))
            old = state.review_notes.get(selection, {})
            status = st.selectbox(
                "Review status",
                ["Open", "Needs context", "Checked"],
                index=["Open", "Needs context", "Checked"].index(old.get("status", "Open")),
                key="status" + k,
            )
            note = st.text_area("Reviewer note", value=old.get("note", ""), key="note" + k)
            state.review_notes[selection] = dict(status=status, note=note)
            st.caption(
                "Notes stay in this review until the scope, mode or data changes. Download the log before switching."
            )
    else:
        st.info("No flag groups for this selection.")
with log:
    seconds = report["seconds"]
    st.caption(
        f"{seconds:.3f} seconds · {total / max(0.000001, seconds):,.0f} imported rows/s · excludes file parsing"
    )
    st.dataframe(
        pd.DataFrame(
            [
                {"Dataset": x["dataset"], "Checks run": ", ".join(x["checks"]) or "No applicable checks"}
                for x in items
            ]
        ),
        width="stretch",
        hide_index=True,
    )
    st.caption(
        "Matching ID fields in exactly two original tables also receive a coverage comparison. Time checks recognize common formats only."
    )
    export = dict(
        report,
        reviewer=state.review_notes,
        flags=[{k: v for k, v in x.items() if k != "_bitmap"} for x in flags],
    )
    st.download_button(
        "Download readable brief", summary(report, state.review_notes), "nyame-brief.txt", "text/plain"
    )
    st.download_button(
        "Download review log",
        json.dumps(export, ensure_ascii=False, indent=2, default=str),
        "nyame-review.json",
        "application/json",
    )
    st.caption(
        "Includes source names, field names, notes and up to 12 row references per flag. Original files are separate."
    )
st.page_link("views/web_page.py", label="Explore connections in The web", icon=":material/hub:")
if mode == "Maintenance":
    st.page_link("views/maintenance_page.py", label="Open equipment history", icon=":material/build:")
st.page_link("views/compare.py", label="Compare records and timelines", icon=":material/compare_arrows:")

with st.expander("Measure a pilot"):
    st.caption(
        "Compare the same task on the same files. Time it manually and with Nyame, including verification. No usage data is sent."
    )
    a, b = st.columns(2)
    before = a.number_input("Manual minutes", min_value=0.0, value=None)
    after = b.number_input("Nyame minutes", min_value=0.0, value=None)
    feedback = st.text_area("What was confusing or missing? Avoid personal details.")
    if before and after is not None:
        st.metric("Minutes saved", f"{before - after:,.1f}", f"{100 * (before - after) / before:.1f}%")
        pilot = dict(mode=mode, rows=total, manual_minutes=before, nyame_minutes=after, feedback=feedback)
        st.download_button(
            "Download pilot result", json.dumps(pilot, indent=2), "pilot.json", "application/json"
        )
