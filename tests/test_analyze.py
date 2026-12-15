"""Case analysis on the example cases: every hidden contradiction is found."""
from datetime import datetime

from analyze import build_case


def kinds(case):
    return sorted(f["kind"] for f in case["flags"])


def test_clean_case_finds_all_hidden_contradictions():
    case = build_case("data/raw/case_MOCK-017", datetime(2026, 3, 14))
    assert kinds(case) == ["Clothing conflict", "Clothing conflict", "Place conflict", "Place conflict", "Time disagreement"]


def test_messy_case_reads_every_file_by_content():
    case = build_case("data/raw/case_MOCK-017_messy", datetime(2026, 3, 14))
    by_kind = {}
    for f in case["files"]:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    assert by_kind == {"document": 6, "empty": 1, "image": 4, "sightings": 1, "tips": 1}
    assert len(case["timeline"]) == 7 and len(case["tips"]) == 6


def test_connections_link_tips_statements_and_sightings():
    case = build_case("data/raw/case_MOCK-017_messy", datetime(2026, 3, 14))
    red = next(c for c in case["connections"] if c["detail"] == "red hoodie")
    assert {e["kind"] for e in red["entries"]} == {"sighting", "tip", "statement"}


def test_homicide_case_catches_the_keycard_contradiction_and_duplicates():
    case = build_case("data/raw/case_MOCK-031_homicide", datetime(2026, 10, 9))
    messages = " ".join(f["message"] for f in case["flags"])
    assert "marcus bell (own statement) says 07:45 PM" in messages and "keycard reader says 09:05 PM" in messages
    assert any("duplicate sighting" in p for p in case["problems"])
