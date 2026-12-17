"""
Fuzzy matching: recognise the same thing written different ways.

Equipment is the hard case. One pump turns up as "P-101A", "Pump 101 A", "PMP-0101-A", "pump no. 101a"
and "P101A" across work orders, alarm logs and inspection notes. Two passes:

1. Tag reading. A reference that reads as <equipment word> <number> <optional letter> is rewritten to one
   canonical tag ("P-101A"). The equipment word can be a full word, an abbreviation or the standard letter.
   This is exact: two references either name the same tag or they don't.
2. Similarity. Whatever isn't a tag (names, sites, free-text asset descriptions) is grouped when the
   strings are close enough (token-sort ratio, so word order doesn't matter), above a threshold.
   rapidfuzz does this in C when installed; difflib is the slower fallback.
"""
import re
from collections import Counter, defaultdict

try:
    from rapidfuzz import fuzz, process
except ImportError:          # pragma: no cover - the fallback is exercised only without rapidfuzz
    fuzz = process = None
    from difflib import SequenceMatcher

# equipment word -> standard letter code (ISA-style tag prefixes)
EQUIPMENT = {
    "P": ("p", "pump", "pmp", "pu"),
    "C": ("c", "compressor", "comp", "cmp"),
    "M": ("m", "motor", "mtr", "mot"),
    "V": ("v", "valve", "vlv", "vl"),
    "F": ("f", "fan", "blower", "blw"),
    "B": ("b", "boiler", "blr"),
    "CV": ("cv", "conveyor", "conv", "cnv"),
    "E": ("e", "exchanger", "heat exchanger", "hx", "hex"),
    "G": ("g", "generator", "gen", "genset"),
    "T": ("t", "tank", "tk", "tnk"),
    "FL": ("fl", "filter", "flt", "fltr"),
    "AG": ("ag", "agitator", "mixer", "agit"),
    "CH": ("ch", "chiller", "chl"),
    "TR": ("tr", "transformer", "xfmr", "trf"),
}
WORD_TO_CODE = {w: code for code, words in EQUIPMENT.items() for w in words}
_WORDS = "|".join(sorted((re.escape(w) for w in WORD_TO_CODE), key=len, reverse=True))
# the equipment word, optional "no."/"#", the number (zeros allowed), an optional unit letter
TAG_RE = re.compile(
    rf"(?<![a-z0-9])({_WORDS})\.?\s*(?:no\.?\s*|number\s*|#\s*)?[-_/ ]?\s*0*(\d{{1,5}})\s*[-_/ ]?\s*([a-z])?(?![a-z0-9])",
    re.IGNORECASE)


def canonical_tag(text):
    """'Pump 101 A', 'PMP-0101-A', 'p101a' -> 'P-101A'. None when the text holds no equipment tag."""
    match = TAG_RE.search(str(text or ""))
    if not match:
        return None
    word, number, unit = match.groups()
    code = WORD_TO_CODE[word.lower().rstrip(".")]
    # a lone letter like "a 3" or "f 7" in a sentence is too weak; ask for the full word, or no space
    if len(word) == 1 and not re.match(r"[a-z]\.?[-_/]?\d", match.group(0), re.IGNORECASE):
        return None
    return f"{code}-{int(number)}{(unit or '').upper()}"


def find_tags(text):
    """Every equipment tag in a piece of text, canonical, in order, without repeats."""
    out = []
    for match in TAG_RE.finditer(str(text or "")):
        tag = canonical_tag(match.group(0))
        if tag and tag not in out:
            out.append(tag)
    return out


def clean(text):
    return re.sub(r"[^a-z0-9 ]+", " ", str(text).lower()).split()


def similarity(a, b):
    """0-100: how alike two references are, ignoring case, punctuation and word order."""
    a, b = " ".join(sorted(clean(a))), " ".join(sorted(clean(b)))
    if fuzz:
        return fuzz.ratio(a, b)
    return 100 * SequenceMatcher(None, a, b).ratio()


def match_references(values, threshold=88):
    """
    Group references that mean the same thing. Returns {original value: canonical label}, plus how each
    was matched: "tag" (read as an equipment tag), "similar" (fuzzy), or "exact".
    The canonical label of a fuzzy group is its most common spelling.
    """
    counts = Counter(str(v).strip() for v in values if str(v).strip() and str(v).lower() not in ("nan", "none"))
    mapping, method = {}, {}
    rest = []
    for value in counts:
        tag = canonical_tag(value)
        if tag:
            mapping[value], method[value] = tag, "tag"
        else:
            rest.append(value)

    # fuzzy pass over the rest: greedy clustering, most common spelling first
    rest.sort(key=lambda v: -counts[v])
    keys = [" ".join(sorted(clean(v))) for v in rest]
    leaders, leader_keys = [], []
    for value, key in zip(rest, keys):
        best, score = None, 0
        if leader_keys:
            if process:
                hit = process.extractOne(key, leader_keys, scorer=fuzz.ratio, score_cutoff=threshold)
                if hit:
                    best, score = leaders[hit[2]], hit[1]
            else:
                for leader, lk in zip(leaders, leader_keys):
                    s = 100 * SequenceMatcher(None, key, lk).ratio()
                    if s >= threshold and s > score:
                        best, score = leader, s
        if best is None:
            leaders.append(value)
            leader_keys.append(key)
            mapping[value], method[value] = value, "exact"
        else:
            mapping[value], method[value] = best, "similar"
    return mapping, method


def match_report(values, threshold=88):
    """A table-ready list: each canonical thing, the spellings that were merged into it, and how."""
    mapping, method = match_references(values, threshold)
    groups = defaultdict(list)
    for value, canon in mapping.items():
        groups[canon].append(value)
    rows = []
    for canon, spellings in groups.items():
        if len(spellings) > 1 or any(s != canon for s in spellings):
            how = "equipment tag" if any(method[s] == "tag" for s in spellings) else "similar spelling"
            rows.append({"matched to": canon, "ways written": len(spellings),
                         "spellings": " | ".join(sorted(spellings)), "how": how})
    return sorted(rows, key=lambda r: -r["ways written"])
