"""
Layer 2: normalize.
Turns messy sightings and tips spreadsheets into clean records that all have the same labels.
"""
import csv
import re
from datetime import datetime, timedelta

# Different files use different column names for the same thing.
# Each messy name (lowercase) points to Nyame's standard name.
COLUMN_NAMES = {
    "tip_id": "tip_id", "id": "tip_id",
    "received": "date", "date": "date",
    "caller_type": "caller", "from": "caller",
    "tip": "tip",
    "reliability": "rating", "rating": "rating",
    "datetime": "time", "time": "time", "when": "time",
    "location": "place", "where": "place", "place": "place",
    "source": "source", "who said": "source",
    "description": "description", "what": "description",
    "clothing": "clothing", "wearing": "clothing",
}

# Shorthand people write, and what it means.
SHORTHAND = {"jkt": "jacket", "@": "at", "w/": "with"}

COLORS = ["red", "blue", "black", "grey", "gray", "white", "green", "brown"]
CLOTHING_ITEMS = ["hoodie", "jacket", "shirt", "coat", "hat"]


def clean_text(text):
    """Lowercase, trim spaces, expand shorthand."""
    text = (text or "").strip().lower()
    for short, full in SHORTHAND.items():
        text = text.replace(short, full)
    return text


def clothing_key(text):
    """'blue work jacket', 'blue jkt' and 'BLUE JACKET' all become 'blue jacket'."""
    text = clean_text(text)
    color = next((c for c in COLORS if c in text), "")
    item = next((i for i in CLOTHING_ITEMS if i in text), "")
    if color and item:
        return f"{color} {item}"
    return text


def parse_time(text, case_date):
    """
    Turns times written many ways into one real time.
    Handles: '2026-03-14 14:00', '21:38', '8:30 PM', '9:41pm', '10:12p', '~11pm', '0014 hrs'.
    Returns (time, approximate) or (None, False) if it can't read it.
    """
    raw = (text or "").strip().lower()
    approximate = "~" in raw or "approx" in raw or "?" in raw

    # Already a full date and time, like '2026-03-14 14:00'
    try:
        return datetime.strptime(raw, "%Y-%m-%d %H:%M"), approximate
    except ValueError:
        pass

    # Just a time: hours, optional minutes, optional am/pm
    match = re.search(r"(\d{1,2}):?(\d{2})?\s*(a|p)?", raw)
    if not match:
        return None, False
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    am_pm = match.group(3)
    if am_pm == "p" and hour < 12:
        hour += 12
    if am_pm == "a" and hour == 12:
        hour = 0
    if hour > 23 or minute > 59:
        return None, False

    time = case_date.replace(hour=hour, minute=minute)
    # Assumption: times before 5 am belong to the night after the case date.
    if hour < 5:
        time += timedelta(days=1)
    return time, approximate

def parse_date(text, case_date):
    """Turns '2026-03-16', '3/16' or 'march 18' into a real date. Returns None if it can't."""
    raw = (text or "").strip().lower()
    if raw == "":
        return None

    formats = ["%Y-%m-%d", "%m/%d", "%B %d"]
    for fmt in formats:
        try:
            date = datetime.strptime(raw, fmt)
        except ValueError:
            continue
        if fmt != "%Y-%m-%d":
            date = date.replace(year=case_date.year)
        return date

    return None
    
    


def read_records(file_path, case_date):
    """Reads a sightings file and returns a list of clean records, plus rows it couldn't read."""
    with open(file_path, "r") as f:
        lines = f.readlines()

    # Skip banner lines like '[FICTIONAL PRACTICE DATA ...]' and blank lines.
    start = 0
    while start < len(lines) and (lines[start].strip() == "" or lines[start].startswith("[")):
        start += 1

    reader = csv.DictReader(lines[start:])
    records = []
    unreadable = []

    for row_number, row in enumerate(reader, start=start + 2):
        # Rename every column to Nyame's standard name.
        record = {}
        for column, value in row.items():
            if column is None:
                continue
            standard = COLUMN_NAMES.get(column.strip().lower())
            if standard:
                record[standard] = (value or "").strip()

        time, approximate = parse_time(record.get("time"), case_date)
        if time is None:
            unreadable.append((row_number, record.get("time")))
            continue

        records.append({
            "time": time,
            "approximate": approximate,
            "time_as_written": record.get("time", ""),
            "place": clean_text(record.get("place")),
            "source": clean_text(record.get("source")),
            "description": clean_text(record.get("description")),
            "clothing": clothing_key(record.get("clothing")),
            "source_file": file_path,
            "line": row_number,
        })

    return records, unreadable


def read_tips(file_path, case_date):
    """Reads a tips file. Returns clean tips, plus notes about rows that had problems."""
    with open(file_path, "r") as f:
        lines = f.readlines()

    # Skip banner lines and blank lines at the top.
    start = 0
    while start < len(lines) and (lines[start].strip() == "" or lines[start].startswith("[")):
        start += 1

    reader = csv.DictReader(lines[start:])
    tips = []
    problems = []

    for row_number, row in enumerate(reader, start=start + 2):
        # Extra values that don't fit any column end up under the key None.
        if None in row:
            problems.append(f"line {row_number}: extra data that fits no column: {row[None]}")

        record = {}
        for column, value in row.items():
            if column is None:
                continue
            standard = COLUMN_NAMES.get(column.strip().lower())
            if standard:
                record[standard] = (value or "").strip()

        date = parse_date(record.get("date"), case_date)
        if date is None:
            problems.append(f"line {row_number}: date missing or unreadable: '{record.get('date', '')}'")

        tips.append({
            "tip_id": record.get("tip_id", ""),
            "date": date,
            "caller": clean_text(record.get("caller")),
            "tip": clean_text(record.get("tip")),
            "rating": clean_text(record.get("rating")) or "unrated",
            "source_file": file_path,
            "line": row_number,
        })

    return tips, problems


if __name__ == "__main__":
    case_date = datetime(2026, 3, 14)
    tips, problems = read_tips("data/raw/case_MOCK-017_messy/tips export (2).csv", case_date)
    for tip in tips:
        print(tip["tip_id"], "|", tip["date"], "|", tip["caller"], "|", tip["tip"], "|", tip["rating"])
    print()
    for problem in problems:
        print("PROBLEM:", problem)
