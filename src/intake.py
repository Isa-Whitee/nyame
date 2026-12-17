"""
Universal intake: turns ANY file (or pasted text) into one or more tables (pandas DataFrames).

Tables:      CSV, TSV, pipe or semicolon files, JSON, JSON Lines, Excel (every sheet), Parquet, Feather,
             XML, HTML tables, SQLite databases (every table)
Documents:   PDF, text, Markdown, logs: one row per line, plus a table of the entities found in them
             (emails, phone numbers, links, money, dates, IP addresses, names)
Anything else (images, archives...): one row describing the file, so nothing is silently skipped.

Every function here takes bytes or text and returns plain DataFrames, so it works the same in the
dashboard, in tests and in scripts.
"""
import csv
import io
import json
import os
import re
import sqlite3
import tempfile
import warnings

import pandas as pd

# a safety cap per table on the public app; self-hosted installs (and the benchmarks) can raise it
MAX_ROWS = int(os.environ.get("NYAME_MAX_ROWS", 200_000))

TABLE_EXTENSIONS = {".csv", ".tsv", ".tab", ".psv", ".json", ".jsonl", ".ndjson", ".xlsx", ".xlsm", ".xls",
                    ".parquet", ".pq", ".feather", ".xml", ".html", ".htm", ".sqlite", ".sqlite3", ".db"}
TEXT_EXTENSIONS = {".txt", ".md", ".log", ".text", ".rtf", ".yaml", ".yml", ".ini", ".cfg"}

# ---------- Entities found in free text ----------

ENTITY_PATTERNS = {
    "email":  r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "url":    r"https?://[^\s<>\"')\]]+|www\.[^\s<>\"')\]]+",
    "phone":  r"(?<![\w.])(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?![\w])",
    "money":  r"[$€£]\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|m|bn|million|billion))?|\b\d[\d,]*(?:\.\d+)?\s?(?:USD|EUR|GBP|dollars)\b",
    "date":   r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.? \d{1,2}(?:st|nd|rd|th)?(?:,? \d{4})?\b",
    "time":   r"\b\d{1,2}:\d{2}(?::\d{2})?\s?(?:[AaPp]\.?[Mm]\.?)?",
    "ip":     r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "coordinates": r"-?\d{1,2}\.\d{3,},\s*-?\d{1,3}\.\d{3,}",
    "plate":  r"\b(?:plate|tag|license)[:#\s]+([A-Z0-9-]{4,8})\b",
}
# Two or more capitalized words in a row: 'Maria Lopez', 'Harlow Books'. Skips sentence starters.
NAME_PATTERN = r"\b([A-Z][a-z]+(?:\s+(?:[A-Z][a-z]+|[A-Z]\.))+)\b"
NOT_NAMES = {"The", "This", "That", "There", "When", "Then", "And", "But", "Page", "Line", "Monday", "Tuesday",
             "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February", "March", "April",
             "June", "July", "August", "September", "October", "November", "December",
             # words that start a sentence before a name: 'Called Maria Lopez', 'Dear John Smith'
             "Called", "Call", "Met", "Saw", "Spoke", "Told", "Asked", "Contacted", "Interviewed", "Emailed", "Texted",
             "Dear", "Hi", "Hello", "Thanks", "From", "To", "Subject", "Per", "With", "Contact", "Witness", "Saw",
             "On", "In", "At", "By", "After", "Before", "Around", "About", "Last", "Next", "Since", "Until", "Mr", "Mrs", "Ms", "Dr"}
WHEN_WORDS = {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday", "January", "February",
              "March", "April", "May", "June", "July", "August", "September", "October", "November", "December",
              "Today", "Tonight", "Yesterday", "Tomorrow", "Morning", "Evening", "Night", "Noon"}


def find_entities(text):
    """Every entity in one piece of text, as [(kind, value)]."""
    found = []
    taken = []
    text = text or ""
    for kind, pattern in ENTITY_PATTERNS.items():
        for m in re.finditer(pattern, text, flags=re.IGNORECASE if kind == "plate" else 0):
            span = m.span(1) if m.groups() else m.span()
            if any(a < span[1] and span[0] < b for a, b in taken):
                continue   # a phone number inside a URL is part of the URL
            taken.append(span)
            found.append((kind, text[span[0]:span[1]].strip().rstrip(".,;")))
    for m in re.finditer(NAME_PATTERN, text):
        words = m.group(1).split()
        while words and words[0] in NOT_NAMES:
            words = words[1:]
        if any(w in WHEN_WORDS for w in words):
            continue   # 'Friday Evening', 'On Saturday' are times, not names
        if len(words) >= 2 and not any(a < m.end() and m.start() < b for a, b in taken):
            found.append(("name", " ".join(words)))
    return found


def is_text(series):
    """Text columns: plain Python objects, or pandas' own string type (the default from pandas 3 on)."""
    return series.dtype == object or isinstance(series.dtype, pd.StringDtype)


def entities_table(frame, source):
    """One row per entity found in any text column of a table."""
    rows = []
    text_columns = [c for c in frame.columns if is_text(frame[c])]
    for index, row in frame[text_columns].iterrows():
        for column in text_columns:
            value = row[column]
            if isinstance(value, str) and len(value) > 3:
                for kind, found in find_entities(value):
                    rows.append({"source": source, "row": index + 1, "column": column, "kind": kind, "value": found})
    return pd.DataFrame(rows, columns=["source", "row", "column", "kind", "value"])


# ---------- Cleaning a table once it is read ----------

def tidy(frame):
    """Clean column names, drop empty rows/columns, and give each column its real type."""
    frame = frame.copy()
    names, seen = [], {}
    for i, c in enumerate(frame.columns):
        name = re.sub(r"\s+", " ", str(c)).strip() or f"column_{i + 1}"
        if name.lower().startswith("unnamed:"):
            name = f"column_{i + 1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
        names.append(name)
    frame.columns = names
    frame = frame.dropna(how="all").dropna(axis=1, how="all")
    frame = frame.head(MAX_ROWS).reset_index(drop=True)
    return infer_types(frame)


def day_comes_first(text):
    """
    Whether a column's slash dates are written day first (08/01/2025 = 8 January, as in the UK) or month
    first (the US). Decided by the whole column: if any first part is over 12 it must be a day; if any second
    part is over 12 it must be a month. Ambiguous columns stay month first.
    """
    parts = text.str.extract(r"^\s*(\d{1,2})[/.-](\d{1,2})[/.-]\d{2,4}")
    parts = parts.dropna().astype(int)
    if parts.empty:
        return False
    return bool((parts[0] > 12).any() and not (parts[1] > 12).any())


def infer_types(frame):
    """Text columns that are really numbers, dates or yes/no become those types."""
    frame = frame.copy()
    for c in frame.columns:
        column = frame[c]
        if not is_text(column):
            continue
        # Nested values (lists, dicts) from JSON are kept as text so they can be shown and searched.
        if column.map(lambda v: isinstance(v, (list, dict))).any():
            frame[c] = column.map(lambda v: json.dumps(v) if isinstance(v, (list, dict)) else v)
            continue
        text = column.dropna().astype(str).str.strip()
        text = text[text != ""]
        if text.empty:
            continue
        cleaned = text.str.replace(r"^[$€£]|,|%$", "", regex=True)
        numbers = pd.to_numeric(cleaned, errors="coerce")
        if numbers.notna().mean() >= 0.95:
            frame[c] = pd.to_numeric(column.astype(str).str.strip().str.replace(r"^[$€£]|,|%$", "", regex=True),
                                     errors="coerce")
            continue
        lower = text.str.lower()
        if lower.isin({"true", "false", "yes", "no", "y", "n"}).all() and lower.nunique() <= 2:
            frame[c] = column.map(lambda v: None if pd.isna(v) or str(v).strip() == "" else
                                  str(v).strip().lower() in ("true", "yes", "y"))
            continue
        looks_like_date = text.str.contains(r"\d{4}|\d{1,2}/\d{1,2}|[A-Za-z]{3} \d{1,2}", regex=True).mean() >= 0.9
        if looks_like_date and text.str.len().max() <= 40:
            dayfirst = day_comes_first(text)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)     # pandas notes when it falls back to dateutil
                # a sample first: columns like 'WO-0001234' look date-ish but aren't, and parsing a whole
                # column value by value just to reject it is the slowest thing intake can do
                sample = text.iloc[:: max(1, len(text) // 500)]
                if pd.to_datetime(sample, errors="coerce", format="mixed", dayfirst=dayfirst).notna().mean() < 0.9:
                    continue
                # fast path: one format for the whole column, worked out once (vectorised);
                # slow path: each value on its own, for columns that mix formats
                fmt = None
                dates = pd.to_datetime(text, errors="coerce", dayfirst=dayfirst)
                if dates.notna().mean() < 0.9:
                    fmt = "mixed"
                    dates = pd.to_datetime(text, errors="coerce", format=fmt, dayfirst=dayfirst)
                if dates.notna().mean() >= 0.9:
                    frame[c] = pd.to_datetime(column, errors="coerce", format=fmt, dayfirst=dayfirst)
    return frame


# ---------- Reading ----------

def sniff_delimiter(sample):
    try:
        return csv.Sniffer().sniff(sample, delimiters=",\t;|").delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in ",\t;|"}
        return max(counts, key=counts.get)


def skip_banner(text):
    """Drop blank lines and '[BANNER]' lines at the top of a text table."""
    lines = text.splitlines()
    start = 0
    while start < len(lines) and (not lines[start].strip() or lines[start].lstrip().startswith(("[", "#"))):
        start += 1
    return "\n".join(lines[start:])


def read_delimited(text):
    text = skip_banner(text)
    sep = sniff_delimiter(text[:20000])
    return pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False, na_values=[""],
                       on_bad_lines="skip", engine="python")


def looks_tabular(text):
    """True when most lines split into the same number (2+) of fields."""
    lines = [l for l in skip_banner(text).splitlines()[:50] if l.strip()]
    if len(lines) < 2:
        return False
    sep = sniff_delimiter("\n".join(lines))
    widths = [len(next(csv.reader([l], delimiter=sep))) for l in lines]
    common = max(set(widths), key=widths.count)
    return common >= 2 and widths.count(common) / len(widths) >= 0.8


def records_frame(items, name="value"):
    """A JSON list as a table: its records flattened ('home.city'), skipping stray non-record items."""
    records = [i for i in items if isinstance(i, dict)]
    if records and len(records) >= len(items) / 2:
        return pd.json_normalize(records)
    return pd.DataFrame({name: [json.dumps(i) if isinstance(i, (dict, list)) else i for i in items]})


def read_json_text(text):
    """A list of records, an object holding lists, one record, or JSON Lines."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {"": records_frame([json.loads(line) for line in text.splitlines() if line.strip()])}
    if isinstance(data, list):
        return {"": records_frame(data)}
    if isinstance(data, dict):
        lists = {k: v for k, v in data.items() if isinstance(v, list) and v}
        if lists:
            return {k: records_frame(v, k) for k, v in lists.items()}
        return {"": pd.json_normalize(data)}
    return {"": pd.DataFrame({"value": [data]})}


def lines_frame(lines):
    """[(page, line, text)] -> a document table, without blank lines."""
    frame = pd.DataFrame(lines, columns=["page", "line", "text"])
    frame = frame[frame["text"].astype(str).str.strip() != ""].reset_index(drop=True)
    if frame["page"].isna().all():
        frame = frame.drop(columns=["page"])
    return frame


def read_pdf(data):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    lines = []
    for page_number, page in enumerate(reader.pages, start=1):
        for line_number, text in enumerate((page.extract_text() or "").splitlines(), start=1):
            lines.append((page_number, line_number, text.strip()))
    return lines


def read_sqlite(data):
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        connection = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        names = [r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")]
        tables = {n: pd.read_sql_query(f'SELECT * FROM "{n.replace(chr(34), "")}" LIMIT {MAX_ROWS}', connection)
                  for n in names}
        connection.close()
        return tables
    finally:
        os.unlink(path)


def result(stem, label, frame, kind, source, note=""):
    """One dataset read from a file. Tables are tidied and typed; documents keep their lines as they are."""
    frame = tidy(frame) if kind == "table" else frame.reset_index(drop=True)
    dataset = stem if not label else stem + "." + (re.sub(r"[^\w-]+", "_", str(label)).strip("_") or "part")
    return {"name": dataset, "frame": frame, "kind": kind, "source": source,
            "note": note or f"{len(frame):,} rows × {len(frame.columns)} columns"}


def read_any(name, data):
    """
    Reads one file. Returns a list of results:
    {"name": dataset name, "frame": DataFrame, "kind": "table" | "document" | "entities" | "file",
     "source": file name, "note": what happened}
    """
    base, ext = os.path.splitext(name)
    ext = ext.lower()
    stem = re.sub(r"[^\w-]+", "_", os.path.basename(base)).strip("_") or "data"
    out = []

    def add(label, frame, kind="table", note=""):
        out.append(result(stem, label, frame, kind, name, note))

    def add_document(lines, note):
        frame = lines_frame(lines)
        add("", frame, "document", note or f"{len(frame):,} lines of text")
        found = entities_table(frame[["text"]], name)
        if not found.empty:
            add("entities", found, "entities", f"{len(found):,} entities found in the text")

    if not data:
        out.append({"name": stem, "frame": pd.DataFrame(), "kind": "file", "source": name, "note": "empty file"})
        return out
    try:
        if ext in (".xlsx", ".xlsm", ".xls"):
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, dtype=object)
            for sheet, frame in sheets.items():
                if not frame.dropna(how="all").empty:
                    add(sheet if len(sheets) > 1 else "", frame)
        elif ext in (".parquet", ".pq"):
            add("", pd.read_parquet(io.BytesIO(data)))
        elif ext == ".feather":
            add("", pd.read_feather(io.BytesIO(data)))
        elif ext in (".sqlite", ".sqlite3", ".db") or data[:16] == b"SQLite format 3\x00":
            for table_name, frame in read_sqlite(data).items():
                add(table_name, frame)
        elif ext == ".pdf" or data[:5] == b"%PDF-":
            lines = read_pdf(data)
            if not any(t for _, _, t in lines):
                out.append({"name": stem, "frame": pd.DataFrame(), "kind": "file", "source": name,
                            "note": "scanned PDF: no text inside (needs OCR)"})
            else:
                add_document(lines, f"{len({p for p, _, _ in lines})} page(s), {len(lines):,} lines")
        elif b"\x00" in data[:4096]:
            out.append({"name": stem, "kind": "file", "source": name, "note": "binary file: kept as a record",
                        "frame": pd.DataFrame([{"file": name, "type": ext.lstrip(".") or "unknown",
                                                "bytes": len(data)}])})
        else:
            out.extend(read_text(name, data.decode("utf-8", errors="replace"), ext))
    except Exception as error:   # one broken file never stops the rest
        out.append({"name": stem, "frame": pd.DataFrame(), "kind": "file", "source": name,
                    "note": f"could not be read ({type(error).__name__}: {str(error)[:120]})"})
    return out


def read_text(name, text, ext=""):
    """Text that may be JSON, XML, HTML, a delimited table or plain prose."""
    base = os.path.splitext(os.path.basename(name))[0]
    stem = re.sub(r"[^\w-]+", "_", base).strip("_") or "pasted"
    results = []
    stripped = text.lstrip()

    def add(label, frame, kind="table", note=""):
        results.append(result(stem, label, frame, kind, name, note))

    if ext in (".json", ".jsonl", ".ndjson") or stripped[:1] in ("[", "{"):
        try:
            for label, frame in read_json_text(text).items():
                add(label, frame)
            return results
        except (json.JSONDecodeError, ValueError):
            if ext in (".json", ".jsonl", ".ndjson"):
                raise
    if ext in (".html", ".htm") or stripped[:100].lower().startswith(("<!doctype html", "<html", "<table")):
        frames = pd.read_html(io.StringIO(text))
        for i, frame in enumerate(frames):
            add(f"table{i + 1}" if len(frames) > 1 else "", frame)
        return results
    if ext == ".xml" or stripped.startswith("<?xml"):
        add("", pd.read_xml(io.StringIO(text)))
        return results
    if ext in (".csv", ".tsv", ".tab", ".psv") or (ext not in TEXT_EXTENSIONS and looks_tabular(text)) \
            or (ext in (".txt", "") and looks_tabular(text)):
        add("", read_delimited(text))
        return results
    lines = [(None, n, t.strip()) for n, t in enumerate(text.splitlines(), start=1)]
    frame = lines_frame(lines)
    add("", frame, "document", f"{len(frame):,} lines of text")
    found = entities_table(frame[["text"]], name)
    if not found.empty:
        add("entities", found, "entities", f"{len(found):,} entities found in the text")
    return results


def unique_name(name, taken):
    """'sales' -> 'sales (2)' when 'sales' already exists."""
    if name not in taken:
        return name
    n = 2
    while f"{name} ({n})" in taken:
        n += 1
    return f"{name} ({n})"
