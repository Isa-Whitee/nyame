"""The general engine: any tables, linked and checked for clashes."""
import pytest

from explore import (clock_minutes, default_calendars, default_exclusive, discover_links, find_overlaps, linked_things,
                     load_tables, parse_days, profile_column, schedule_rows)


@pytest.mark.parametrize("text, digits, minutes", [
    ("10:00", False, 600), ("2:30 PM", False, 870), ("9am", False, 540), ("2:00", False, 840),
    ("517", True, 317), ("2359", True, 1439), ("2400", True, 0), ("517", False, None), ("hello", False, None),
])
def test_clock_minutes(text, digits, minutes):
    assert clock_minutes(text, digits=digits) == minutes


@pytest.mark.parametrize("text, days", [
    ("MWF", {"M", "W", "F"}), ("TR", {"T", "R"}), ("TTh", {"T", "R"}), ("Sat", {"S"}),
    ("Tue/Thu", {"T", "R"}), ("Monday, Wednesday", {"M", "W"}), ("hello", set()),
])
def test_parse_days(text, days):
    assert parse_days(text) == days


def test_profiles_columns_by_their_values():
    assert profile_column("Start", ["10:00", "2:30 PM"]) == "time"
    assert profile_column("dep_time", ["517", "1430", "2359"]) == "time (number)"
    assert profile_column("distance", ["517", "1430", "2359"]) == "number"   # a number, not a time
    assert profile_column("faa", ["JFK", "LGA", "EWR"]) == "key"
    assert profile_column("Room", ["SCI 110", "SCI 110", "ENG 204"]) == "thing"
    assert profile_column("Title", ["Thermal Physics", "Linear Algebra"]) == "text"


def write(folder, name, text):
    (folder / name).write_text(text)


@pytest.fixture
def airline_data(tmp_path):
    write(tmp_path, "flights.csv", "carrier,tailnum,sched_dep_time,sched_arr_time\n"
          "UA,N1,800,1000\nUA,N1,900,1100\nUA,,900,1100\nAA,N2,800,1000\n")
    write(tmp_path, "airlines.csv", "carrier,name\nUA,United\nAA,American\nDL,Delta\n")
    write(tmp_path, "planes.csv", "tailnum,model\nN1,A320\nN2,737\nN3,E175\n")
    return tmp_path


def test_discovers_links_between_files(airline_data):
    tables = load_tables(str(airline_data))
    kinds, links = discover_links(tables)
    assert kinds[("flights.csv", "carrier")] == kinds[("airlines.csv", "carrier")]
    assert kinds[("flights.csv", "tailnum")] == kinds[("planes.csv", "tailnum")]
    assert len(links) == 2


def test_join_only_uses_rows_where_the_value_is_unique(airline_data):
    """UA repeats in flights.csv, so it must never pull a tail number from there (the 1,979-clash bug)."""
    tables = load_tables(str(airline_data))
    kinds, _ = discover_links(tables)
    index = linked_things(tables, kinds)
    assert index[("carrier", "ua")] == {}            # airlines.csv's UA row brings no other linked thing
    assert index[("tailnum", "n1")] == {}            # N1's planes row has no linked things either


def test_same_plane_on_two_overlapping_flights_is_a_clash(airline_data):
    tables = load_tables(str(airline_data))
    kinds, _ = discover_links(tables)
    items = schedule_rows(tables, kinds)
    clashes = find_overlaps(items, set(), set(default_exclusive(set(kinds.values()))))
    assert len(clashes) == 1                          # N1 twice; the blank tail number matches nothing
    assert "n1" in clashes[0]["message"]


def test_class_schedule_example():
    tables = load_tables("data/examples/class_schedule")
    kinds, links = discover_links(tables)
    clashes = find_overlaps(schedule_rows(tables, kinds), {"my_plan.csv"}, {"room", "instructor"})
    kinds_found = sorted(c["kind"] for c in clashes)
    assert kinds_found == ["Calendar overlap", "Calendar overlap", "Double-booked"]
    assert "same instructor" in [c for c in clashes if c["kind"] == "Double-booked"][0]["message"]


def test_calendar_guess_matches_whole_words_only():
    assert default_calendars(["my_plan.csv", "planes.csv", "Calendar 2027.json", "mystery.csv"]) == ["my_plan.csv", "Calendar 2027.json"]


def test_lookup_table_names_can_be_joined():
    # A lookup table names each thing once ("Diversified Banks"), with spaces, so it isn't a code-like key,
    # but it still has to join to the table that uses those names.
    from explore import profile_column
    assert profile_column("sub_industry", ["Diversified Banks", "Regional Banks", "Insurance Brokers"]) == "key"
    assert profile_column("notes", ["He left early.", "Nobody saw the car.", "Called back at noon."]) == "text"
