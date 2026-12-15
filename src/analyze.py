"""
Layer 3: analyze.
Puts every event on one timeline and flags where sources disagree.
Every flag is for human review, never a conclusion.
"""
import os
from datetime import datetime

from normalize import read_records, read_tips


def same_place(a, b):
    """'northside fuel' and 'northside fuel pump 4' count as the same place."""
    return a in b or b in a


def find_csv(case_folder, name_start):
    """Finds the first CSV in the case folder whose name starts with name_start, like 'sightings' or 'tips'."""
    for folder, subfolders, files in os.walk(case_folder):
        for file in files:
            name = file.lower()
            if name.startswith(name_start) and name.endswith(".csv"):
                return os.path.join(folder, file)
    return None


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
                f"{r['source']} puts him at '{r['place']}' at {r['time']:%I:%M %p}, "
                f"but {start['source']} and {end['source']} put him at '{start['place']}' "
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


def build_case(case_folder, case_date):
    """Runs every layer and returns the results, for printing or for the dashboard."""
    sightings_file = find_csv(case_folder, "sightings")
    if not sightings_file:
        return None
    records, unreadable = read_records(sightings_file, case_date)
    timeline = sorted(records, key=lambda r: r["time"])
    flags = check_work_shift(timeline) + check_clothing(timeline) + check_time_disagreements(timeline)

    tips, tip_problems = [], []
    tips_file = find_csv(case_folder, "tips")
    if tips_file:
        tips, tip_problems = read_tips(tips_file, case_date)

    return {
        "sightings_file": sightings_file, "timeline": timeline, "flags": flags, "unreadable": unreadable,
        "tips_file": tips_file, "tips": tips, "tip_problems": tip_problems,
    }


def print_case(case_folder, case_date):
    print(f"\n=== NYAME: {case_folder} ===")
    case = build_case(case_folder, case_date)
    if case is None:
        print("No sightings file found.")
        return

    print(f"\nTIMELINE  (from {case['sightings_file']})")
    for r in case["timeline"]:
        mark = "~" if r["approximate"] else " "
        clothing = f"  [{r['clothing']}]" if r["clothing"] else ""
        print(f" {mark}{r['time']:%a %I:%M %p}  {r['place']:<30} {r['description']:<30} ({r['source']}){clothing}")
    for row_number, value in case["unreadable"]:
        print(f"  COULD NOT READ the time on line {row_number}: '{value}'")

    print(f"\nFLAGS FOR HUMAN REVIEW ({len(case['flags'])})")
    for number, flag in enumerate(case["flags"], start=1):
        lines = ", ".join(str(r["line"]) for r in flag["records"])
        print(f" {number}. {flag['kind'].upper()}: {flag['message']}  [lines {lines}]")


if __name__ == "__main__":
    case_date = datetime(2026, 3, 14)
    print_case("data/raw/case_MOCK-017", case_date)
    print_case("data/raw/case_MOCK-017_messy", case_date)
