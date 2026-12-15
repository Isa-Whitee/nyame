"""
Layer 1b: detect.
Works out what each file IS by looking inside it, not at its name.
"""
import os

from normalize import load_rows, standard_name
from pdf_text import describe_pdf

TABLE_TYPES = (".csv", ".tsv", ".json")
TEXT_TYPES = (".txt", ".md", ".text", ".log")
IMAGE_TYPES = (".jpg", ".jpeg", ".png", ".gif", ".heic", ".webp")
LATER_TYPES = {".docx": "Word", ".doc": "Word", ".xlsx": "Excel", ".xls": "Excel",
               ".mp4": "video", ".mov": "video", ".mp3": "audio", ".m4a": "audio", ".wav": "audio"}


def kind_of_table(columns):
    """Decides what a table holds from its column names."""
    standard = {standard_name(c) for c in columns}
    if "tip" in standard:
        return "tips"
    if "time" in standard and standard & {"place", "description", "clothing"}:
        return "sightings"
    return "unknown table"


def looks_like_text(file_path):
    """True if the file reads as plain text, even without a .txt ending."""
    with open(file_path, "rb") as f:
        sample = f.read(2048)
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def describe_file(file_path):
    """Returns (kind, note) for one file."""
    name = file_path.lower()
    extension = os.path.splitext(name)[1]

    if os.path.getsize(file_path) == 0:
        return "empty", "the file is empty"
    if name.endswith(IMAGE_TYPES):
        return "image", "listed; reading images comes in Phase 2"
    if name.endswith(TABLE_TYPES):
        rows, problems = load_rows(file_path)
        if not rows:
            return "unreadable table", "; ".join(problems) or "no rows"
        columns = set()
        for line_number, row in rows:
            columns.update(row.keys())
        kind = kind_of_table(columns)
        note = f"{len(rows)} rows; columns: {', '.join(sorted(columns))}"
        if kind == "unknown table":
            note += " (Nyame doesn't know these columns yet)"
        return kind, note
    if extension == ".pdf":
        return describe_pdf(file_path)
    if extension in LATER_TYPES:
        return "not supported yet", f"{LATER_TYPES[extension]} files come in Phase 2"
    if name.endswith(TEXT_TYPES) or looks_like_text(file_path):
        with open(file_path, "r", errors="replace") as f:
            if f.read().strip() == "":
                return "empty", "only blank space"
        return "document", "plain text: statements, notes or reports"
    return "not supported yet", "Nyame can't read this kind of file"


def inventory(case_folder):
    """Every file in the case folder (and its subfolders) with what Nyame thinks it is."""
    files = []
    for folder, subfolders, names in os.walk(case_folder):
        subfolders[:] = sorted(s for s in subfolders if not s.startswith("."))
        for name in sorted(names):
            if name.startswith("."):
                continue
            path = os.path.join(folder, name)
            kind, note = describe_file(path)
            files.append({"path": path, "name": os.path.relpath(path, case_folder), "kind": kind, "note": note})
    return files


if __name__ == "__main__":
    import sys
    folder = sys.argv[1] if len(sys.argv) > 1 else "data/raw/case_MOCK-017_messy"
    for f in inventory(folder):
        print(f"{f['kind']:<18} {f['name']:<50} {f['note']}")
