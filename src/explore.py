"""
The general engine: works on ANY tables, not just cases.
1. Profile every column (time, date, number, days, thing, text).
2. Discover which columns in different files hold the same kind of thing, and link them.
3. Build a graph of rows and the things they share.
4. Find rows that overlap in time while sharing a thing (a room, a person, a car...).
"""
import re
from datetime import datetime
from itertools import combinations

from detect import inventory
from graph import CaseGraph
from normalize import load_rows, parse_date

PALETTE = ["#4f9cf9", "#f4b942", "#2ec4b6", "#b48ead", "#f78c40", "#e76f51", "#90be6d", "#f15bb5", "#00bbf9"]
THING_HINTS = ("id", "code", "name", "room", "instructor", "teacher", "professor", "course", "class",
               "building", "person", "owner", "team", "location", "place", "category", "type",
               "status", "dept", "department", "project", "vehicle", "plate", "customer", "vendor")
START_HINTS = ("start", "begin", "from", "starts", "time in", "dep", "depart", "leave", "pickup")
END_HINTS = ("end", "finish", "until", "to", "ends", "time out", "arr", "arrive", "land", "dropoff")
# Kinds of things that usually can't be in two places at once. The dashboard lets you change this.
EXCLUSIVE_HINTS = ("room", "instructor", "teacher", "professor", "employee", "staff", "person", "driver",
                   "vehicle", "plate", "machine", "device", "court", "field", "station id", "worker",
                   "tail", "aircraft", "gate", "truck", "bus")
DAY_LETTERS = {"mon": "M", "tue": "T", "tues": "T", "wed": "W", "thu": "R", "thur": "R", "thurs": "R",
               "fri": "F", "sat": "S", "sun": "U", "th": "R", "tu": "T"}
DAY_ORDER = ["M", "T", "W", "R", "F", "S", "U", "*"]
DAY_NAMES = {"M": "Mon", "T": "Tue", "W": "Wed", "R": "Thu", "F": "Fri", "S": "Sat", "U": "Sun",
             "*": "Same day (no day given)"}


# ---------- Reading values ----------

def clock_minutes(text, digits=False):
    """
    '10:00', '2:30 PM', '14:00', '9am' -> minutes after midnight. None if it isn't a clock time.
    With digits=True, also reads times stored as numbers: '517' -> 5:17, '2359' -> 23:59.
    """
    raw = (text or "").strip()
    if digits and re.fullmatch(r"\d{1,4}", raw):
        hour, minute = divmod(int(raw), 100)
        if hour == 24 and minute == 0:
            hour = 0
        return hour * 60 + minute if hour <= 23 and minute <= 59 else None
    match = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm|a|p)?\s*", raw.lower())
    if not match or (match.group(2) is None and match.group(3) is None):
        return None
    hour, minute, am_pm = int(match.group(1)), int(match.group(2) or 0), match.group(3)
    if am_pm and am_pm.startswith("p") and hour < 12:
        hour += 12
    if am_pm and am_pm.startswith("a") and hour == 12:
        hour = 0
    if not am_pm and 1 <= hour <= 7:
        hour += 12   # Assumption: a class at '2:00' with no am/pm means 2 pm.
    if hour > 23 or minute > 59:
        return None
    return hour * 60 + minute


def day_letter(word):
    """'Saturday', 'sat', 'Thu', 'th' -> one day letter, or None."""
    word = word.lower()
    for length in (4, 3, 2):
        if word[:length] in DAY_LETTERS and (len(word) <= 5 or word.endswith("day") or word.endswith("days")):
            return DAY_LETTERS[word[:length]]
    return None


def parse_days(text):
    """'MWF', 'TR', 'TTh', 'Sat', 'Mon/Wed', 'Tuesday, Thursday' -> {'M','W','F'}. Empty set if not days."""
    raw = (text or "").strip()
    if not raw:
        return set()
    words = re.findall(r"[A-Za-z]+", raw)
    named = [day_letter(w) for w in words]
    if named and all(named):
        return set(named)
    if len(words) == 1 and len(raw) <= 7:
        letters = raw.replace("Th", "R").replace("Tu", "T").upper()
        if set(letters) <= set(DAY_ORDER):
            return set(letters)
    return set()


def is_number(text):
    try:
        float(text.replace(",", ""))
        return True
    except ValueError:
        return False


def profile_column(name, values):
    """Decides what a column holds by looking at its values (and, a little, its name)."""
    filled = [v.strip() for v in values if v and v.strip()]
    if not filled:
        return "empty"

    def share(test):
        return sum(1 for v in filled if test(v)) / len(filled)

    lower = name.strip().lower()
    if share(lambda v: bool(parse_days(v))) >= 0.8 and ("day" in lower or share(lambda v: v[0].isupper()) >= 0.8):
        return "days"
    if share(lambda v: clock_minutes(v) is not None) >= 0.8:
        return "time"
    if "time" in lower and share(lambda v: clock_minutes(v, digits=True) is not None) >= 0.95:
        return "time (number)"
    if share(lambda v: parse_date(v, datetime(2000, 1, 1)) is not None and bool(re.search(r"\d{4}", v))) >= 0.8:
        return "date"
    if share(is_number) >= 0.9:
        return "number"
    average_length = sum(len(v) for v in filled) / len(filled)
    repeats = len(set(v.lower() for v in filled)) < len(filled)
    if not repeats and average_length <= 12 and share(lambda v: " " not in v) >= 0.9 and len(filled) >= 3:
        return "key"
    hinted = any(hint == lower or lower.endswith(" " + hint) or lower.startswith(hint) for hint in THING_HINTS)
    if average_length <= 40 and (repeats or hinted):
        return "thing"
    # One short label per row ("Diversified Banks", "Health Care") is how lookup tables name things,
    # so it can be joined on like a key. Long sentences stay free text.
    if (not repeats and len(filled) >= 3 and average_length <= 40
            and share(lambda v: len(v.split()) <= 5 and not v.endswith(".")) >= 0.9):
        return "key"
    return "text"


# ---------- Loading and linking ----------

def load_tables(folder):
    """Every table in the folder (CSV, TSV, JSON), with a profile of each column."""
    tables = []
    for f in inventory(folder):
        if f["kind"] not in ("sightings", "tips", "unknown table"):
            continue
        rows, problems = load_rows(f["path"])
        if not rows:
            continue
        columns = []
        for line_number, row in rows:
            for column in row:
                if column not in columns:
                    columns.append(column)
        profile = {c: profile_column(c, [row.get(c, "") for _, row in rows]) for c in columns}
        tables.append({"name": f["name"], "path": f["path"], "rows": rows, "columns": columns,
                       "profile": profile, "problems": problems})
    return tables


def norm(value):
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def discover_links(tables):
    """
    Finds columns in different tables that hold the same things, by comparing their values.
    Returns (kinds, links). kinds maps (table, column) -> a shared kind name, like 'course'.
    """
    linkable = ("thing", "key")
    thing_columns = [(t["name"], c) for t in tables for c in t["columns"] if t["profile"][c] in linkable]
    values = {}
    for t in tables:
        for c in t["columns"]:
            if t["profile"][c] in linkable:
                values[(t["name"], c)] = {norm(row.get(c)) for _, row in t["rows"] if norm(row.get(c))}

    # Union-find: columns that share values end up in the same group.
    parent = {col: col for col in thing_columns}

    def root(col):
        while parent[col] != col:
            col = parent[col]
        return col

    links = []
    for a, b in combinations(thing_columns, 2):
        if a[0] == b[0]:
            continue
        shared = values[a] & values[b]
        smaller = min(len(values[a]), len(values[b])) or 1
        same_name = a[1].strip().lower() == b[1].strip().lower()
        if shared and (len(shared) / smaller >= 0.5 or (same_name and len(shared) / smaller >= 0.2)):
            parent[root(a)] = root(b)
            links.append({"from": f"{a[0]} → {a[1]}", "to": f"{b[0]} → {b[1]}",
                          "shared values": len(shared), "overlap": f"{len(shared) / smaller:.0%}"})

    profile_of = {(t["name"], c): t["profile"][c] for t in tables for c in t["columns"]}
    groups = {}
    for col in thing_columns:
        groups.setdefault(root(col), []).append(col)
    kinds = {}
    used = set()
    for members in groups.values():
        # A key column on its own (linked to nothing) is just a row label, not a shared thing.
        if len(members) == 1 and profile_of[members[0]] == "key":
            continue
        # Name the kind after its key column if it has one ('faa'), else the shortest column name.
        keys = [c for m in members for c in [m[1]] if profile_of[m] == "key"]
        name = (keys[0] if keys else sorted({c for _, c in members}, key=len)[0]).strip().lower()
        if name in used:  # two different 'name' columns: call them 'airlines name' and 'airports name'
            name = f"{members[0][0].rsplit('.', 1)[0]} {name}"
        used.add(name)
        for member in members:
            kinds[member] = name
    return kinds, links


def build_data_graph(tables, kinds):
    """Rows become dots; the things they mention become shapes; shared things join files together."""
    g = CaseGraph()
    kind_list = sorted(set(kinds.values()))
    styles = {"Row": {"color": "#8d99ae", "shape": "dot", "size": 10}}
    for i, kind in enumerate(kind_list):
        styles[kind] = {"color": PALETTE[i % len(PALETTE)], "shape": "diamond" if i % 2 else "hexagon", "size": 20}

    for t in tables:
        thing_cols = [c for c in t["columns"] if (t["name"], c) in kinds]
        for line_number, row in t["rows"]:
            label_parts = [row.get(c, "") for c in thing_cols[:2]] or [str(line_number)]
            details = "\n".join(f"{c}: {row.get(c, '')}" for c in t["columns"])
            record = g.add_node(f"row:{t['name']}:{line_number}", " · ".join(label_parts), "Row",
                                f"{t['name']}, line {line_number}\n{details}")
            for c in thing_cols:
                value = norm(row.get(c))
                if value:
                    kind = kinds[(t["name"], c)]
                    thing = g.add_node(f"{kind}:{value}", row.get(c).strip(), kind, f"{kind}: {row.get(c).strip()}")
                    g.add_edge(record, thing, c.strip().lower(), f"{t['name']}, line {line_number}")
    return g, styles


# ---------- Time overlaps ----------

def time_columns(t):
    """Finds the start column, end column and days column of a table, if it has them."""
    times = [c for c in t["columns"] if t["profile"][c].startswith("time")]
    # When there are several (scheduled and actual), prefer the one with the fewest blanks.
    filled = {c: sum(1 for _, row in t["rows"] if (row.get(c) or "").strip()) for c in times}
    times.sort(key=lambda c: -filled[c])
    start = next((c for c in times if any(h in c.lower() for h in START_HINTS)), times[0] if times else None)
    end = next((c for c in times if c != start and any(h in c.lower() for h in END_HINTS)),
               next((c for c in times if c != start), None))
    days = next((c for c in t["columns"] if t["profile"][c] == "days"), None)
    return start, end, days


def linked_things(tables, kinds):
    """
    Index used to follow links, like a database join: (kind, value) -> the other things on THE row
    where that value is unique. 'UA' appears once in airlines.json, so UA brings that row's airline name.
    A value that repeats in a table (like 'UA' in the flights file) is never used to look things up.
    """
    index = {}
    for t in tables:
        for c in t["columns"]:
            if (t["name"], c) not in kinds:
                continue
            counts = {}
            for _, row in t["rows"]:
                value = norm(row.get(c))
                counts[value] = counts.get(value, 0) + 1
            for _, row in t["rows"]:
                value = norm(row.get(c))
                if not value or counts[value] != 1:
                    continue
                kind = kinds[(t["name"], c)]
                extra = index.setdefault((kind, value), {})
                for other in t["columns"]:
                    if other != c and (t["name"], other) in kinds and norm(row.get(other)):
                        extra.setdefault(kinds[(t["name"], other)], norm(row.get(other)))
    return index


def schedule_rows(tables, kinds):
    """Every row that has a start and end time, with its days and things (following links one step)."""
    index = linked_things(tables, kinds)
    items = []
    for t in tables:
        start, end, days = time_columns(t)
        if not (start and end):
            continue
        for line_number, row in t["rows"]:
            s = clock_minutes(row.get(start), digits=t["profile"][start] == "time (number)")
            e = clock_minutes(row.get(end), digits=t["profile"][end] == "time (number)")
            if s is None or e is None or e <= s:
                continue
            things = {kinds[(t["name"], c)]: norm(row.get(c)) for c in t["columns"]
                      if (t["name"], c) in kinds and norm(row.get(c))}
            # Follow links: a course in this file brings its instructor from the catalog file.
            for kind, value in list(things.items()):
                for extra_kind, extra_value in index.get((kind, value), {}).items():
                    things.setdefault(extra_kind, extra_value)
            label = " · ".join(row.get(c, "") for c in t["columns"] if (t["name"], c) in kinds) or f"line {line_number}"
            items.append({"table": t["name"], "line": line_number, "start": s, "end": e,
                          "days": parse_days(row.get(days)) if days else {"*"},
                          "things": things, "label": label, "row": row})
    return items


def default_calendars(table_names):
    """Tables that look like one person's calendar: 'my_plan.csv', 'calendar.json'. Whole words only, so not 'planes.csv'."""
    words = ("my", "plan", "calendar", "schedule", "mine")
    return [n for n in table_names if set(re.split(r"[^a-z]+", n.lower())) & set(words)]


def default_exclusive(kind_names):
    """Nyame's first guess at which kinds of things can't be in two places at once."""
    return sorted(k for k in kind_names if any(h in k for h in EXCLUSIVE_HINTS))


def find_overlaps(items, calendars, exclusive):
    """
    Two kinds of clash:
    - two rows overlap in time and share an exclusive thing (same room, same employee): double-booked
    - two rows in a table marked as one calendar (like 'my plan') overlap at all
    """
    clashes = []
    for a, b in combinations(items, 2):
        shared_days = a["days"] & b["days"]
        if not shared_days or not (a["start"] < b["end"] and b["start"] < a["end"]):
            continue
        same_table = a["table"] == b["table"]
        shared = [k for k in a["things"] if k in exclusive and b["things"].get(k) == a["things"][k]]
        # The same item listed in two files (same time, shared values) isn't a clash with itself.
        all_shared = [k for k in a["things"] if b["things"].get(k) == a["things"][k]]
        if not same_table and all_shared and a["start"] == b["start"] and a["end"] == b["end"]:
            continue
        days = "/".join(DAY_NAMES[d] for d in DAY_ORDER if d in shared_days) or "same day"
        when = f"{days} {clock_text(max(a['start'], b['start']))}–{clock_text(min(a['end'], b['end']))}"
        if same_table and a["table"] in calendars:
            clashes.append({"kind": "Calendar overlap", "message": f"{a['label']} and {b['label']} overlap ({when}).",
                            "rows": [a, b]})
        elif shared:
            things = ", ".join(f"same {k} ({a['things'][k]})" for k in shared)
            clashes.append({"kind": "Double-booked", "message": f"{a['label']} and {b['label']}: {things}, {when}.",
                            "rows": [a, b]})
    return clashes


def clock_text(minutes):
    hour, minute = divmod(minutes, 60)
    return f"{(hour - 1) % 12 + 1}:{minute:02d}{'pm' if hour >= 12 else 'am'}"


def build_model_graph(tables, kinds):
    """The shape of the data: each table, each kind of thing, and which columns connect them."""
    g = CaseGraph()
    styles = {"Table": {"color": "#8d99ae", "shape": "box", "size": 18},
              "Kind of thing": {"color": "#4f9cf9", "shape": "hexagon", "size": 22}}
    for t in tables:
        table = g.add_node(f"table:{t['name']}", f"{t['name']}\n{len(t['rows'])} rows", "Table", t["name"])
        for c in t["columns"]:
            if (t["name"], c) in kinds:
                kind = kinds[(t["name"], c)]
                g.add_edge(table, g.add_node(f"kind:{kind}", kind, "Kind of thing", kind), c.strip().lower(), f"{t['name']} → {c}")
    return g, styles


def tables_from_frames(frames):
    """
    The same table structure load_tables() builds, but from datasets already in memory
    ({name: DataFrame}), so any data Nyame has read can be linked, graphed and checked for clashes.
    """
    tables = []
    for name, frame in frames.items():
        if frame is None or frame.empty:
            continue
        frame = frame.head(20000)
        columns = [str(c) for c in frame.columns]
        text = frame.astype(object).where(frame.notna(), "")
        rows = []
        for i, values in enumerate(text.itertuples(index=False), start=1):
            row = {}
            for column, value in zip(columns, values):
                if hasattr(value, "strftime"):
                    value = value.strftime("%Y-%m-%d %H:%M") if (value.hour or value.minute) else value.strftime("%Y-%m-%d")
                elif isinstance(value, float) and value.is_integer():
                    value = str(int(value))
                row[column] = str(value)
            rows.append((i, row))
        profile = {c: profile_column(c, [row.get(c, "") for _, row in rows]) for c in columns}
        tables.append({"name": name, "path": name, "rows": rows, "columns": columns, "profile": profile,
                       "problems": []})
    return tables
