"""Page: the web. Everything imported, as one nebula around its main topic, with the story of any connection."""
import streamlit as st

from nebula_view import nebula_html
from web import build_web, topic_candidates
from workspace import datasets, explain, need_data, state

explain("2", "The web",
        "Every dot is one thing from your files: a person, a place, a phone call, a line someone wrote. "
        "Lines join things that go together. The bright middle is what your files are mostly about. "
        "Click any dot or line and Nyame shows you how it connects to the middle, in the order it happened.",
        ["Look at the bright middle: that's the **main topic**. You can change it below.",
         "Each ring is a group: one of your files, or one kind of thing (names, places…).",
         "**Click** a dot or a line. The panel on the right tells its story, oldest first, and says which file each part came from.",
         "Hold **⌘ (Mac) or Ctrl (Windows)** and click more dots to see several stories on one timeline.",
         "Drag to spin it, right-drag to move it, scroll to zoom. **Esc** clears."])
if need_data():
    st.stop()

key = tuple(sorted((n, len(d["frame"])) for n, d in datasets.items()))
if state.get("web_cache", {}).get("key") != key:
    web = build_web(datasets)
    state["web_cache"] = {"key": key, "web": web, "topics": topic_candidates(web)}
web, topics = state["web_cache"]["web"], state["web_cache"]["topics"]

if not web.nodes or not topics:
    st.warning("Nyame couldn't find any names, places or shared values to connect in these files yet. "
               "Try adding more files about the same subject.")
    st.stop()

a, b = st.columns([2, 3])
topic = a.selectbox("Main topic (the bright middle)", topics, key="web-topic",
                    format_func=lambda k: f"{web.nodes[k]['label']}  ·  {web.nodes[k]['group']}")
b.markdown(f"<div class='nx-hint'>Nyame picked <b>{web.nodes[topics[0]]['label']}</b> because it shows up in the most "
           f"different files. Pick another to put it in the middle instead.</div>", unsafe_allow_html=True)
st.iframe(nebula_html(web, topic, height=780), height=790)
