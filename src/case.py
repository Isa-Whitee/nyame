"""
Reading what the files are about: the case at the centre of the web.

A pile of files about a death should put "Homicide of Elena Voss" in the middle, not just the name that
turns up most. This reads every line of every file and weighs the evidence:

1. What kind of case it is. Each kind has telling phrases ("ruled the death a homicide", "reported
   missing", "detonated", "work order"), weighted by how decisive they are. The kind with the most weight
   wins; the margin over the runner-up is the confidence.
2. Who or what it's about. For a death, the person named in the sentence that says someone died; for a
   missing person, the person named next to "missing"; for equipment, the asset with the most failures.
3. Why. The lines that decided it, with their sources, so the call can be checked.

When Claude is switched on (ai.py) it can read the same lines and make the call instead; this rule-based
reading is the default and works offline.
"""
import re
from collections import Counter, defaultdict

from fuzzy import find_tags
from intake import find_entities

# kind: (title template, [(pattern, weight)], words that point at the subject)
KINDS = {
    "homicide": ("Homicide of {subject}", [
        (r"\bhomicide\b", 5), (r"\bmurder(ed|er)?\b", 5), (r"\bmanslaughter\b", 5), (r"\bkilled\b", 3),
        (r"found (dead|deceased)", 5), (r"\bdeceased\b", 3), (r"medical examiner|coroner|autopsy|post[- ]mortem", 4),
        (r"cause of death", 4), (r"\bstabbed|strangled|shot dead|fatal(ly)? (shot|stabbed|wound)", 4),
        (r"\bbody\b", 2), (r"\bvictim\b", 2), (r"\bweapon\b", 2)],
        r"found (dead|deceased)|\bdeceased\b|\bvictim\b|murder of|death of|killing of|body of|was killed|was murdered"),
    "missing person": ("Disappearance of {subject}", [
        (r"reported missing|missing person|\bmissing\b", 4), (r"last (seen|contact|confirmed)", 3),
        (r"\bdisappear(ed|ance)?\b", 4), (r"whereabouts", 3), (r"search (party|effort)", 2), (r"\bsighting", 2)],
        r"missing|last seen|disappear|\bname:"),
    "bombing / attack": ("Attack at {subject}", [
        (r"\bbomb(ing|er|s)?\b", 5), (r"explosive|detonat|\bied\b|blast|explosion", 5), (r"\battack(er|ed)?\b", 3),
        (r"terror", 5), (r"\bcasualt", 3), (r"\bdevice\b", 2)],
        r"attack(ed)? (at|on)|bomb(ing)? (at|of)|explosion at|blast at"),
    "fraud": ("Fraud involving {subject}", [
        (r"\bfraud", 5), (r"embezzl|launder", 5), (r"\bforged|forgery", 4), (r"shell compan", 4),
        (r"wire transfer|invoice", 2), (r"\bscam\b", 4), (r"kickback|bribe", 4)],
        r"fraud|embezzl|suspect|account holder"),
    "robbery / theft": ("Theft from {subject}", [
        (r"\brobbery|robbed\b", 5), (r"\bstolen\b|\btheft\b|\bburglar", 5), (r"break-in|broke in", 4), (r"\barmed\b", 2)],
        r"robbed|stolen from|break-in at|burglary at"),
    "assault": ("Assault on {subject}", [
        (r"\bassault(ed)?\b", 5), (r"\bbattery\b", 3), (r"\binjur(ed|ies)\b", 3), (r"\bbeaten|punched\b", 4)],
        r"assault(ed)?|victim|injured"),
    "equipment failure": ("Repeated failures: {subject}", [
        (r"work order|\bwo-\d", 3), (r"\bmaintenance\b", 3), (r"\bfailure|failed\b", 2), (r"breakdown|tripped|\btrip\b", 2),
        (r"\bbearing|seal|impeller|compressor|pump|motor|valve\b", 2), (r"vibration|overheat", 3),
        (r"preventive|corrective|inspection", 3), (r"downtime|mtbf|mttr", 4)],
        r""),
}
PERSON_KINDS = {"homicide", "missing person", "assault", "fraud"}


def lines_of(datasets, limit=4000):
    """(text, source) for every document line and every table row, as text."""
    out = []
    for name, d in datasets.items():
        frame = d["frame"]
        if frame.empty or d["kind"] not in ("table", "document"):
            continue
        if d["kind"] == "document":
            for i, row in enumerate(frame.head(limit).to_dict("records")):
                out.append((str(row.get("text", "")), f"{name} · line {row.get('line', i + 1)}"))
        else:
            head = " ".join(str(c) for c in frame.columns)
            out.append((head, f"{name} · columns"))
            for i, row in enumerate(frame.head(400).itertuples(index=False), start=1):
                out.append((" ".join(str(v) for v in row), f"{name} · row {i}"))
    return out


def read_case(datasets, maintenance=None):
    """
    {kind, title, subject, confidence, evidence: [(phrase, text, source)], scores}
    kind is None when nothing points anywhere (a plain dataset, not a case).
    """
    lines = lines_of(datasets)
    scores, evidence = Counter(), defaultdict(list)
    for text, source in lines:
        low = text.lower()
        for kind, (_, patterns, _) in KINDS.items():
            for pattern, weight in patterns:
                hit = re.search(pattern, low)
                if hit:
                    # a line that only names a column counts less than a sentence that says it happened
                    scores[kind] += weight * (0.4 if source.endswith("columns") else 1)
                    evidence[kind].append((hit.group(0), text, source, weight))
    if not scores or scores.most_common(1)[0][1] < 8:
        return {"kind": None, "title": None, "subject": None, "confidence": 0.0, "evidence": [], "scores": dict(scores)}
    (kind, best), *rest = scores.most_common()
    runner = rest[0][1] if rest else 0
    confidence = round(min(0.98, best / (best + runner) if best + runner else 0), 2)
    template, _, cue = KINDS[kind]

    subject = None
    if kind == "equipment failure":
        if maintenance is not None:
            subject = maintenance["subject"]
        else:
            tags = Counter(t for text, _ in lines for t in find_tags(text))
            subject = tags.most_common(1)[0][0] if tags else None
    else:
        subject = find_subject(lines, cue, kind)
    title = template.format(subject=subject) if subject else kind.capitalize()

    # strongest evidence first, one line per source
    seen, picked = set(), []
    for phrase, text, source, weight in sorted(evidence[kind], key=lambda e: -e[3]):
        if source in seen or source.endswith("columns"):
            continue
        seen.add(source)
        picked.append((phrase, text, source))
        if len(picked) == 4:
            break
    return {"kind": kind, "title": title, "subject": subject, "confidence": confidence, "evidence": picked,
            "scores": dict(scores)}


def find_subject(lines, cue, kind):
    """The person named in the lines that say what happened, weighted by how close the name is to the cue."""
    votes = Counter()
    previous, previous_file = [], None
    for text, source in lines:
        cue_hit = re.search(cue, text, re.IGNORECASE) if cue else None
        names = [v for k, v in find_entities(text) if k == "name"]
        this_file = source.split(" · ")[0]
        if cue_hit and not names and previous and previous_file == this_file \
                and re.search(r"\b(she|he|they|her|his|the victim)\b", text, re.IGNORECASE):
            # "Elena Voss, 41, owner of ...  /  She was found deceased ...": the pronoun points back one line,
            # most likely at the first person named there
            for rank, name in enumerate(previous):
                votes[name] += 10 if rank == 0 else 3
        if names:
            previous, previous_file = names, this_file
        elif text.strip():
            previous_file = this_file if previous_file == this_file else None
        if not names:
            continue
        if cue_hit:
            for name in names:
                at = text.find(name)
                distance = abs(at - cue_hit.start()) if at >= 0 else 200
                votes[name] += 10 + max(0, 6 - distance // 25)
                # "Elena Voss ... was found deceased ... by Marcus Bell": the person found comes before "by"
                if re.search(r"\bby\s+" + re.escape(name), text):
                    votes[name] -= 8
        for name in names:
            votes[name] += 0.2          # being mentioned at all is a weak vote
    if not votes:
        return None
    name, score = votes.most_common(1)[0]
    return name if score >= 5 else None
