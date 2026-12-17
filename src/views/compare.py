"""Cross-source inspection and reproducible transformations."""

import pandas as pd
import streamlit as st

from investigate import build_index, candidates, lookup, replay, weighted_path
from web import connection_story
from workspace import data_key, datasets, explain, need_data, show, state, understanding

explain("", "Compare records", "Trace links, compare spellings or replay a saved set of transformations.")
if need_data():
    st.stop()
key = data_key()
tool = st.radio(
    "Tool",
    ["Find records", "Similar labels", "Connection path", "Timeline", "Replay pipeline"],
    horizontal=True,
)
if tool == "Find records":
    st.caption(
        "All words must appear in the same record. Index covers the first 20,000 imported records across files, up to 24 fields, 512 characters per field and 2,048 per record. Excludes extracted entity lists."
    )
    q = st.text_input("Search words", placeholder="e.g. door alarm")
    if q.strip():
        if state.get("index_key") != key:
            state.word_index = build_index(datasets)
            state.index_key = key
        found = lookup(state.word_index, q)
        st.caption(f"{len(state.word_index[1]):,} records indexed · up to 250 results")
        if found:
            show(pd.DataFrame(found, columns=["Dataset", "Imported row", "Excerpt"]))
        else:
            st.info("No indexed matches. Try Charts & search for a broader scan.")
elif tool == "Similar labels":
    st.caption(
        "Review spelling variants of products, suppliers or assets. Scores measure text similarity only. No identities are inferred or rows merged."
    )
    names = [n for n, d in datasets.items() if d["kind"] == "table" and len(d["frame"].columns)]
    if not names:
        st.info("Load a table with a label column.")
        st.stop()
    name = st.selectbox("Dataset", names)
    f = datasets[name]["frame"]
    col = st.selectbox("Label field", list(f))
    threshold = st.slider("Minimum similarity", 70, 100, 88)
    st.caption(
        "Checks up to 5,000 distinct labels of 3–120 characters in the first 50,000 rows. Candidate blocking may miss matches. Groups can include indirectly linked pairs."
    )
    if st.button("Compare labels", type="primary"):
        rows, stats = candidates(f[col], threshold)
        st.caption(
            f"{stats['labels']:,} labels · {stats['compared']:,} comparisons · {stats['pairs']:,} pairs · first 500 shown"
        )
        if stats["limited"]:
            st.warning("A scan limit was reached. Narrow the input for better coverage.")
        if rows:
            show(pd.DataFrame(rows))
        else:
            st.info("No candidate pairs above the threshold.")
elif tool == "Replay pipeline":
    names = [n for n, d in datasets.items() if d.get("parent")]
    if not names:
        st.info("In Clean up, add steps and save as a dataset first.")
        st.page_link("views/clean.py", label="Clean up")
        st.stop()
    target = st.selectbox("Rebuild from source", names)
    st.caption(
        "Runs saved recipes in dependency order, including joins. Cycles stop execution. Existing datasets remain unchanged."
    )
    if st.button("Replay", type="primary"):
        try:
            f, order = replay(datasets, target)
            st.text(" → ".join(order))
            st.caption(f"{len(f):,} rows · preview of first 250")
            show(f.head(250))
            st.download_button(
                "Export replay as JSON", f.to_json(orient="records", date_format="iso"), "replay.json"
            )
        except (KeyError, ValueError, TypeError) as exc:
            st.error(f"Could not replay this branch. {exc}")
else:
    web = understanding()["web"]
    st.caption(
        "The web samples large datasets. Connections describe co-occurrence only. Review original records before drawing conclusions."
    )
    if tool == "Timeline":
        events = [x for x in web.nodes.values() if x["kind"] == "record"]
        st.caption(
            "Times may use inferred dates or AM/PM. Undated records appear last. Compare with the original text."
        )
        rows = [
            {
                "Interpreted time": x["when_label"] or "Unknown",
                "Source": x["source"],
                "Original record": x["text"],
            }
            for x in sorted(events, key=lambda x: (not x["when"], x["when"]))
        ]
        if rows:
            show(pd.DataFrame(rows))
        else:
            st.info("No event records in this graph.")
    else:
        nodes = [n for n, d in web.nodes.items() if d["kind"] == "thing"]
        if len(nodes) < 2:
            st.info("The graph needs at least two labels.")
            st.stop()
        label = lambda n: web.nodes[n]["label"]
        a, b = st.columns(2)
        start = a.selectbox("From", nodes, format_func=label)
        end = b.selectbox("To", [n for n in nodes if n != start], format_func=label)
        if st.toggle(
            "Prefer paths through less common labels",
            help="Adds log₂(1 + degree) for each label entered. This is not a confidence score.",
        ):
            path, edges = weighted_path(web, start, end)
        else:
            story = connection_story(web, start, end)
            path, edges = story["path"], story["steps"]
        if not path:
            st.info("No path in this graph.")
        else:
            st.text(" → ".join(map(label, path)))
            for i, e in enumerate(edges):
                st.text(f"{i + 1}. {label(path[i])} → {label(path[i + 1])} · {e['label']}\n{e['evidence']}")
