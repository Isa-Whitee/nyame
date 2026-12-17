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
         "**Ask Nyame** (below the picture) lets OpenAI or Claude answer questions about your files, if it's switched on."])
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

# Ask Nyame: the selected provider answers questions about the files, citing the row or line behind every claim
st.markdown("<div class='nx-section'>ASK NYAME</div>", unsafe_allow_html=True)
providers = ["OpenAI", "Claude"] if ai.available() else ["OpenAI"]
providers.append("Ollama")
provider = st.radio("Answer with", providers, horizontal=True)
ready = True
chat_key = ("chat", provider, data_key(), topic)
if provider == "Ollama":
    from ollama_panel import panel
    st.caption("Your browser sends up to 12,000 characters of this view and recent chat to Ollama on your "
               "computer. Uploads still reach the Streamlit server. Changing views can reset this chat.")
    st.iframe(panel(ai.context_block(case, web, topic, limit=11000), ai.ANALYST), height=415)
    with st.expander("Set up Ollama on your Mac or troubleshoot the connection"):
        st.markdown("Install [Ollama](https://ollama.com/download/mac). Quit its menu bar app, then run "
                    "this in Terminal to allow this site to contact your local Ollama while the command runs.")
        st.code("OLLAMA_ORIGINS=https://nyame-data.streamlit.app ollama serve", language="bash")
        st.write("In a second Terminal tab, download the model once.")
        st.code("ollama pull gemma3:4b", language="bash")
        st.write("Click Check connection. Allow local network access if prompted. If your browser blocks "
                 "local requests, run Nyame locally instead. Stop the server with Ctrl+C when done.")
    ready = False
elif provider == "OpenAI":
    st.caption("GPT-5 mini · Your key goes through this app's server for this session. "
               "When you ask, OpenAI receives a sample of records, graph summary, question and recent chat. "
               "Your API account pays. Only use data you have permission to share.")
    token = st.text_input("Your OpenAI API key", type="password", key="nyame_openai_token",
                          help="Create a dedicated key at https://platform.openai.com/api-keys").strip()
    ready = bool(token)
    def forget_openai():
        state.pop("nyame_openai_token", None)
        chats = state.get("chats", {})
        for key in list(chats):
            if key[:2] == ("chat", "OpenAI"):
                del chats[key]
    if ready:
        st.button("Forget key and clear OpenAI chats", on_click=forget_openai)
else:
    st.caption("When you ask, Anthropic receives a sample of records, the case summary and chat history.")
if ready:
    history = state.setdefault("chats", {}).setdefault(chat_key, [])
    if history and st.button("Clear this chat"):
        history.clear()
        st.rerun()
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
                stream = (ai.ask_openai(question, history, context, token) if provider == "OpenAI"
                          else ai.ask(question, history, context))
                answer = st.write_stream(stream)
                if answer:
                    history += [{"role": "user", "content": question}, {"role": "assistant", "content": answer}]
            except Exception as error:
                # Never expose provider exceptions, which can contain credential fragments.
                code = getattr(error, "status_code", None)
                st.error({401: "Check the API key.", 403: "Check model permissions.",
                          429: "Check API credits or rate limits."}.get(
                              code, "Could not complete the answer. Check the connection and model access."))
