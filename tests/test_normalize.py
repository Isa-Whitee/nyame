"""Layer 2: messy tables become clean records."""
from datetime import datetime

import pytest

from normalize import clothing_key, find_vehicle, load_rows, parse_date, parse_time, standard_name

CASE_DAY = datetime(2026, 3, 14)


@pytest.mark.parametrize("written, hour, minute", [
    ("2pm", 14, 0), ("8:30 PM", 20, 30), ("21:38", 21, 38), ("9:41pm", 21, 41),
    ("10:12p", 22, 12), ("~11pm", 23, 0), ("2026-03-14 14:00", 14, 0),
])
def test_times_written_many_ways(written, hour, minute):
    time, _ = parse_time(written, CASE_DAY)
    assert (time.hour, time.minute) == (hour, minute)


def test_after_midnight_belongs_to_the_next_day():
    time, _ = parse_time("12:14 AM", CASE_DAY)
    assert time == datetime(2026, 3, 15, 0, 14)


def test_approximate_times_are_marked():
    assert parse_time("~11pm", CASE_DAY)[1] is True
    assert parse_time("11pm", CASE_DAY)[1] is False


def test_unreadable_time_returns_none():
    assert parse_time("nite", CASE_DAY) == (None, False)


@pytest.mark.parametrize("written, expected", [
    ("2026-03-16", datetime(2026, 3, 16)), ("3/16", datetime(2026, 3, 16)),
    ("march 18", datetime(2026, 3, 18)), ("", None), ("someday", None),
])
def test_dates_written_many_ways(written, expected):
    assert parse_date(written, CASE_DAY) == expected


def test_messy_column_names_map_to_standard_names():
    assert standard_name("Where") == "place"
    assert standard_name("  Who said ") == "source"
    assert standard_name("from") == "caller"          # was a duplicate-key bug once
    assert standard_name("shoe size") is None


def test_clothing_and_vehicle_are_standardized():
    assert clothing_key("blue jkt") == "blue jacket"
    assert clothing_key("Blue Work Jacket") == "blue jacket"
    assert find_vehicle("walks to grey sedan") == "grey vehicle"
    assert find_vehicle("car = grey civic 2012??") == "grey vehicle"
    assert find_vehicle("heard a car leave") == ""


def test_banner_line_is_skipped_and_extra_fields_reported(tmp_path):
    f = tmp_path / "tips.csv"
    f.write_text("[FICTIONAL BANNER]\nid,tip\nT-1,saw a car,EXTRA\n")
    rows, problems = load_rows(str(f))
    assert rows == [(3, {"id": "T-1", "tip": "saw a car"})]
    assert "extra data" in problems[0]


def test_tab_separated_and_json_files(tmp_path):
    tsv = tmp_path / "a.tsv"
    tsv.write_text("Time\tPlace\n9:41pm\tdiner\n")
    assert load_rows(str(tsv))[0][0][1] == {"Time": "9:41pm", "Place": "diner"}
    js = tmp_path / "b.json"
    js.write_text('{"tips": [{"Tip ID": "H-1"}, "not a record"]}')
    rows, problems = load_rows(str(js))
    assert rows[0][1] == {"Tip ID": "H-1"} and "skipped" in problems[0]
