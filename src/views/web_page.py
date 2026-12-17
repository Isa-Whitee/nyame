"""Page: the web. Everything imported, as one nebula around what the files are about, with the story of any connection."""
import html

import anthropic
import streamlit as st

import ai
from case import lines_of
from nebula_view import nebula_html
from workspace import data_key, datasets, explain, need_data, state, understanding

explain("2", "The web",
        "Every dot is one thing from your files: a person, a place, a machine, a line someone wrote. "
        "Lines join things that go together. The bright middle is what your files are about: Nyame reads them "
        "and works out whether it's a death, a disappearance, a broken machine or something else. "
        "Click any dot or line and Nyame shows you how it connects to the middle, in the order it happened.",
        ["The bright middle is **the case**: what Nyame thinks your files are about. The box above the picture says why.",
         "Each ring is a group: one of your files, or one kind of thing (names, places, equipment…).",
         "Point at a dot to see its links. **Click** it and the panel tells its story, oldest first, with the file behind each part.",
         "Hold **⌘ (Mac) or Ctrl (Windows)** and click more dots to see several stories on one timeline.",
         "Drag to spin it, right-drag to move it, scroll to zoom. **Esc** clears.",
         "**Ask Nyame** (below the picture) lets Claude answer questions about your files, if it's switched on."])
if need_data():
    st.stop()

with st.spinner("Reading your files…"):
    known = understanding()
case, web, topics = known["case"], known["web"], known["topics"]

if not web.nodes or not topics:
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
    st.markdown(
        f"<div class='nx-case'><div class='nx-case-k'>{html.escape(case['kind'].upper())} · "
        f"{case['confidence']:.0%} SURE · READ BY {html.escape(case['by'].upper())}</div>"
        f"<div class='nx-case-t'>{html.escape(case['title'])}</div>{extra}"
        f"<div class='nx-case-why'>Why Nyame thinks so:</div><ul class='nx-case-ev'>{why}</ul></div>",
        unsafe_allow_html=True)
else:
    st.caption("These files don't read like a case, so the middle is the thing that reaches the most files.")

a, b = st.columns([3, 2], vertical_alignment="bottom")
topic = a.selectbox("What goes in the bright middle", topics, key="web-topic",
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

st.iframe(nebula_html(web, topic, height=760), height=770)

# Ask Nyame: Claude answers questions about the files, citing the row or line behind every claim
st.markdown("<div class='nx-section'>ASK NYAME</div>", unsafe_allow_html=True)
if not ai.available():
    st.caption("Ask Nyame uses Claude to answer questions about your files. It's off here because no Anthropic API "
               "key is set. Add ANTHROPIC_API_KEY to the environment or to Streamlit secrets to switch it on.")
else:
    chat_key = ("chat", data_key(), topic)
    history = state.setdefault("chats", {}).setdefault(chat_key, [])
    st.caption("Claude reads the case, the main things and every record in time order, and answers with the "
               "file and row behind each point. Your files are sent to Anthropic's API when you ask.")
    for turn in history:
        with st.chat_message("user" if turn["role"] == "user" else "assistant"):
            st.markdown(turn["content"])
    suggestions = ["Who was the last person to see the victim, and when?", "Which accounts don't line up?",
                   "What should we look at next?"] if case.get("kind") in ("homicide", "missing person") else \
                  ["Why does the top asset keep failing?", "What should maintenance fix first?",
                   "What changed before the failures started?"] if case.get("kind") == "equipment failure" else \
                  ["What are these files about?", "What stands out?", "What doesn't add up?"]
    picked = None
    if not history:
        cols = st.columns(len(suggestions))
        for col, text in zip(cols, suggestions):
            if col.button(text, width="stretch"):
                picked = text
    question = st.chat_input("Ask about your files…") or picked
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                context = ai.context_block(case, web, topic)
                answer = st.write_stream(ai.ask(question, history, context))
                history += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
            except anthropic.APIError as error:
                st.error(f"Claude couldn't answer: {error}")
