"""
Layer 3: analyze.
Puts every event on one timeline and flags where sources disagree.
Every flag is for human review, never a conclusion.
"""
import os
from datetime import datetime

from detect import inventory
from extract import extract_mentions
from normalize import find_clothing, find_vehicle, load_rows, records_from_rows, tips_from_rows


def same_place(a, b):
    """'northside fuel' and 'northside fuel pump 4' count as the same place. Blank places never match."""
    if not a or not b:
        return False
    return a in b or b in a


def make_flag(kind, message, records):
    """A flag = what kind, a sentence a person can read, and the records involved."""
    return {"kind": kind, "message": message, "records": records}


def check_work_shift(timeline):
    """Flags anyone seen somewhere else while another source says they were at work."""
    flags = []
    start = next((r for r in timeline if "shift start" in r["description"]), None)
    end = next((r for r in timeline if "clock" in r["description"]), None)
    if not start or not end:
        return flags
    for r in timeline:
        if start["time"] < r["time"] < end["time"] and not same_place(r["place"], start["place"]):
            message = (
                f"{r['source']} puts the subject at '{r['place']}' at {r['time']:%I:%M %p}, "
                f"but {start['source']} and {end['source']} put the subject at '{start['place']}' "
                f"from {start['time']:%I:%M %p} to {end['time']:%I:%M %p}."
            )
            flags.append(make_flag("Place conflict", message, [start, r, end]))
    return flags


def check_clothing(timeline):
    """Flags clothing that switches back and forth (A, then B, then A again)."""
    flags = []
    runs = []
    for r in timeline:
        if not r["clothing"]:
            continue
        if runs and runs[-1]["clothing"] == r["clothing"]:
            continue
        runs.append(r)
    for i in range(len(runs) - 2):
        a, b, c = runs[i], runs[i + 1], runs[i + 2]
        if a["clothing"] == c["clothing"]:
            message = (
                f"{a['clothing']} ({a['source']}, {a['time']:%I:%M %p}), then "
                f"{b['clothing']} ({b['source']}, {b['time']:%I:%M %p}), then "
                f"{c['clothing']} again ({c['source']}, {c['time']:%I:%M %p})."
            )
            flags.append(make_flag("Clothing conflict", message, [a, b, c]))
    return flags


def check_time_disagreements(timeline):
    """Flags two sources describing the same place 30 minutes to 2 hours apart."""
    flags = []
    for i in range(len(timeline)):
        for j in range(i + 1, len(timeline)):
            a, b = timeline[i], timeline[j]
            minutes = (b["time"] - a["time"]).total_seconds() / 60
            if a["source"] != b["source"] and same_place(a["place"], b["place"]) and 30 < minutes <= 120:
                message = (
                    f"{a['source']} says {a['time']:%I:%M %p} at '{a['place']}', "
                    f"{b['source']} says {b['time']:%I:%M %p}"
                    f"{' (approximate)' if b['approximate'] else ''}. Same event?"
                )
                flags.append(make_flag("Time disagreement", message, [a, b]))
    return flags


def connect_details(timeline, tips, mentions):
    """
    Groups every sighting, tip and statement that shares a detail (same clothing or same vehicle).
    Returns a list of {detail, entries}, biggest first. This is what the relationship graph will draw.
    """
    groups = {}

    def add(detail, entry):
        if detail:
            groups.setdefault(detail, []).append(entry)

    for r in timeline:
        entry = {"kind": "sighting", "source": r["source"], "when": f"{r['time']:%a %I:%M %p}",
                 "text": r["description"], "source_file": r["source_file"], "line": r["line"]}
        add(find_clothing(r["clothing"]), entry)
        add(r["vehicle"], entry)
    for t in tips:
        entry = {"kind": "tip", "source": f"tip {t['tip_id']} ({t['rating']})",
                 "when": f"{t['date']:%b %d}" if t["date"] else "date unknown",
                 "text": t["tip"], "source_file": t["source_file"], "line": t["line"]}
        add(find_clothing(t["tip"]), entry)
        add(find_vehicle(t["tip"]), entry)
    for m in mentions:
        entry = {"kind": "statement", "source": m["source"],
                 "when": f"{m['time']:%a %I:%M %p}" if m["time"] else "no time given",
                 "text": m["text"], "source_file": m["source_file"], "line": m["line"],
                 "page": m.get("page")}
        add(m["clothing"], entry)
        add(m["vehicle"], entry)

    connected = []
    for detail, entries in groups.items():
        sources = {e["source"] for e in entries}
        if len(sources) >= 2:
            connected.append({"detail": detail, "entries": entries, "sources": len(sources)})
    return sorted(connected, key=lambda c: c["sources"], reverse=True)


def build_case(case_folder, case_date):
    """Reads every file in the case folder, whatever it's called, and runs every layer."""
    files = inventory(case_folder)
    records, unreadable, tips, problems, mentions = [], [], [], [], []

    for f in files:
        if f["kind"] in ("sightings", "tips"):
            rows, file_problems = load_rows(f["path"])
            problems += [f"{f['name']}, {p}" for p in file_problems]
            if f["kind"] == "sightings":
                new_records, new_unreadable = records_from_rows(rows, f["path"], case_date)
                records += new_records
                unreadable += [(f["name"], line, value) for line, value in new_unreadable]
            else:
                new_tips, tip_problems = tips_from_rows(rows, f["path"], case_date)
                tips += new_tips
                problems += [f"{f['name']}, {p}" for p in tip_problems]
        elif f["kind"] == "document":
            mentions += extract_mentions(f["path"], case_date)
        elif f["kind"] in ("empty", "unreadable table", "unreadable file", "unknown table", "not supported yet"):
            problems.append(f"{f['name']}: {f['kind']} ({f['note']})")

    # The same sighting can show up in two files. Keep the first copy and note the duplicate.
    unique = {}
    for r in records:
        key = (r["time"], r["place"], r["source"], r["description"])
        if key in unique:
            first = unique[key]
            problems.append(
                f"duplicate sighting: {os.path.basename(r['source_file'])} line {r['line']} repeats "
                f"{os.path.basename(first['source_file'])} line {first['line']}, kept once"
            )
        else:
            unique[key] = r

    timeline = sorted(unique.values(), key=lambda r: r["time"])
    flags = check_work_shift(timeline) + check_clothing(timeline) + check_time_disagreements(timeline)
    mentions_with_time = sorted((m for m in mentions if m["time"]), key=lambda m: m["time"])

    return {
        "files": files, "timeline": timeline, "flags": flags, "unreadable": unreadable,
        "tips": tips, "problems": problems, "mentions": mentions,
        "mentions_with_time": mentions_with_time,
        "connections": connect_details(timeline, tips, mentions),
    }


def print_case(case_folder, case_date):
    print(f"\n=== NYAME: {case_folder} ===")
    case = build_case(case_folder, case_date)

    print("\nFILES")
    for f in case["files"]:
        print(f"  {f['kind']:<18} {f['name']}")

    print("\nTIMELINE")
    for r in case["timeline"]:
        mark = "~" if r["approximate"] else " "
        clothing = f"  [{r['clothing']}]" if r["clothing"] else ""
        print(f" {mark}{r['time']:%a %I:%M %p}  {r['place']:<30} {r['description']:<30} ({r['source']}){clothing}")
    for name, line, value in case["unreadable"]:
        print(f"  COULD NOT READ the time in {name}, line {line}: '{value}'")

    print(f"\nFLAGS FOR HUMAN REVIEW ({len(case['flags'])})")
    for number, flag in enumerate(case["flags"], start=1):
        lines = ", ".join(str(r["line"]) for r in flag["records"])
        print(f" {number}. {flag['kind'].upper()}: {flag['message']}  [lines {lines}]")

    print(f"\nCONNECTED DETAILS ({len(case['connections'])})")
    for c in case["connections"]:
        print(f"  {c['detail']}: {len(c['entries'])} mentions from {c['sources']} sources")
        for e in c["entries"]:
            print(f"      {e['kind']:<9} {e['when']:<16} {e['source']:<34} {e['text'][:60]}")

    print(f"\nDATA PROBLEMS ({len(case['problems'])})")
    for p in case["problems"]:
        print(f"  {p}")


if __name__ == "__main__":
    case_date = datetime(2026, 3, 14)
    print_case("data/raw/case_MOCK-017", case_date)
    print_case("data/raw/case_MOCK-017_messy", case_date)
