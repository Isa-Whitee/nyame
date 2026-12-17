"""Pipelines: steps that turn one dataset into another, replayable from a recipe."""
import pandas as pd
import pytest

from pipeline import apply_pipeline, apply_step, describe, geo_columns, profile, search

PEOPLE = pd.DataFrame({"name": ["Ana", "Bo", "Cy", "Bo"], "team": ["red", "blue", "red", "blue"],
                       "score": [90, 70, 85, 70], "notes": ["call 555-201-3344", "", "a@b.co", ""]})
TEAMS = pd.DataFrame({"Team": ["RED", "Blue"], "coach": ["Kofi", "Ama"]})


def run(steps):
    out, log, error = apply_pipeline(PEOPLE, steps, {"teams": TEAMS})
    assert error is None, error
    return out, log


def test_filter_dedupe_sort_and_log():
    out, log = run([{"op": "dedupe"}, {"op": "filter", "column": "score", "operator": "at least", "value": "80"},
                    {"op": "sort", "columns": ["score"], "descending": True}])
    assert out["name"].tolist() == ["Ana", "Cy"]
    assert [l["rows out"] for l in log] == [3, 2, 2]


def test_join_matches_case_insensitively():
    out, _ = run([{"op": "join", "dataset": "teams", "left_on": "team", "right_on": "Team", "how": "left"}])
    assert out.set_index("name")["coach"].to_dict() == {"Ana": "Kofi", "Bo": "Ama", "Cy": "Kofi"}


def test_group_and_derive():
    out, _ = run([{"op": "derive", "name": "double", "formula": "score * 2"},
                  {"op": "group", "by": ["team"], "aggregations": [{"column": "team", "func": "count"},
                                                                   {"column": "double", "func": "sum"}]}])
    assert out.set_index("team")["sum_double"].to_dict() == {"red": 350, "blue": 280}


def test_formulas_cannot_reach_python():
    with pytest.raises(ValueError):
        apply_step(PEOPLE, {"op": "derive", "name": "x", "formula": "score.__class__"}, {})


def test_extract_split_and_pivot():
    out = apply_step(PEOPLE, {"op": "extract", "column": "notes", "kind": "phone", "name": "phone"}, {})
    assert out["phone"].tolist()[0] == "555-201-3344"
    split = apply_step(pd.DataFrame({"full": ["a, b", "c, d"]}), {"op": "split", "column": "full", "separator": ","}, {})
    assert split["full_2"].tolist() == ["b", "d"]
    pivot = apply_step(PEOPLE, {"op": "pivot", "index": ["team"], "columns": "name", "values": "", "func": "count"}, {})
    assert "Bo" in pivot.columns


def test_failing_step_names_itself_and_keeps_earlier_work():
    out, log, error = apply_pipeline(PEOPLE, [{"op": "limit", "n": 2}, {"op": "rename", "column": "nope", "new_name": "x"},
                                              {"op": "cast", "column": "missing", "to": "number"}], {})
    assert error.startswith("Step 3") and len(out) == 2 and len(log) == 2


def test_every_step_describes_itself():
    assert describe({"op": "filter", "column": "a", "operator": "is blank"}) == "Filter: a is blank"


def test_profile_search_and_geo():
    assert profile(PEOPLE).set_index("column").loc["score", "type"] == "number"
    hits = search({"people": PEOPLE}, "bo")
    assert len(hits) == 2 and set(hits["row"]) == {2, 4}
    assert geo_columns(pd.DataFrame({"Latitude": [5.6], "Longitude": [-0.2]})) == ("Latitude", "Longitude")
