"""Page: the web. Everything imported, as one nebula around what the files are about, with the story of any connection."""
import html

import anthropic
import streamlit as st

import ai
from case import lines_of
from constellation import show
from orbit_view import orbit
from assistant_ui import chat, PROMPT
from workspace import data_key, datasets, explain, need_data, state, understanding

explain("2", "The web", "Explore relationships across sources and trace each link back to its records.",
        ["Search the nebula with Enter. Choose Focused for a paged list of direct connections.",
         "In Focused mode, Back retraces your path. Reset returns to the main topic. The graph samples large imports.",
         "Ollama can explain a selection locally. Paid providers run only when you ask."])
if need_data():
    st.stop()

with st.spinner("Reading your files…"):
    known = understanding()
case, web, topics = known["case"], known["web"], known["topics"]

if web.nodes and not topics:
    topics = list(web.nodes)[:25]
if not web.nodes:
    st.warning("Nyame couldn't find any names, places or shared values to connect in these files yet. "
               "Try adding more files about the same subject.")
    st.stop()

# What Nyame thinks the files are about, and why
if case.get("kind"):
    why = "".join(f"<li><span class='nx-src'>{html.escape(src)}</span> “{html.escape(text[:150])}”</li>"
                  for _, text, src in case["evidence"][:3])
    extra = ""
    if case.get("summary"):
        extra = f"<div class='nx-case-sum'>{html.escape(case['summary'])}</div>"
    with st.expander(f"{case['kind'].upper()}  /  {case['title']}  ·  Review supporting records"):
        st.markdown(
            f"<div class='nx-case'><div class='nx-case-k'>{html.escape(case['kind'].upper())} · "
            f"{case['confidence']:.0%} SURE · READ BY {html.escape(case['by'].upper())}</div>"
            f"<div class='nx-case-t'>{html.escape(case['title'])}</div>{extra}"
            f"<div class='nx-case-why'>Why Nyame thinks so:</div><ul class='nx-case-ev'>{why}</ul></div>",
            unsafe_allow_html=True)
else:
    st.caption("These files don't read like a case, so the middle is the thing that reaches the most files.")

a, b = st.columns([3, 2], vertical_alignment="bottom")
topic = a.selectbox("Primary object", topics, key="web-topic",
                    format_func=lambda k: f"{web.nodes[k]['label']}  ·  {web.nodes[k]['group']}")
with b:
    if ai.available():
        if case.get("by") == "Claude":
            if st.button("Go back to Nyame's built-in reading", width="stretch"):
                state.get("ai_case", {}).pop(data_key(), None)
                st.rerun()
        elif st.button("Let Claude read the case", width="stretch",
                       help="Sends a sample of your files to Claude (Anthropic's API) to read what they're about."):
            try:
                with st.spinner("Claude is reading your files…"):
                    reading = ai.read_case(lines_of(datasets))
                state.setdefault("ai_case", {})[data_key()] = reading
                st.rerun()
            except (anthropic.APIError, RuntimeError) as error:
                st.error(f"Claude couldn't read the files: {error}")

count = sum(n["kind"] == "record" for n in web.nodes.values())
st.caption(f"{count:,} graph records from {web.total_rows:,} rows and lines · {len(web.nodes):,} indexed nodes. "
           "Large imports use the first rows of each file. Full tables remain in your workspace.")
mode = st.radio("Web layout", ["Nebula", "Focused"], horizontal=True)
if mode == "Nebula":
    st.caption("Drag to rotate · Scroll to zoom · Select a line to inspect the relationship · Ctrl/⌘-click to compare · Esc to clear")
    notes, selected = orbit(known, topic)
else:
    notes, selected = show(known, topic)
st.markdown("#### Lead analysis" if selected else "#### Ask Nyame")
if selected:
    chat(notes, case, known["trail"][-1], "lead", PROMPT)
else:
    chat(ai.context_block(case, web, topic), case, topic, "lead")
