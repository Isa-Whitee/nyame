"""Page: how Nyame works: what's switched on here, how fast it is, and how to run your own."""
import json
import os

import pandas as pd
import streamlit as st

import ai
import storage
from workspace import PROJECT_FOLDER, explain

explain("?", "How it works",
        "Nyame is a set of engines with a website on top. This page shows which parts are switched on here, "
        "how fast they are with lots of data, and how to run your own copy with a database.")


def status(on, yes, no):
    color, word = ("#3ddc97", yes) if on else ("#7d8796", no)
    return f"<span class='nx-status' style='color:{color};border:1px solid {color}55'>{word}</span>"


st.markdown("<div class='nx-section'>What's switched on here</div>", unsafe_allow_html=True)
rows = [
    ("Reading any file", status(True, "On", ""), "CSV, Excel, JSON, Parquet, XML, HTML, SQLite, PDF, text and logs."),
    ("Case reading", status(True, "On", ""), "Works out what the files are about (a homicide, a disappearance, "
     "an equipment failure…) and puts it at the centre of the web, with the lines that decided it."),
    ("Fuzzy matching", status(True, "On", ""), "Pump 101 A, PMP-0101-A and P101A_VIB_HI are one pump; "
     "close spellings of the same name are one name."),
    ("PostgreSQL storage", status(storage.available(), "Connected", "Off"),
     "Save and load whole workspaces. Off on the public demo, so no visitor can see another's data; "
     "on when you run it with Docker."),
    ("Ollama", status(True, "Local", ""), "Ask Nyame on any page. Check connection to verify Llama on your computer."),
    ("OpenAI", status(True, "Optional", ""), "Enter your session key when you want to use GPT-5 mini."),
    ("Claude (AI analyst)", status(ai.available(), "Connected", "Off"),
     f"Reads the case and answers questions with sources, using {ai.MODEL}. Needs an Anthropic API key."),
]
for name, badge, words in rows:
    a, b = st.columns([1, 4])
    a.markdown(f"**{name}**<br>{badge}", unsafe_allow_html=True)
    b.markdown(words)

st.markdown("<div class='nx-section'>Speed</div>", unsafe_allow_html=True)
path = os.path.join(PROJECT_FOLDER, "docs", "benchmarks.json")
if os.path.exists(path):
    bench = json.load(open(path))
    table = pd.DataFrame([{"records": f"{r['records']:,}", **{k: f"{v:.2f}s" for k, v in r["seconds"].items() if k != "generate"},
                           "total": f"{r['total_seconds']:.1f}s", "records / second": f"{r['records_per_second']:,}",
                           "peak memory": f"{r['peak_memory_mb']:,} MB"} for r in bench["results"]])
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption(f"Synthetic work orders, equipment written 7 ways. {bench['meta']['machine']}, Python "
               f"{bench['meta']['python']}. read = parse and type every column; pipeline = filter and group; "
               "fuzzy = match every equipment reference; analyze = the full maintenance analysis; web = build the "
               "picture (capped at a few thousand records on purpose); store / load = database round trip. "
               "Run it yourself: python3 bench/benchmark.py")
else:
    st.caption("Run python3 bench/benchmark.py to measure it on your machine.")

st.markdown("<div class='nx-section'>Run your own, with a database</div>", unsafe_allow_html=True)
st.code("git clone https://github.com/Isa-Whitee/nyame\ncd nyame\ndocker compose up", language="bash")
st.markdown("Then open http://localhost:8501. Docker starts PostgreSQL next to the app; saved workspaces live in a "
            "volume and survive restarts. To switch on Claude, put `ANTHROPIC_API_KEY=...` in a `.env` file first.")

with st.expander("Commercial review benchmark"):
    from pathlib import Path
    results = Path(PROJECT_FOLDER) / "docs" / "review-benchmarks.md"
    if results.is_file():
        st.markdown(results.read_text())
    else:
        st.caption("Run python3 bench/review_benchmark.py to measure local review performance.")
