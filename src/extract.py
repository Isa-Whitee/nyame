"""
Layer 2b: extract.
Pulls times, clothing and vehicles out of plain-English statements and notes.
Every mention keeps the exact line it came from.
"""
import os
import re
from datetime import timedelta

from normalize import find_clothing, find_vehicle
from pdf_text import pdf_lines

# A number counts as a time only with a clue: a colon, am/pm, 'hrs', 'ish', or a word like 'around' before it.
TIME_CUES = {"around", "about", "like", "maybe", "approx", "approximately", "at", "til", "until", "before", "after", "by"}
APPROX_CUES = {"around", "about", "like", "maybe", "approx", "approximately"}
NOT_A_TIME_AFTER = re.compile(r"\s*(min|mins|minute|minutes|yo|years|ft|feet|lbs?|%|miles|mph|dollars|bucks)\b")
TIME_PATTERN = re.compile(
    r"(?<![\w/:.$])(~\s*)?(\d{1,2}:\d{2}|\d{3,4}|\d{1,2})(?![\d/:]|\.\d)"
    r"(\s*(?:a\.m\.|p\.m\.|am|pm|hrs|hours)\b|(?:a|p|ish)\b)?",
    re.IGNORECASE,
)


def find_time(line, case_date):
    """
    Finds the first time in a sentence, like 'around 8:30', 'like 830?', '~10pm' or '0014 hrs'.
    Returns (time, approximate, assumed_pm, as_written) or None.
    """
    for match in TIME_PATTERN.finditer(line):
        tilde, number, suffix = match.group(1), match.group(2), (match.group(3) or "").strip().lower()
        words_before = re.findall(r"[a-z]+", line[:match.start()].lower())
        word_before = words_before[-1] if words_before else ""

        if NOT_A_TIME_AFTER.match(line[match.end():]):
            continue
        if ":" not in number and not suffix and not tilde and word_before not in TIME_CUES:
            continue

        if ":" in number:
            hour, minute = (int(part) for part in number.split(":"))
        elif len(number) >= 3:
            hour, minute = int(number[:-2]), int(number[-2:])
        else:
            hour, minute = int(number), 0
        if hour > 23 or minute > 59:
            continue

        assumed_pm = False
        if suffix.startswith("p") and hour < 12:
            hour += 12
        elif suffix.startswith("a") and hour == 12:
            hour = 0
        elif not suffix.startswith(("a", "p", "h")) and 1 <= hour <= 11:
            # Assumption: with no am/pm, this case happens in the evening.
            hour += 12
            assumed_pm = True

        time = case_date.replace(hour=hour, minute=minute)
        if hour < 5:
            time += timedelta(days=1)
        after = line[match.end():match.end() + 2]
        approximate = bool(tilde) or word_before in APPROX_CUES or suffix == "ish" or "?" in after
        return time, approximate, assumed_pm, match.group(0).strip()
    return None


def source_name(file_path):
    """'roommate interview transcript.txt' -> 'roommate interview transcript'."""
    return os.path.splitext(os.path.basename(file_path))[0].replace("_", " ").lower()


def extract_mentions(file_path, case_date):
    """Every line of a document that mentions a time, clothing or a vehicle."""
    mentions = []
    if file_path.lower().endswith(".pdf"):
        lines = pdf_lines(file_path)  # (page, text) pairs
    else:
        with open(file_path, "r", errors="replace") as f:
            lines = [(None, line) for line in f.read().splitlines()]
    # Line numbers restart on every PDF page, so "page 2, line 4" means line 4 of page 2.
    line_number, last_page = 0, None
    for page, line in lines:
        line_number = line_number + 1 if page == last_page else 1
        last_page = page
        text = line.strip()
        if not text or text.startswith("["):
            continue
        found_time = find_time(text, case_date)
        clothing = find_clothing(text)
        vehicle = find_vehicle(text)
        if not (found_time or clothing or vehicle):
            continue
        mentions.append({
            "time": found_time[0] if found_time else None,
            "approximate": found_time[1] if found_time else False,
            "assumed_pm": found_time[2] if found_time else False,
            "time_as_written": found_time[3] if found_time else "",
            "clothing": clothing,
            "vehicle": vehicle,
            "text": text,
            "source": source_name(file_path),
            "source_file": file_path,
            "line": line_number,
            "page": page,
        })
    return mentions
