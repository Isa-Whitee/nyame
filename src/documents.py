"""
Layer 5: documents.
Reads any mix of files (PDF, text, CSV, JSON), pulls out the facts in them, and checks whether the
files agree with each other: what adds up, what contradicts, and what only one file says.

Nothing here looks anything up online. Nyame only compares the files it is given.
"""
import os
import re
from difflib import SequenceMatcher

from graph import CaseGraph
from normalize import load_rows
from pdf_text import pdf_lines

TEXT_TYPES = (".txt", ".md", ".text", ".log")
TABLE_TYPES = (".csv", ".tsv", ".json")

# ---------- Reading ----------


def read_lines(path):
    """Every line of a file as {"page", "line", "text"}. Pages only exist for PDFs."""
    name = path.lower()
    lines = []
    if name.endswith(".pdf"):
        number, last_page = 0, None
        for page, text in pdf_lines(path):
            number = number + 1 if page == last_page else 1
            last_page = page
            lines.append({"page": page, "line": number, "text": text})
    elif name.endswith(TABLE_TYPES):
        rows, problems = load_rows(path)
        for line_number, row in rows:
            text = "; ".join(f"{k}: {v}" for k, v in row.items() if k and v)
            lines.append({"page": None, "line": line_number, "text": text})
    else:
        with open(path, "r", errors="replace") as f:
            for number, text in enumerate(f.read().splitlines(), start=1):
                lines.append({"page": None, "line": number, "text": text})
    return lines


def read_document(path, folder):
    """One file, read into lines, with a note about how it went."""
    doc = {"path": path, "name": os.path.relpath(path, folder), "lines": [], "status": "read", "note": ""}
    if os.path.getsize(path) == 0:
        doc.update(status="skipped", note="the file is empty")
        return doc
    try:
        if not path.lower().endswith((".pdf",) + TABLE_TYPES + TEXT_TYPES):
            with open(path, "rb") as f:
                if b"\x00" in f.read(2048):
                    doc.update(status="skipped", note="not a text file (images, Word and Excel come later)")
                    return doc
        doc["lines"] = read_lines(path)
    except Exception as error:
        doc.update(status="skipped", note=f"could not be opened ({type(error).__name__})")
        return doc
    if not any(l["text"].strip() for l in doc["lines"]):
        scanned = path.lower().endswith(".pdf")
        doc.update(status="skipped", note="scanned PDF, no text found (needs OCR)" if scanned else "no text")
        return doc
    pages = {l["page"] for l in doc["lines"] if l["page"]}
    doc["note"] = f"{len(pages)} page(s)" if pages else f"{len(doc['lines'])} lines"
    return doc


def where(doc, line):
    """'resume.pdf, page 1, line 7' style location."""
    page = f"page {line['page']}, " if line["page"] else ""
    return f"{doc['name']}, {page}line {line['line']}"


# ---------- Finding facts ----------

MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
          "sep": 9, "oct": 10, "nov": 11, "dec": 12}
MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
POINT = rf"(?:{MONTH}\s+\d{{4}}|\d{{1,2}}/\d{{4}}|(?:19|20)\d{{2}})"
RANGE = re.compile(rf"\b({POINT})\s*(?:-|–|—|to)\s*({POINT}|present|current|now)\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
URL = re.compile(r"(?:https?://)?(?:www\.)?((?:linkedin\.com|github\.com)/[\w\-/]+|[\w-]+\.(?:com|org|io|dev|app|edu|net)(?:/[\w\-./]*)?)", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?(\d{3})\)?[\s.-]?(\d{3})[\s.-]?(\d{4})(?!\d)")
MONEY = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:k|m|million|billion))?", re.I)
GPA = re.compile(r"\bgpa\b[^\d]{0,12}(\d\.\d{1,2})|(\d\.\d{1,2})\s*(?:/\s*4\.0+)?\s*gpa\b", re.I)

ROLE_WORDS = {"intern", "engineer", "manager", "analyst", "director", "developer", "assistant", "specialist",
              "technician", "lead", "researcher", "officer", "consultant", "coordinator", "scientist", "founder",
              "president", "associate", "designer", "teacher", "tutor", "fellow", "architect", "administrator",
              "representative", "supervisor", "programmer", "head", "chief", "owner", "volunteer", "member",
              "cook", "chef", "server", "cashier", "clerk", "bartender", "barista", "nurse", "driver", "mechanic",
              "electrician", "operator", "agent", "instructor", "professor", "trainer", "accountant", "attorney",
              "editor", "writer", "dishwasher", "host", "manager", "guard", "detective", "sergeant", "captain"}
ORG_WORDS = {"inc", "llc", "corp", "corporation", "company", "co", "university", "college", "institute",
             "school", "group", "labs", "lab", "laboratory", "agency", "department", "electronics", "energy",
             "space", "systems", "technologies", "aerospace", "foundation", "association", "bank", "hospital"}
HEADINGS = {"work experience", "professional experience", "relevant experience", "technical skills",
            "relevant coursework", "contact information", "education", "experience", "skills", "projects",
            "summary", "about", "contact", "references", "certifications", "languages", "interests",
            "activities", "honors and awards", "honors", "awards", "publications", "volunteer experience",
            "leadership", "licenses and certifications", "top skills", "page of"}
SMALL_WORDS = {"of", "and", "&", "for", "the", "de", "la", "at"}
CALENDAR_WORDS = set(MONTHS) | {"january", "february", "march", "april", "june", "july", "august", "september",
                                "october", "november", "december", "monday", "tuesday", "wednesday", "thursday",
                                "friday", "saturday", "sunday", "present", "current"}
DROP_SUFFIXES = {"inc", "llc", "corp", "co", "ltd"}
# Words joined by single spaces only: a wide gap means a new column on a resume, not the same name.
CAPITAL_PHRASE = re.compile(r"[A-Z][\w'&.-]*(?: (?:of|and|&|for|the|de|la|at|[A-Z][\w'&.-]*))*")


def point_key(text):
    """'Jun 2025' -> '2025-06', '6/2025' -> '2025-06', '2025' -> '2025', 'Present' -> 'present'."""
    t = text.lower().strip(". ")
    if t in ("present", "current", "now"):
        return "present"
    if "/" in t:
        month, year = t.split("/")
        return f"{year}-{int(month):02d}"
    parts = t.split()
    if len(parts) == 2:
        return f"{parts[1]}-{MONTHS[parts[0][:3]]:02d}"
    return t


def date_ranges(text):
    """Every date range in a line, e.g. 'Jun 2025 - Aug 2025', with a comparable key."""
    found = []
    for m in RANGE.finditer(text):
        found.append({"as_written": m.group(0).strip(), "start": point_key(m.group(1)), "end": point_key(m.group(2))})
    return found


def same_time(a, b):
    """Two dates agree if they match as far as both are precise: '2025' agrees with '2025-06'."""
    if a == "present" or b == "present":
        return a == b
    shorter = min(len(a), len(b))
    return a[:shorter] == b[:shorter]


def ranges_agree(a, b):
    return same_time(a["start"], b["start"]) and same_time(a["end"], b["end"])


def name_key(phrase):
    words = re.sub(r"[^\w&\s]", " ", phrase.lower()).split()
    while words and words[-1] in DROP_SUFFIXES:
        words.pop()
    while words and words[0] in SMALL_WORDS:
        words.pop(0)
    while words and words[-1] in SMALL_WORDS:
        words.pop()
    return " ".join(words)


def phrases(text):
    """Capitalized names in a line: people, companies, schools, job titles."""
    found = []
    for m in CAPITAL_PHRASE.finditer(text):
        phrase = m.group(0).strip(" .-&")
        key = name_key(phrase)
        words = key.split()
        all_words = re.sub(r"[^\w&\s]", " ", phrase.lower()).split()  # still has 'inc', 'llc' ...
        if not words or key in HEADINGS or all(w in CALENDAR_WORDS or w.isdigit() for w in words):
            continue
        if any(w in ROLE_WORDS for w in words):
            kind = "job title"
        elif any(w in ORG_WORDS for w in all_words):
            kind = "organization"
        elif sum(len(w) >= 2 and w.isalpha() for w in words) >= 2:
            kind = "name"  # two real words, so 'When I' and 'T-01' don't count
        else:
            continue  # single capitalized words are usually just the start of a sentence
        found.append((kind, key, phrase))
    return found


def facts_in_line(text):
    """(kind, key, as_written) for every fact in one line of text."""
    facts = []
    for m in EMAIL.finditer(text):
        facts.append(("email", m.group(0).lower(), m.group(0)))
    without_emails = EMAIL.sub(" ", text)
    for m in URL.finditer(without_emails):
        facts.append(("link", m.group(1).lower().rstrip("/"), m.group(0)))
    for m in PHONE.finditer(without_emails):
        facts.append(("phone", "".join(m.groups()), m.group(0).strip()))
    for m in GPA.finditer(text):
        value = m.group(1) or m.group(2)
        facts.append(("GPA", f"{float(value):.2f}", m.group(0).strip()))
    for m in MONEY.finditer(text):
        facts.append(("money", re.sub(r"[\s,]", "", m.group(0).lower()), m.group(0).strip()))
    for r in date_ranges(text):
        facts.append(("dates", f"{r['start']} to {r['end']}", r["as_written"]))
    for kind, key, phrase in phrases(RANGE.sub(" ", without_emails)):
        facts.append((kind, key, phrase))
    return facts


ANCHOR_KINDS = ("organization", "name")


def owners(doc):
    """For every line, the nearby company/school/person line it belongs to.
    Resumes put dates and titles right next to the place they belong to, so each line belongs to the
    closest such line on the same page (same line first, then the one above), at most 2 lines away."""
    lines = doc["lines"]
    anchors = [i for i, l in enumerate(lines) if any(k in ANCHOR_KINDS for k, _, _ in phrases(l["text"]))]
    owner = {}
    for j, line in enumerate(lines):
        best = None
        for i in anchors:
            if lines[i]["page"] != line["page"] or abs(i - j) > 2:
                continue
            rank = (abs(i - j), 0 if i <= j else 1)
            if best is None or rank < best[0]:
                best = (rank, i)
        if best:
            owner[j] = best[1]
    return owner


def belonging(doc, index, owner, finder):
    """The closest thing `finder` finds on a line that belongs to line `index`."""
    lines = doc["lines"]
    for distance in (0, 1, -1, 2, -2):
        j = index + distance
        if 0 <= j < len(lines) and owner.get(j) == index:
            found = finder(lines[j]["text"])
            if found:
                return found[0], lines[j]
    return None, None


def job_titles(text):
    return [p for p in phrases(text) if p[0] == "job title"]


def extract_facts(doc):
    """Every fact in a document, with where it was found. Companies and schools also get their own dates and title."""
    facts = []
    owner = owners(doc)
    for index, line in enumerate(doc["lines"]):
        if line["text"].strip().startswith("["):
            continue  # banner lines like [FICTIONAL PRACTICE DATA] are labels, not facts
        for kind, key, as_written in facts_in_line(line["text"]):
            if not key:
                continue
            fact = {"kind": kind, "key": key, "as_written": as_written, "doc": doc["name"],
                    "where": where(doc, line), "text": line["text"].strip()}
            if kind in ANCHOR_KINDS:
                dates, dates_line = belonging(doc, index, owner, date_ranges)
                if dates:
                    fact["dates"], fact["dates_where"] = dates, where(doc, dates_line)
                title, title_line = belonging(doc, index, owner, job_titles)
                if title:
                    fact["title"], fact["title_where"] = title, where(doc, title_line)
            facts.append(fact)
    return facts


# ---------- Comparing ----------

def same_name(a, b):
    """'mott macdonald' matches 'mott macdonald group'; small spelling differences are allowed."""
    if a == b:
        return True
    short, long = sorted((a, b), key=len)
    if len(short.split()) >= 2 and re.search(rf"\b{re.escape(short)}\b", long):
        return True
    return len(short) >= 8 and SequenceMatcher(None, a, b).ratio() >= 0.92


def same_title(a, b):
    """Job titles must really match: 'Engineering Intern' is not 'Controls Engineering Intern'."""
    return a == b or SequenceMatcher(None, a, b).ratio() >= 0.92


def family(kind):
    """Companies, schools and people are matched together, since a name like 'Brightline Robotics'
    can't tell Nyame whether it is a company until a word like 'Inc' shows up."""
    return "named" if kind in ANCHOR_KINDS else kind


def group_facts(facts):
    """Puts the same fact from different files together, allowing small differences in how names are written."""
    groups = []  # {"kind", "key", "label", "facts"}
    for fact in facts:
        for g in groups:
            if family(g["kind"]) != family(fact["kind"]):
                continue
            if family(fact["kind"]) == "named":
                match = same_name(g["key"], fact["key"])
            elif fact["kind"] == "job title":
                match = same_title(g["key"], fact["key"])
            else:
                match = g["key"] == fact["key"]
            if match:
                g["facts"].append(fact)
                if fact["kind"] == "organization":
                    g["kind"] = "organization"
                if len(fact["as_written"]) > len(g["label"]):
                    g["label"] = fact["as_written"]  # show the fullest version of the name
                break
        else:
            groups.append({"kind": fact["kind"], "key": fact["key"], "label": fact["as_written"], "facts": [fact]})
    for g in groups:
        g["docs"] = sorted({f["doc"] for f in g["facts"]})
    return groups


ONE_VALUE_KINDS = {"GPA": "a different GPA", "email": "a different email", "phone": "a different phone number"}


def compare(docs):
    """What adds up, what contradicts, and what only one file says."""
    readable = [d for d in docs if d["status"] == "read"]
    facts = [f for d in readable for f in extract_facts(d)]
    groups = group_facts(facts)
    many_files = len(readable) >= 2

    agree = [g for g in groups if len(g["docs"]) >= 2]
    only_one = [g for g in groups if len(g["docs"]) == 1] if many_files else []
    conflicts = []

    # 1. Things a person or report normally has only one of (GPA, email, phone) but the files disagree on.
    for kind, message in ONE_VALUE_KINDS.items():
        by_doc = {}
        for f in facts:
            if f["kind"] == kind:
                by_doc.setdefault(f["doc"], {})[f["key"]] = f
        values = {key for found in by_doc.values() for key in found}
        if len(by_doc) >= 2 and len(values) >= 2:
            seen = [f for found in by_doc.values() for f in found.values()]
            conflicts.append({
                "about": kind, "problem": f"The files give {message}",
                "details": [{"says": f["as_written"], "where": f["where"], "line": f["text"]} for f in seen]})

    # 2. The same organization with different dates or a different job title in different files.
    for g in agree:
        if family(g["kind"]) != "named":
            continue
        for field, label in (("dates", "different dates"), ("title", "a different job title")):
            with_field = [f for f in g["facts"] if field in f]
            if len({f["doc"] for f in with_field}) < 2:
                continue
            first = with_field[0]
            for other in with_field[1:]:
                if other["doc"] == first["doc"]:
                    continue
                if field == "dates":
                    differs = not ranges_agree(first["dates"], other["dates"])
                else:
                    differs = not same_title(first["title"][1], other["title"][1])
                if differs:
                    show = (lambda f: f["dates"]["as_written"]) if field == "dates" else (lambda f: f["title"][2])
                    conflicts.append({
                        "about": g["label"], "problem": f"{g['label']} is listed with {label}",
                        "details": [{"says": show(f), "where": f[field + "_where"], "line": f["text"]}
                                    for f in (first, other)]})
                    break

    if not many_files:
        verdict = "one file"
    elif conflicts:
        verdict = "conflicts"
    elif agree:
        verdict = "adds up"
    else:
        verdict = "nothing shared"
    return {"docs": docs, "facts": facts, "groups": groups, "agree": agree,
            "only_one": only_one, "conflicts": conflicts, "verdict": verdict}


# ---------- Graph ----------

DOC_STYLES = {
    "File":         {"color": "#8d99ae", "shape": "square", "size": 22},
    "organization": {"color": "#4f9cf9", "shape": "hexagon", "size": 20},
    "name":         {"color": "#b48ead", "shape": "triangle", "size": 18},
    "job title":    {"color": "#2ec4b6", "shape": "diamond", "size": 18},
    "dates":        {"color": "#f4b942", "shape": "dot", "size": 14},
    "email":        {"color": "#e9c46a", "shape": "dot", "size": 14},
    "phone":        {"color": "#e9c46a", "shape": "dot", "size": 14},
    "link":         {"color": "#e9c46a", "shape": "dot", "size": 14},
    "GPA":          {"color": "#f78c40", "shape": "dot", "size": 14},
    "money":        {"color": "#f78c40", "shape": "dot", "size": 14},
    "Conflict":     {"color": "#ff5a5f", "shape": "star", "size": 24},
}


def build_doc_graph(result, shared_only=True):
    """Files in the middle, linked to the facts they mention. Facts in 2+ files join the files together."""
    g = CaseGraph()
    for d in result["docs"]:
        if d["status"] == "read":
            g.add_node(f"file:{d['name']}", d["name"], "File", d["note"])
    for group in result["groups"]:
        if shared_only and len(group["docs"]) < 2:
            continue
        node = g.add_node(f"{group['kind']}:{group['key']}", group["label"], group["kind"],
                          f"{group['kind']}: {group['label']}\nin {len(group['docs'])} file(s)")
        linked = set()
        for f in group["facts"]:
            if f["doc"] not in linked:
                linked.add(f["doc"])
                g.add_edge(f"file:{f['doc']}", node, "mentions", f["where"])
    for i, c in enumerate(result["conflicts"]):
        star = g.add_node(f"conflict:{i}", "Doesn't add up", "Conflict", c["problem"])
        for d in c["details"]:
            file_node = f"file:{d['where'].split(',')[0]}"
            if file_node in g.nodes:
                g.add_edge(star, file_node, "says " + d["says"], d["where"])
    return g
