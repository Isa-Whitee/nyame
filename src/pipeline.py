"""
Pipelines: a list of steps that turn one dataset into a new one, like a data pipeline builder.

Each step is a small dictionary, so a pipeline can be saved, shown, edited and replayed:
    {"op": "filter", "column": "state", "operator": "equals", "value": "NY"}
apply_pipeline() runs the steps in order and reports, step by step, how many rows went in and out.
A step that fails stops the run and says which step and why; the earlier steps' result is kept.
"""
import re

import pandas as pd

from intake import ENTITY_PATTERNS, find_entities, infer_types

OPERATORS = ["equals", "not equals", "greater than", "at least", "less than", "at most", "contains",
             "does not contain", "starts with", "ends with", "matches regex", "is blank", "is not blank", "is one of"]
AGGREGATES = ["count", "sum", "mean", "median", "min", "max", "nunique", "first", "last", "std"]
CAST_TYPES = ["number", "text", "date", "true/false", "category"]
EXTRACT_KINDS = list(ENTITY_PATTERNS) + ["name", "all entities", "custom regex"]

# What each step does, in words, for the step picker.
OPS = {
    "filter":    "Keep rows that match a condition",
    "select":    "Keep only some columns",
    "drop":      "Remove columns",
    "rename":    "Rename a column",
    "cast":      "Change a column's type",
    "derive":    "New column from a formula",
    "fill":      "Fill blanks",
    "replace":   "Find and replace (regex)",
    "extract":   "Pull emails, phones, money, names... out of text",
    "split":     "Split a column into several",
    "explode":   "One row per item in a list",
    "dedupe":    "Remove duplicate rows",
    "sort":      "Sort rows",
    "group":     "Group and summarize",
    "pivot":     "Pivot (rows × columns table)",
    "join":      "Join with another dataset",
    "union":     "Stack another dataset underneath",
    "sample":    "Random sample of rows",
    "limit":     "First N rows",
}


def text_of(series):
    return series.astype(str).where(series.notna(), "")


def condition(frame, column, operator, value):
    col = frame[column]
    if operator == "is blank":
        return col.isna() | (text_of(col).str.strip() == "")
    if operator == "is not blank":
        return col.notna() & (text_of(col).str.strip() != "")
    if operator == "is one of":
        wanted = {v.strip().lower() for v in str(value).split(",")}
        return text_of(col).str.strip().str.lower().isin(wanted)
    if operator in ("greater than", "at least", "less than", "at most"):
        if pd.api.types.is_datetime64_any_dtype(col):
            other, left = pd.to_datetime(value), col
        else:
            other, left = float(value), pd.to_numeric(col, errors="coerce")
        return {"greater than": left > other, "at least": left >= other,
                "less than": left < other, "at most": left <= other}[operator]
    text, needle = text_of(col).str.lower(), str(value).lower()
    if operator == "equals":
        numeric = pd.to_numeric(pd.Series([value]), errors="coerce")[0]
        if pd.api.types.is_numeric_dtype(col) and not pd.isna(numeric):
            return col == numeric
        return text.str.strip() == needle.strip()
    if operator == "not equals":
        return ~condition(frame, column, "equals", value)
    if operator == "contains":
        return text.str.contains(needle, regex=False)
    if operator == "does not contain":
        return ~text.str.contains(needle, regex=False)
    if operator == "starts with":
        return text.str.startswith(needle)
    if operator == "ends with":
        return text.str.endswith(needle)
    if operator == "matches regex":
        return text_of(col).str.contains(str(value), regex=True, flags=re.IGNORECASE)
    raise ValueError(f"unknown operator '{operator}'")


def safe_formula(formula):
    """Formulas are column arithmetic and comparisons only: no attributes, no imports, no @ variables."""
    if not formula.strip():
        raise ValueError("the formula is empty")
    if "__" in formula or "@" in formula or "import" in formula or "lambda" in formula:
        raise ValueError("that formula uses something not allowed")
    return formula


def cast(series, to):
    if to == "number":
        return pd.to_numeric(text_of(series).str.replace(r"^[$€£]|,|%$", "", regex=True), errors="coerce")
    if to == "text":
        return text_of(series)
    if to == "date":
        return pd.to_datetime(series, errors="coerce", format="mixed")
    if to == "true/false":
        return text_of(series).str.strip().str.lower().isin(["true", "yes", "y", "1", "t"])
    if to == "category":
        return series.astype("category")
    raise ValueError(f"unknown type '{to}'")


def extract(series, kind, pattern=""):
    if kind == "custom regex":
        found = text_of(series).str.extract(f"({pattern})" if "(" not in pattern else pattern, expand=False)
        return found.iloc[:, 0] if isinstance(found, pd.DataFrame) else found
    if kind == "all entities":
        return text_of(series).map(lambda t: "; ".join(f"{k}: {v}" for k, v in find_entities(t)) or None)
    return text_of(series).map(lambda t: "; ".join(dict.fromkeys(v for k, v in find_entities(t) if k == kind)) or None)


def apply_step(frame, step, datasets):
    op = step["op"]
    if op == "filter":
        mask = condition(frame, step["column"], step["operator"], step.get("value", ""))
        return frame[mask.fillna(False)].reset_index(drop=True)
    if op == "select":
        return frame[[c for c in step["columns"] if c in frame.columns]]
    if op == "drop":
        return frame.drop(columns=[c for c in step["columns"] if c in frame.columns])
    if op == "rename":
        return frame.rename(columns={step["column"]: step["new_name"]})
    if op == "cast":
        frame = frame.copy()
        frame[step["column"]] = cast(frame[step["column"]], step["to"])
        return frame
    if op == "derive":
        frame = frame.copy()
        # Column names with spaces work when wrapped in backticks: `unit price` * qty
        frame[step["name"]] = frame.eval(safe_formula(step["formula"]), engine="python")
        return frame
    if op == "fill":
        frame = frame.copy()
        columns = step.get("columns") or list(frame.columns)
        for c in columns:
            if step.get("method") == "forward":
                frame[c] = frame[c].ffill()
            elif step.get("method") == "mean" and pd.api.types.is_numeric_dtype(frame[c]):
                frame[c] = frame[c].fillna(frame[c].mean())
            else:
                value = step.get("value", "")
                if pd.api.types.is_numeric_dtype(frame[c]):
                    value = pd.to_numeric(value, errors="coerce")
                frame[c] = frame[c].fillna(value)
        return frame
    if op == "replace":
        frame = frame.copy()
        frame[step["column"]] = text_of(frame[step["column"]]).str.replace(
            step["pattern"], step.get("replacement", ""), regex=True)
        return infer_types(frame) if step.get("retype", True) else frame
    if op == "extract":
        frame = frame.copy()
        frame[step.get("name") or f"{step['column']}_{step['kind']}"] = extract(
            frame[step["column"]], step["kind"], step.get("pattern", ""))
        return frame
    if op == "split":
        frame = frame.copy()
        parts = text_of(frame[step["column"]]).str.split(step.get("separator") or ",", expand=True,
                                                         regex=False).apply(lambda s: s.str.strip())
        parts.columns = [f"{step['column']}_{i + 1}" for i in range(parts.shape[1])]
        return infer_types(pd.concat([frame, parts], axis=1))
    if op == "explode":
        frame = frame.copy()
        frame[step["column"]] = text_of(frame[step["column"]]).str.strip("[]").str.split(step.get("separator") or ",")
        frame = frame.explode(step["column"])
        frame[step["column"]] = frame[step["column"]].str.strip().str.strip("\"'")
        return infer_types(frame.reset_index(drop=True))
    if op == "dedupe":
        return frame.drop_duplicates(subset=step.get("columns") or None).reset_index(drop=True)
    if op == "sort":
        return frame.sort_values(step["columns"], ascending=not step.get("descending", False),
                                 na_position="last").reset_index(drop=True)
    if op == "group":
        by = step["by"]
        aggs = step.get("aggregations") or [{"column": by[0], "func": "count"}]
        named = {}
        for a in aggs:
            label = f"{a['func']}_{a['column']}" if a["func"] != "count" else "count"
            named[label] = pd.NamedAgg(column=a["column"], aggfunc="size" if a["func"] == "count" else a["func"])
        return frame.groupby(by, dropna=False).agg(**named).reset_index().sort_values(
            list(named)[0], ascending=False).reset_index(drop=True)
    if op == "pivot":
        values, func = step.get("values"), step.get("func", "count")
        if not values:   # no values column: count rows in each cell
            frame, values, func = frame.assign(rows=1), "rows", "sum" if func == "count" else func
        table = pd.pivot_table(frame, index=step["index"], columns=step["columns"], values=values,
                               aggfunc=func, fill_value=0)
        table.columns = [" / ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in table.columns]
        return table.reset_index()
    if op == "join":
        other = datasets[step["dataset"]]
        left, right = frame[step["left_on"]], other[step["right_on"]]
        # Join keys match as trimmed, lower-case text, so 'NY' finds 'ny ' and 7 finds '7'.
        lk, rk = "__nyame_key_l", "__nyame_key_r"
        a = frame.assign(**{lk: text_of(left).str.strip().str.lower()})
        b = other.assign(**{rk: text_of(right).str.strip().str.lower()})
        merged = a.merge(b, left_on=lk, right_on=rk, how=step.get("how", "left"),
                         suffixes=("", f" ({step['dataset']})"))
        return merged.drop(columns=[lk, rk]).reset_index(drop=True)
    if op == "union":
        return pd.concat([frame, datasets[step["dataset"]]], ignore_index=True, sort=False)
    if op == "sample":
        n = min(int(step.get("n", 100)), len(frame))
        return frame.sample(n=n, random_state=int(step.get("seed", 0))).reset_index(drop=True)
    if op == "limit":
        return frame.head(int(step.get("n", 100))).reset_index(drop=True)
    raise ValueError(f"unknown step '{op}'")


def describe(step):
    """One line, in words, for the step list and the lineage graph."""
    op = step["op"]
    if op == "filter":
        tail = "" if step["operator"] in ("is blank", "is not blank") else f" {step.get('value', '')!r}"
        return f"Filter: {step['column']} {step['operator']}{tail}"
    if op in ("select", "drop"):
        return f"{op.title()}: {', '.join(step['columns'][:6])}{'…' if len(step['columns']) > 6 else ''}"
    if op == "rename":
        return f"Rename: {step['column']} → {step['new_name']}"
    if op == "cast":
        return f"Type: {step['column']} → {step['to']}"
    if op == "derive":
        return f"New column {step['name']} = {step['formula']}"
    if op == "fill":
        how = step.get("method") or f"{step.get('value', '')!r}"
        return f"Fill blanks in {', '.join(step.get('columns') or ['all columns'])} with {how}"
    if op == "replace":
        return f"Replace /{step['pattern']}/ in {step['column']} with {step.get('replacement', '')!r}"
    if op == "extract":
        return f"Extract {step['kind']} from {step['column']}"
    if op in ("split", "explode"):
        return f"{op.title()} {step['column']} on {step.get('separator') or ','!r}"
    if op == "dedupe":
        return f"Remove duplicates{' by ' + ', '.join(step['columns']) if step.get('columns') else ''}"
    if op == "sort":
        return f"Sort by {', '.join(step['columns'])}{' (high to low)' if step.get('descending') else ''}"
    if op == "group":
        aggs = ", ".join(f"{a['func']}({a['column']})" for a in step.get("aggregations") or []) or "count"
        return f"Group by {', '.join(step['by'])}: {aggs}"
    if op == "pivot":
        return f"Pivot {', '.join(step['index'])} × {step['columns']}"
    if op == "join":
        return f"{step.get('how', 'left').title()} join {step['dataset']} on {step['left_on']} = {step['right_on']}"
    if op == "union":
        return f"Stack {step['dataset']} underneath"
    if op in ("sample", "limit"):
        return f"{OPS[op].split(' ')[0]} {step.get('n', 100)} rows" if op == "limit" else f"Sample {step.get('n', 100)} rows"
    return op


def apply_pipeline(frame, steps, datasets):
    """Runs every step. Returns (result, log, error). log has rows in/out per step."""
    log = []
    for number, step in enumerate(steps, start=1):
        before = len(frame)
        try:
            frame = apply_step(frame, step, datasets)
        except Exception as error:
            message = f"Step {number} ({describe(step)}) failed: {type(error).__name__}: {error}"
            return frame, log, message
        log.append({"step": number, "what": describe(step), "rows in": before, "rows out": len(frame),
                    "columns": len(frame.columns)})
    return frame, log, None


# ---------- Profiling ----------

def column_kind(series):
    if pd.api.types.is_bool_dtype(series):
        return "true/false"
    if pd.api.types.is_numeric_dtype(series):
        return "number"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "date"
    if isinstance(series.dtype, pd.CategoricalDtype):
        return "category"
    filled = series.dropna()
    if not filled.empty and filled.astype(str).str.len().mean() > 60:
        return "long text"
    if not filled.empty and filled.nunique() <= max(20, len(filled) * 0.05):
        return "category"
    return "text"


def profile(frame):
    """One row per column: type, blanks, distinct values, range and most common value."""
    rows = []
    for c in frame.columns:
        s = frame[c]
        filled = s.dropna()
        kind = column_kind(s)
        row = {"column": c, "type": kind, "filled": f"{len(filled) / max(len(s), 1):.0%}",
               "distinct": int(filled.astype(str).nunique()), "min": "", "max": "", "mean": "", "top value": ""}
        if kind in ("number", "date") and not filled.empty:
            row["min"], row["max"] = str(filled.min())[:19], str(filled.max())[:19]
            if kind == "number":
                row["mean"] = f"{filled.mean():,.4g}"
        if not filled.empty:
            top = filled.astype(str).value_counts()
            row["top value"] = f"{top.index[0][:40]} ({top.iloc[0]:,})"
        rows.append(row)
    return pd.DataFrame(rows)


def geo_columns(frame):
    """(latitude column, longitude column) if the table has places on a map."""
    names = {c.lower().strip(): c for c in frame.columns if pd.api.types.is_numeric_dtype(frame[c])}
    lat = next((names[n] for n in names if n in ("lat", "latitude", "y_lat") or n.endswith(" lat") or n.endswith("_lat")), None)
    lon = next((names[n] for n in names if n in ("lon", "lng", "long", "longitude") or n.endswith(("_lon", "_lng", " lon", " lng"))), None)
    if lat and lon:
        a, b = frame[lat].dropna(), frame[lon].dropna()
        if a.between(-90, 90).all() and b.between(-180, 180).all():
            return lat, lon
    return None, None


def search(datasets, query, limit=500):
    """Every cell, in every dataset, that contains the query text."""
    query = query.strip().lower()
    hits = []
    if not query:
        return pd.DataFrame(hits)
    for name, frame in datasets.items():
        for c in frame.columns:
            text = text_of(frame[c]).str.lower()
            for index in text[text.str.contains(query, regex=False)].index[:limit]:
                hits.append({"dataset": name, "row": int(index) + 1, "column": c, "value": str(frame.at[index, c])[:200]})
                if len(hits) >= limit:
                    return pd.DataFrame(hits)
    return pd.DataFrame(hits)
