"""Page: clean up and reshape a table, one small step at a time (the pipeline builder)."""
import streamlit as st

from pipeline import AGGREGATES, CAST_TYPES, EXTRACT_KINDS, OPERATORS, OPS, apply_pipeline, describe
from intake import unique_name
from ui import flow
from workspace import datasets, explain, frames, need_data, pick_dataset, show, state

explain("3", "Clean up",
        "Like tidying your room: keep the things you want, throw away the things you don't, and put "
        "everything in order. Each step is one small change, and you can always undo it.",
        ["Pick a table.", "Choose a step (for example **Filter** keeps only the rows you want) and fill it in.",
         "Press **Add step**. The strip shows how many rows went in and came out of every step.",
         "When it looks right, **Save as dataset** to keep the result as a new table."])
if need_data():
    st.stop()
active = pick_dataset()
names = list(datasets)
current = datasets[active]
frame = current["frame"]


def step_form(op, cols, others):
    """The inputs for one kind of step. Returns the step, or None until it's filled in."""
    k = f"pf-{op}"
    if op == "filter":
        a, b, c = st.columns([2, 2, 3])
        column = a.selectbox("Column", cols, key=k + "c")
        operator = b.selectbox("Condition", OPERATORS, key=k + "o")
        value = "" if operator in ("is blank", "is not blank") else c.text_input(
            "Value" + (" (comma-separated)" if operator == "is one of" else ""), key=k + "v")
        return {"op": op, "column": column, "operator": operator, "value": value}
    if op in ("select", "drop", "dedupe"):
        label = "Columns" if op != "dedupe" else "Duplicate when these match (empty = whole row)"
        chosen = st.multiselect(label, cols, key=k + "c")
        return {"op": op, "columns": chosen} if chosen or op == "dedupe" else None
    if op == "rename":
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "new_name": b.text_input("New name", key=k + "n")}
    if op == "cast":
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"), "to": b.selectbox("To", CAST_TYPES, key=k + "t")}
    if op == "derive":
        a, b = st.columns([1, 3])
        name = a.text_input("New column", key=k + "n")
        formula = b.text_input("Formula", placeholder="price * quantity   ·   `unit cost` / 100   ·   score > 80", key=k + "f")
        return {"op": op, "name": name, "formula": formula} if name and formula else None
    if op == "fill":
        a, b, c = st.columns([3, 1, 2])
        chosen = a.multiselect("Columns (empty = all)", cols, key=k + "c")
        method = b.selectbox("With", ["value", "forward", "mean"], key=k + "m")
        value = c.text_input("Value", key=k + "v") if method == "value" else ""
        return {"op": op, "columns": chosen, "method": None if method == "value" else method, "value": value}
    if op == "replace":
        a, b, c = st.columns(3)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "pattern": b.text_input("Find (regex)", key=k + "p"), "replacement": c.text_input("Replace with", key=k + "r")}
    if op == "extract":
        a, b, c = st.columns(3)
        column = a.selectbox("From column", cols, key=k + "c")
        kind = b.selectbox("What", EXTRACT_KINDS, key=k + "k")
        pattern = c.text_input("Regex", key=k + "p") if kind == "custom regex" else ""
        name = c.text_input("New column name", value=f"{column}_{kind.replace(' ', '_')}", key=k + "n")
        return {"op": op, "column": column, "kind": kind, "pattern": pattern, "name": name}
    if op in ("split", "explode"):
        a, b = st.columns(2)
        return {"op": op, "column": a.selectbox("Column", cols, key=k + "c"),
                "separator": b.text_input("Separator", value=",", key=k + "s")}
    if op == "sort":
        a, b = st.columns([3, 1])
        chosen = a.multiselect("Sort by", cols, key=k + "c")
        return {"op": op, "columns": chosen, "descending": b.toggle("High to low", key=k + "d")} if chosen else None
    if op == "group":
        by = st.multiselect("Group by", cols, key=k + "b")
        a, b = st.columns(2)
        measures = a.multiselect("Summarize columns", cols, key=k + "m")
        funcs = b.multiselect("With", AGGREGATES, default=["count"], key=k + "f")
        aggs = [{"column": by[0] if by else cols[0], "func": "count"}] if "count" in funcs else []
        aggs += [{"column": c, "func": f} for c in measures for f in funcs if f != "count"]
        return {"op": op, "by": by, "aggregations": aggs} if by else None
    if op == "pivot":
        a, b, c, d = st.columns(4)
        index = a.multiselect("Rows", cols, key=k + "i")
        column = b.selectbox("Columns", cols, key=k + "c")
        values = c.selectbox("Values", [""] + cols, key=k + "v")
        func = d.selectbox("With", ["count", "sum", "mean", "min", "max"], key=k + "f")
        return {"op": op, "index": index, "columns": column, "values": values, "func": func} if index else None
    if op == "join":
        if not others:
            st.info("Load or save another dataset first.")
            return None
        a, b, c, d = st.columns(4)
        other = a.selectbox("Dataset", others, key=k + "d")
        left = b.selectbox("This column", cols, key=k + "l")
        right = c.selectbox("Equals its column", list(datasets[other]["frame"].columns), key=k + "r")
        how = d.selectbox("Keep", ["left", "inner", "outer", "right"], key=k + "h",
                          format_func=lambda h: {"left": "all rows here", "inner": "only matches",
                                                 "outer": "everything", "right": "all rows there"}[h])
        return {"op": op, "dataset": other, "left_on": left, "right_on": right, "how": how}
    if op == "union":
        if not others:
            st.info("Load or save another dataset first.")
            return None
        return {"op": op, "dataset": st.selectbox("Dataset", others, key=k + "d")}
    if op in ("sample", "limit"):
        return {"op": op, "n": st.number_input("Rows", 1, 1_000_000, 100, key=k + "n")}
    return None



steps = state["ws_steps"].setdefault(active, [])
result, run_log, error = apply_pipeline(frame, steps, frames())
others = [n for n in names if n != active]

chain = [{"n": "Source", "w": active, "r": f"{len(frame):,} rows", "cls": "src"}]
for entry in run_log:
    chain.append({"n": f"Step {entry['step']}", "w": entry["what"], "r": f"{entry['rows in']:,} → {entry['rows out']:,} rows"})
if error:
    chain.append({"n": f"STEP {len(run_log) + 1} · FAILED", "w": describe(steps[len(run_log)]), "r": "see below", "cls": "bad"})
chain.append({"n": "Output", "w": f"{len(result.columns)} columns", "r": f"{len(result):,} rows", "cls": "out"})
flow(chain)
if error:
    st.error(error)

left, right = st.columns([2, 3])
with left:
    st.markdown("##### Add a step")
    op = st.selectbox("Step", list(OPS), format_func=lambda o: f"{o.title()} — {OPS[o]}", key="pf-op")
    cols = [str(c) for c in result.columns] or ["(no columns)"]
    step = step_form(op, cols, others)
    if st.button("Add step", type="primary", disabled=step is None):
        steps.append(step)
        st.rerun()
with right:
    st.markdown("##### Steps")
    if not steps:
        st.caption("No steps yet. The output is the source as it is.")
    for i, s in enumerate(steps):
        a, b, c = st.columns([8, 1, 1])
        a.markdown(f"`{i + 1}` {describe(s)}")
        if b.button("↑", key=f"up-{active}-{i}", disabled=i == 0, help="Move up"):
            steps[i - 1], steps[i] = steps[i], steps[i - 1]
            st.rerun()
        if c.button("✕", key=f"del-{active}-{i}", help="Remove step"):
            steps.pop(i)
            st.rerun()
    if steps:
        a, b, c = st.columns([3, 2, 1])
        new_name = a.text_input("Save output as", value=f"{active}_v{sum(1 for d in datasets.values() if d['parent'] == active) + 1}",
                                label_visibility="collapsed")
        if b.button("Save as dataset", type="primary", disabled=bool(error), width="stretch"):
            name = unique_name(new_name.strip() or f"{active}_out", datasets)
            datasets[name] = {"frame": result, "kind": "table", "source": active,
                              "note": f"{len(result):,} rows from {len(steps)} step(s)", "parent": active,
                              "steps": list(steps)}
            state["ws_active"] = name
            st.rerun()
        if c.button("Clear", width="stretch"):
            steps.clear()
            st.rerun()
st.markdown("##### Output preview")
show(result.head(500), height=360)

