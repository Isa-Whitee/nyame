"""
The web: everything a visitor has imported, as ONE connected picture.

- Records: every row of every table and every line of every document that says something.
- Things: the people, places, cars, IDs, emails, phone numbers... that records mention.
  The same thing written in different files ('Marcus Bell', 'marcus bell (own statement)') becomes ONE thing,
  so it links the files together.
- Every record gets a time if it has one (a timestamp column, or a date or time written in the text),
  so any connection can be told in the order it happened.
- The main topic is what the files are about. When case.py can tell (a homicide, a disappearance, an
  equipment failure) it is the case itself, linked to its subject and to the lines that decided it;
  otherwise it is the thing that reaches the most files.
- Equipment written different ways ('Pump 101 A', 'P101A_VIB_HI') becomes one thing through fuzzy.py.

The page draws this as a nebula and tells the story of any connection; this module only builds the data.
"""
import re
from collections import Counter, defaultdict, deque
from datetime import datetime

import pandas as pd

from explore import discover_links, tables_from_frames
from fuzzy import canonical_tag, find_tags
from intake import ENTITY_PATTERNS, find_entities
from normalize import parse_time

SKIP_ENTITY_KINDS = {"date", "time"}     # times are kept on records, not as things
MAX_RECORDS = 2500
DATE_RE = re.compile(ENTITY_PATTERNS["date"])
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\s?(?:[AaPp]\.?[Mm]\.?)?|\b\d{1,2}\s?(?:am|pm|AM|PM)\b")
TIME_WORDS = ("time", "date", "when", "timestamp", "datetime", "start", "end")


def norm(value):
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def useful_thing(value):
    """Short codes ('1', 'y') and bare numbers make false links; real names, places and IDs don't."""
    v = norm(value)
    if len(v) < 3 or v in {"nan", "none", "null", "n/a", "unknown", "yes", "no", "true", "false"}:
        return False
    return not re.fullmatch(r"[\d.,\-\s]{1,6}", v)


# ---------- time ----------

def full_dates(text):
    """Every real calendar date written in the text."""
    found = []
    for m in DATE_RE.finditer(text or ""):
        when = pd.to_datetime(m.group(0), errors="coerce", format="mixed")
        if not pd.isna(when) and when.year > 1900:
            found.append(when.to_pydatetime())
    return found


def reference_date(texts):
    """The day the data is mostly about, so a bare '9:05 PM' can be placed on a calendar."""
    days = Counter(d.date() for t in texts for d in full_dates(t))
    if not days:
        return None
    return datetime.combine(days.most_common(1)[0][0], datetime.min.time())


def evening_share(texts):
    """Of the times written with am/pm, the share that are pm. Used to read a bare '8:30'."""
    pm = sum(len(re.findall(r"\d\s?(?:pm|p\.m\.)", t, re.I)) for t in texts)
    am = sum(len(re.findall(r"\d\s?(?:am|a\.m\.)", t, re.I)) for t in texts)
    return pm / (pm + am) if pm + am else 0.0


def when_of(values, ref, evening=0.0):
    """
    The time a record happened, from its values (most time-like first).
    Returns (datetime or None, exact): exact is False when only a time of day was written.
    """
    for value in values:
        if isinstance(value, (pd.Timestamp, datetime)) and not pd.isna(value):
            return pd.Timestamp(value).to_pydatetime(), True
        text = str(value or "")
        if not text.strip():
            continue
        dates = full_dates(text)
        times = TIME_RE.findall(text)
        if dates:
            day = dates[0]
            if times and day.hour == 0 and day.minute == 0:
                moment, _ = parse_time(times[0], day)
                if moment:
                    return moment.replace(year=day.year, month=day.month, day=day.day), True
            return day, True
        if times and ref is not None:
            moment, _ = parse_time(times[0], ref)
            if moment:
                bare = not re.search(r"[ap]\.?m", times[0], re.I)
                if bare and evening >= 0.5 and 5 <= moment.hour <= 11:
                    moment = moment.replace(hour=moment.hour + 12)   # '8:30' in a day of pm times is 8:30 pm
                return moment, False
    return None, False


def holds_times(column):
    """True when most values in a column are dates or times ('Completed: 29/05/2025 11:07'), whatever its name."""
    if pd.api.types.is_datetime64_any_dtype(column):
        return True
    sample = [str(v) for v in column.dropna().head(50) if str(v).strip()]
    if not sample:
        return False
    timely = sum(1 for v in sample if DATE_RE.search(v) or TIME_RE.fullmatch(v.strip()))
    return timely >= 0.8 * len(sample)


def when_label(moment, exact):
    if moment is None:
        return ""
    if moment.hour == 0 and moment.minute == 0 and exact:
        return f"{moment:%a %b %d, %Y}"
    return f"{moment:%a %b %d, %Y · %I:%M %p}".replace(" 0", " ") + ("" if exact else " (day assumed)")


# ---------- building ----------

class Web:
    def __init__(self, tags=False):
        self.nodes = {}
        self.edges = []
        self._seen_edges = set()
        self.tags = tags            # equipment data: read references as canonical tags

    def thing(self, value, kind):
        tag = canonical_tag(value) if self.tags else None
        if tag:
            value, kind = tag, "equipment"
        key = "thing:" + norm(value)
        if key not in self.nodes:
            self.nodes[key] = {"id": key, "label": str(value).strip(), "kind": "thing", "group": kind,
                               "details": f"{kind}: {str(value).strip()}", "when": "", "when_label": "",
                               "source": "", "text": ""}
        return key

    def record(self, rid, group, label, details, text, source, moment, exact):
        self.nodes[rid] = {"id": rid, "label": label, "kind": "record", "group": group, "details": details,
                           "text": text, "source": source, "when": moment.isoformat() if moment else "",
                           "when_label": when_label(moment, exact)}
        return rid

    def link(self, a, b, label, evidence):
        if a == b or (a, b, label) in self._seen_edges:
            return
        self._seen_edges.add((a, b, label))
        self.edges.append({"from": a, "to": b, "label": label, "evidence": evidence})


def build_web(datasets, case=None):
    """
    datasets: {name: {"frame": DataFrame, "kind": "table" | "document" | "entities" | "file", ...}}
    case: what case.read_case() made of them, to put at the centre (optional)
    """
    web = Web(tags=bool(case and case.get("kind") == "equipment failure"))
    tables = {n: d["frame"] for n, d in datasets.items() if d["kind"] == "table" and not d["frame"].empty}
    documents = {n: d["frame"] for n, d in datasets.items() if d["kind"] == "document" and not d["frame"].empty}

    # Share the visualization budget fairly. Preserve small files before splitting the rest.
    left = MAX_RECORDS
    sizes = {}
    inputs = {**tables, **documents}
    for i, name in enumerate(sorted(inputs, key=lambda n: len(inputs[n]))):
        sizes[name] = min(len(inputs[name]), (left + len(inputs)-i-1)//(len(inputs)-i))
        left -= sizes[name]
    web.total_rows = sum(map(len, inputs.values()))
    tables = {n:f.head(sizes[n]) for n,f in tables.items() if sizes[n]}
    documents = {n:f.head(sizes[n]) for n,f in documents.items() if sizes[n]}
    all_text = []
    for frame in list(tables.values()) + list(documents.values()):
        all_text += [" ".join(str(v) for v in row) for row in frame.head(3000).itertuples(index=False)]
    ref = reference_date(all_text)
    evening = evening_share(all_text)

    # Tables: rows become records; columns that hold shared things become things.
    profiled = tables_from_frames(tables)
    kinds, _ = discover_links(profiled)
    for t in profiled:
        frame = tables[t["name"]]
        time_cols = [c for c in t["columns"] if t["profile"][c] in ("date", "time", "time (number)")
                     or any(w == c.lower().strip() or c.lower().startswith(w) for w in TIME_WORDS)
                     or holds_times(frame[c])]
        text_cols = [c for c in t["columns"] if t["profile"][c] == "text"]
        for (line, row), raw in zip(t["rows"], frame.itertuples(index=False)):
            raw_values = dict(zip(t["columns"], raw))
            moment, exact = when_of([raw_values.get(c) for c in time_cols], ref, evening)
            # time columns are kept as the record's time, never as things: every timestamp is different,
            # so as things they only add thousands of one-off dots
            things = [(c, row[c]) for c in t["columns"]
                      if (t["name"], c) in kinds and c not in time_cols and useful_thing(row.get(c))]
            label = " · ".join(v for _, v in things[:2]) or f"row {line}"
            details = "\n".join(f"{c}: {row.get(c, '')}" for c in t["columns"] if row.get(c, "") != "")
            text = "; ".join(f"{c}: {row[c]}" for c in t["columns"] if row.get(c) and c not in time_cols)
            rid = web.record(f"rec:{t['name']}:{line}", t["name"], label, details, text,
                             f"{t['name']} · row {line}", moment, exact)
            for column, value in things:
                web.link(rid, web.thing(value, kinds[(t["name"], column)]), column, f"{t['name']} · row {line}")
            if web.tags:
                for column in t["columns"]:
                    for tag in find_tags(row.get(column, "")):
                        web.link(rid, web.thing(tag, "equipment"), column, f"{t['name']} · row {line}")
            for column in text_cols:
                for kind, value in find_entities(row.get(column, "")):
                    if kind not in SKIP_ENTITY_KINDS and useful_thing(value):
                        web.link(rid, web.thing(value, kind), f"{column} mentions", f"{t['name']} · row {line}")

    # Documents: every line that names something, or says when, becomes a record.
    for name, frame in documents.items():
        for i, line in enumerate(frame.to_dict("records")):
            text = str(line.get("text", "")).strip()
            if not text:
                continue
            found = [(k, v) for k, v in find_entities(text) if k not in SKIP_ENTITY_KINDS and useful_thing(v)]
            moment, exact = when_of([text], ref, evening)
            where = f"{name} · " + (f"page {line['page']}, " if line.get("page") else "") + f"line {line.get('line', i + 1)}"
            rid = web.record(f"rec:{name}:{i}", name, text[:60] + ("…" if len(text) > 60 else ""), text, text,
                             where, moment, exact)
            for kind, value in found:
                web.link(rid, web.thing(value, kind), "mentions", where)
            if web.tags:
                for tag in find_tags(text):
                    web.link(rid, web.thing(tag, "equipment"), "mentions", where)

    # The same thing written another way: 'marcus bell (own statement)' and 'harlow books back door'
    # contain 'marcus bell' and 'harlow books'. Records that mention a known name in lowercase count too.
    # Both checks look names up by their words (an index), so they stay fast with thousands of names.
    names = {norm(n["label"]): k for k, n in web.nodes.items()
             if n["kind"] == "thing" and (" " in n["label"].strip() or len(n["label"]) >= 6) and len(n["label"]) <= 40}
    by_word = defaultdict(list)
    longest = 1
    for name in names:
        words = re.findall(r"[a-z0-9]+", name)
        if words:
            by_word[words[0]].append((name, words))
            longest = max(longest, len(words))
    def names_in(text):
        """Every known name that appears in text as whole words (one dictionary lookup per word)."""
        words = re.findall(r"[a-z0-9]+", text)
        found = set()
        for i, word in enumerate(words):
            for name, name_words in by_word.get(word, ()):
                if words[i:i + len(name_words)] == name_words:
                    found.add(name)
        return found
    for key, node in list(web.nodes.items()):
        if node["kind"] == "thing":
            # every shorter known name inside this one: 'harlow books back door' is part of 'harlow books'
            haystack = norm(node["label"])
            for name in names_in(haystack):
                target = names[name]
                if target != key and len(name) < len(haystack):
                    web.link(key, target, "part of / same as", node["label"])
        else:
            for name in names_in(norm(node["text"])):
                if names[name] != key:
                    web.link(key, names[name], "mentions", node["source"])

    # Things that only one record mentions, in a big web, are noise: keep them only if the web is small.
    degree = Counter()
    for e in web.edges:
        degree[e["from"]] += 1
        degree[e["to"]] += 1
    if len(web.nodes) > 1500:
        drop = {k for k, n in web.nodes.items() if n["kind"] == "thing" and degree[k] < 2}
        web.nodes = {k: v for k, v in web.nodes.items() if k not in drop}
        web.edges = [e for e in web.edges if e["from"] in web.nodes and e["to"] in web.nodes]
    if case and case.get("kind"):
        add_case(web, case)
    return web


CASE_ID = "case:main"
SUBJECT_ROLE = {"homicide": "victim", "missing person": "missing person", "assault": "victim",
                "fraud": "involves", "robbery / theft": "target", "bombing / attack": "target",
                "equipment failure": "asset"}


def add_case(web, case):
    """The case itself, as the centre: linked to its subject and to the lines that show what happened."""
    why = "\n".join(f"{source}: \"{phrase}\"" for phrase, _, source in case["evidence"])
    web.nodes[CASE_ID] = {"id": CASE_ID, "label": case["title"], "kind": "case", "group": "the case",
                          "details": f"kind: {case['kind']}\nconfidence: {case['confidence']:.0%}\n" + why,
                          "text": case["title"], "source": "read from your files", "when": "", "when_label": "",
                          "case_kind": case["kind"]}
    subject = case.get("subject")
    if subject:
        key = "thing:" + norm(canonical_tag(subject) or subject) if web.tags else "thing:" + norm(subject)
        if key not in web.nodes:
            # the subject may be written inside a longer thing ('elena voss (fictional)'): take the shortest match
            matches = [k for k, n in web.nodes.items() if n["kind"] == "thing" and norm(subject) in norm(n["label"])]
            key = min(matches, key=lambda k: len(web.nodes[k]["label"])) if matches else web.thing(subject, "name")
        web.link(CASE_ID, key, SUBJECT_ROLE.get(case["kind"], "about"), "case reading")
    by_source = {n["source"]: k for k, n in web.nodes.items() if n["kind"] == "record"}
    for phrase, _, source in case["evidence"]:
        if source in by_source:
            web.link(CASE_ID, by_source[source], f"evidence: \"{phrase}\"", source)


def topic_candidates(web, limit=25):
    """Things ranked by how many different files (and records) they reach. The first is the main topic."""
    files = defaultdict(set)
    degree = Counter()
    for e in web.edges:
        for a, b in ((e["from"], e["to"]), (e["to"], e["from"])):
            if web.nodes[a]["kind"] == "thing" and web.nodes[b]["kind"] == "record":
                files[a].add(web.nodes[b]["group"])
                degree[a] += 1
    def score(key):
        group = web.nodes[key]["group"].lower()
        people = ("name", "person", "victim", "suspect", "subject", "customer", "employee", "owner", "company",
                  "organization", "vendor", "account", "user", "patient", "client")
        attributes = ("outfit", "clothing", "color", "colour", "status", "type", "category", "credibility", "rating")
        boost = 2.0 if any(p in group for p in people) else (0.4 if any(a in group for a in attributes) else 1.0)
        return (len(files[key]) * 10 + min(degree[key], 30)) * boost
    ranked = sorted(files, key=score, reverse=True)
    if CASE_ID in web.nodes:
        ranked = [CASE_ID] + [k for k in ranked if k != CASE_ID]
    return ranked[:limit]


def distances(web, start):
    """How many links every node is from the main topic (BFS)."""
    adj = defaultdict(list)
    for e in web.edges:
        adj[e["from"]].append(e["to"])
        adj[e["to"]].append(e["from"])
    dist = {start: 0}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for other in adj[node]:
            if other not in dist:
                dist[other] = dist[node] + 1
                queue.append(other)
    return dist


def connection_story(web, topic, target):
    """
    How target connects to topic: the shortest chain of links, and every record along it, oldest first.
    The page tells the same story in the browser; this is the testable version.
    """
    adj = defaultdict(list)
    for e in web.edges:
        adj[e["from"]].append((e["to"], e))
        adj[e["to"]].append((e["from"], e))
    parent = {topic: None}
    queue = deque([topic])
    while queue and target not in parent:
        node = queue.popleft()
        for other, edge in adj[node]:
            if other not in parent:
                parent[other] = (node, edge)
                queue.append(other)
    if target not in parent:
        return {"path": [], "steps": [], "events": []}
    path, steps, node = [target], [], target
    while parent[node]:
        node, edge = parent[node]
        path.append(node)
        steps.append(edge)
    path.reverse()
    steps.reverse()
    records = {n for n in path if web.nodes[n]["kind"] == "record"}
    records |= {o for o, _ in adj[target] if web.nodes[o]["kind"] == "record"}
    events = sorted((web.nodes[r] for r in records), key=lambda n: (n["when"] == "", n["when"]))
    return {"path": path, "steps": steps, "events": events}
