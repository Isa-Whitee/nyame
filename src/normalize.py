"""
Layer 2: normalize.
Turns messy tables (CSV, TSV, JSON) into clean records that all have the same labels.
"""
import csv
import json
import re
from datetime import datetime, timedelta

# Different files use different column names for the same thing.
# Each messy name (lowercase) points to Nyame's standard name.
COLUMN_NAMES = {
    # tips
    "tip_id": "tip_id", "id": "tip_id", "tip id": "tip_id", "tip #": "tip_id",
    "received": "date", "date": "date", "date received": "date", "reported on": "date",
    "caller_type": "caller", "from": "caller", "caller": "caller", "tipster": "caller",
    "tip": "tip", "tip text": "tip", "report": "tip", "information": "tip",
    "reliability": "rating", "rating": "rating", "credibility": "rating",
    # sightings
    "datetime": "time", "time": "time", "when": "time", "timestamp": "time",
    "date/time": "time", "time seen": "time", "seen at": "time",
    "location": "place", "where": "place", "place": "place", "address": "place",
    "location seen": "place", "spot": "place",
    "source": "source", "who said": "source", "reported by": "source",
    "witness": "source", "seen by": "source",
    "description": "description", "what": "description", "event": "description",
    "details": "description", "notes": "description", "what happened": "description",
    "clothing": "clothing", "wearing": "clothing", "clothes": "clothing",
    "outfit": "clothing", "attire": "clothing",
}

# Shorthand people write, and what it means.
SHORTHAND = {"jkt": "jacket", "@": "at", "w/": "with"}

COLORS = ["red", "blue", "black", "grey", "gray", "white", "green", "brown"]
CLOTHING_ITEMS = ["hoodie", "jacket", "shirt", "coat", "hat"]
VEHICLE_WORDS = ["car", "sedan", "civic", "truck", "suv", "van", "pickup"]


def standard_name(column):
    """'Where' -> 'place', 'Who said' -> 'source'. None if Nyame doesn't know the column."""
    if column is None:
        return None
    return COLUMN_NAMES.get(column.strip().lower())


def clean_text(text):
    """Lowercase, trim spaces, expand shorthand."""
    text = (text or "").strip().lower()
    for short, full in SHORTHAND.items():
        text = text.replace(short, full)
    return text


def find_detail(text, things):
    """Finds a color right before one of `things`: 'man in red hoodie' -> ('red', 'hoodie')."""
    words = re.findall(r"[a-z]+", clean_text(text))
    for i, word in enumerate(words):
        if word in things:
            for before in reversed(words[max(0, i - 3):i]):
                if before in COLORS:
                    return ("grey" if before == "gray" else before), word
    return None


def find_clothing(text):
    """'blue work jacket' and 'BLUE JKT' both become 'blue jacket'. Empty if there's none."""
    found = find_detail(text, CLOTHING_ITEMS)
    return f"{found[0]} {found[1]}" if found else ""


def find_vehicle(text):
    """'grey sedan', 'grey Civic' and 'grey car' all become 'grey vehicle'. Empty if there's none."""
    found = find_detail(text, VEHICLE_WORDS)
    return f"{found[0]} vehicle" if found else ""


def clothing_key(text):
    """Standard clothing if Nyame recognizes it, otherwise the cleaned text."""
    return find_clothing(text) or clean_text(text)


def parse_time(text, case_date):
    """
    Turns times written many ways into one real time.
    Handles: '2026-03-14 14:00', '21:38', '8:30 PM', '9:41pm', '10:12p', '~11pm', '0014 hrs'.
    Returns (time, approximate) or (None, False) if it can't read it.
    """
    raw = (text or "").strip().lower()
    approximate = "~" in raw or "approx" in raw or "?" in raw

    # Already a full date and time, like '2026-03-14 14:00'
    for fmt in ["%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%m/%d/%Y %H:%M"]:
        try:
            return datetime.strptime(raw, fmt), approximate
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

    formats = ["%Y-%m-%d", "%m/%d/%Y", "%m/%d", "%B %d", "%b %d", "%B %d, %Y"]
    for fmt in formats:
        try:
            date = datetime.strptime(raw, fmt) if "%Y" in fmt else datetime.strptime(
                f"{case_date.year} {raw}", "%Y " + fmt)
        except ValueError:
            continue
        return date

    return None


def load_rows(file_path):
    """
    Reads any table file (CSV, TSV or JSON) into rows.
    Returns ([(line_number, row), ...], problems). Every row is a dictionary.
    """
    problems = []

    if file_path.lower().endswith(".json"):
        with open(file_path, "r", errors="replace") as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as error:
                return [], [f"not valid JSON ({error.msg}, line {error.lineno})"]
        # Accept a list of records, or an object that holds one: {"sightings": [...]}
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [])
        rows = []
        for number, item in enumerate(data, start=1):
            if isinstance(item, dict):
                rows.append((number, {str(k): "" if v is None else str(v) for k, v in item.items()}))
            else:
                problems.append(f"record {number}: not a set of labeled fields, skipped")
        return rows, problems

    with open(file_path, "r", errors="replace") as f:
        lines = f.readlines()

    # Skip banner lines like '[FICTIONAL PRACTICE DATA ...]' and blank lines at the top.
    start = 0
    while start < len(lines) and (lines[start].strip() == "" or lines[start].startswith("[")):
        start += 1
    if start >= len(lines):
        return [], ["no rows"]

    # Tab-separated files use tabs instead of commas.
    header = lines[start]
    delimiter = "\t" if header.count("\t") > header.count(",") else ","

    rows = []
    reader = csv.DictReader(lines[start:], delimiter=delimiter)
    for line_number, row in enumerate(reader, start=start + 2):
        # Extra values that don't fit any column end up under the key None.
        if None in row:
            problems.append(f"line {line_number}: extra data that fits no column: {row.pop(None)}")
        rows.append((line_number, {k: (v or "") for k, v in row.items() if k is not None}))
    return rows, problems


def standardize(row):
    """Renames every column of a row to Nyame's standard names, dropping ones it doesn't know."""
    record = {}
    for column, value in row.items():
        standard = standard_name(column)
        if standard and not record.get(standard):
            record[standard] = (value or "").strip()
    return record


def records_from_rows(rows, file_path, case_date):
    """Turns sightings rows into clean, labeled events. Returns (records, unreadable)."""
    records = []
    unreadable = []
    for line_number, row in rows:
        record = standardize(row)
        time, approximate = parse_time(record.get("time"), case_date)
        if time is None:
            unreadable.append((line_number, record.get("time")))
            continue
        description = clean_text(record.get("description"))
        clothing = clothing_key(record.get("clothing"))
        records.append({
            "time": time,
            "approximate": approximate,
            "time_as_written": record.get("time", ""),
            "place": clean_text(record.get("place")),
            "source": clean_text(record.get("source")),
            "description": description,
            "clothing": clothing,
            "vehicle": find_vehicle(description + " " + clothing),
            "source_file": file_path,
            "line": line_number,
        })
    return records, unreadable


def tips_from_rows(rows, file_path, case_date):
    """Turns tips rows into clean tips. Returns (tips, problems)."""
    tips = []
    problems = []
    for line_number, row in rows:
        record = standardize(row)
        date = parse_date(record.get("date"), case_date)
        if date is None:
            problems.append(f"line {line_number}: date missing or unreadable: '{record.get('date', '')}'")
        tips.append({
            "tip_id": record.get("tip_id", ""),
            "date": date,
            "caller": clean_text(record.get("caller")),
            "tip": clean_text(record.get("tip")),
            "rating": clean_text(record.get("rating")) or "unrated",
            "source_file": file_path,
            "line": line_number,
        })
    return tips, problems


def read_records(file_path, case_date):
    """Reads a sightings file. Returns (records, unreadable)."""
    rows, problems = load_rows(file_path)
    return records_from_rows(rows, file_path, case_date)


def read_tips(file_path, case_date):
    """Reads a tips file. Returns (tips, problems)."""
    rows, problems = load_rows(file_path)
    tips, more_problems = tips_from_rows(rows, file_path, case_date)
    return tips, problems + more_problems


if __name__ == "__main__":
    case_date = datetime(2026, 3, 14)
    tips, problems = read_tips("data/raw/case_MOCK-017_messy/tips export (2).csv", case_date)
    for tip in tips:
        print(tip["tip_id"], "|", tip["date"], "|", tip["caller"], "|", tip["tip"], "|", tip["rating"])
    print()
    for problem in problems:
        print("PROBLEM:", problem)
