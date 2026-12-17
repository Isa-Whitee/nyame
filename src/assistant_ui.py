"""Page-independent assistant with separate history for each lead."""
from pathlib import Path
import streamlit as st
import ai
from workspace import data_key, state, understanding

PROMPT = "Explain this lead, its strongest connections and uncertainties. Cite the visible sources. Avoid inferring guilt."

def chat(context, case, topic, scope, prompt=""):
    context = "Review mode: " + state.get("review_mode", "General") + ". " + context
    providers = ["OpenAI", "Claude"] if ai.available() else ["OpenAI"]
    providers.insert(0,"Ollama")
    provider = st.radio("Answer with", providers, horizontal=True, key=scope+"_provider")
    ready = True
    chat_key = ("chat", provider, data_key(), scope, topic)
    if provider == "Ollama":
        from ollama_panel import panel
        st.caption("Your browser sends up to 12,000 characters of this view and recent chat to Ollama on your "
                   "computer. Clips chosen here stay local. Workspace uploads reach the Streamlit server. Changing views can reset this chat.")
        # Clicking the web only selects. Llama explains a lead when asked, or on every new selection if the
        # person switched that on; the choice lives outside the widget so it survives pages with nothing selected.
        run = ""
        if prompt:
            pref = scope + "_auto_pref"
            state.setdefault(pref, False)
            left, right = st.columns([3, 2])
            auto = right.toggle("Explain every new selection", value=state[pref], key=scope + "_auto",
                                on_change=lambda: state.__setitem__(pref, state[scope + "_auto"]))
            asked = scope + "_explain_for"
            if not auto and left.button("Explain this lead with Llama", key=scope + "_explain", type="primary"):
                state[asked] = str(topic)
            if auto or state.get(asked) == str(topic):
                run = prompt
        st.iframe(panel(context, ai.ANALYST, run), height=745)
        with st.expander("Set up Ollama on your Mac or troubleshoot the connection"):
            launcher = Path(__file__).resolve().parents[1] / "Nyame-Ollama.command"
            st.download_button("Get Mac launcher", launcher.read_bytes(), launcher.name,
                               key=scope+"_download", on_click="ignore")
            st.write("Save in Downloads. In Terminal run the command below. The launcher installs Ollama "
                     "if needed, downloads Llama 3.2 3B for chat and Gemma 3 4B for video once and opens Nyame. Leave Terminal open.")
            st.code('bash "$HOME/Downloads/Nyame-Ollama.command"',language="bash")
            st.caption("Allow local network access if prompted. Control-C stops the launcher. "
                       "If your browser blocks local requests, run Nyame locally.")
        ready = False
    elif provider == "OpenAI":
        st.caption("GPT-5 mini · Your key goes through this app's server for this session. "
                   "When you ask, OpenAI receives a sample of records, graph summary, question and recent chat. "
                   "Your API account pays. Only use data you have permission to share.")
        token = st.text_input("Your OpenAI API key", type="password", key=scope+"_token",
                              help="Create a dedicated key at https://platform.openai.com/api-keys").strip()
        ready = bool(token)
        def forget_openai():
            state.pop(scope+"_token", None)
            chats = state.get("chats", {})
            for key in list(chats):
                if key[:2] == ("chat", "OpenAI"):
                    del chats[key]
        if ready:
            st.button("Forget key and clear OpenAI chats", key=scope+"_forget", on_click=forget_openai)
    else:
        st.caption("When you ask, Anthropic receives a sample of records, the case summary and chat history.")
    if ready:
        history = state.setdefault("chats", {}).setdefault(chat_key, [])
        if history and st.button("Clear this chat", key=scope+"_clear"):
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
        if prompt:
            suggestions = [prompt]
        picked = None
        if not history:
            cols = st.columns(len(suggestions))
            for col, text in zip(cols, suggestions):
                if col.button(text, width="stretch", key=scope+text):
                    picked = text
        question = st.chat_input("Ask Nyame anything…", key=scope+"_question") or picked
        if question:
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                try:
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


@st.dialog("Ask Nyame", width="large")
def open_chat(page):
    from workspace import datasets
    context = "Current page: " + page + ". "
    case = {}
    if datasets:
        known = understanding()
        case = known["case"]
        trail = known.get("trail", [])
        if trail:
            from constellation import lead_notes, PAGE
            key, start = trail[-1]
            links = known["adjacency"]
            context += lead_notes(known["web"],links,key,known.get("visible",[])) + "\n"
        if known["topics"]:
            context += ai.context_block(case, known["web"], known["topics"][0], limit=9000)
        else:
            from case import lines_of
            context += ai.material(lines_of(datasets), limit=9000)
    else:
        context += ("Nyame guide. Bring in data imports files and practice sets. The web explores connected "
                    "leads. Clean up transforms data. Charts & search explores patterns. Save & history "
                    "exports work. Maintenance analyzes equipment. No data loaded.")
    chat(context, case, "workspace", "global")
