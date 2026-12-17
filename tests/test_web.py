"""The web: one connected picture of everything imported, and the story of any connection."""
import os

import pandas as pd

from head_view import head_html
from intake import read_any
from nebula_view import nebula_html
from web import build_web, connection_story, topic_candidates, when_of

CASE = "data/raw/case_MOCK-031_homicide"


def load_case():
    datasets = {}
    for name in sorted(os.listdir(CASE)):
        path = os.path.join(CASE, name)
        if os.path.isfile(path):
            for r in read_any(name, open(path, "rb").read()):
                datasets[r["name"]] = r
    return datasets


def test_main_topic_is_a_person_or_place_that_reaches_many_files():
    web = build_web(load_case())
    top = [web.nodes[k]["label"] for k in topic_candidates(web)[:3]]
    assert "Marcus Bell" in top
    assert all(web.nodes[k]["group"] not in ("outfit",) for k in topic_candidates(web)[:3])


def test_the_same_thing_in_different_files_is_one_thing():
    web = build_web(load_case())
    linked = {e["from"] for e in web.edges if e["to"] == "thing:harlow books"}
    groups = {web.nodes[k]["group"] for k in linked}
    assert len(groups) >= 2          # a table and the written case summary both point at Harlow Books


def test_story_runs_oldest_first_with_sources():
    web = build_web(load_case())
    topic = "thing:marcus bell"
    story = connection_story(web, topic, "thing:card 0042 (bell) enters")
    assert story["path"][0] == topic and story["path"][-1] == "thing:card 0042 (bell) enters"
    times = [e["when"] for e in story["events"] if e["when"]]
    assert times == sorted(times) and len(times) >= 2
    assert all(e["source"] for e in story["events"])


def test_bare_times_follow_the_days_am_pm_habit():
    ref = pd.Timestamp("2026-10-09").to_pydatetime()
    moment, exact = when_of(["around 8:30 she left"], ref, evening=0.8)
    assert moment.hour == 20 and not exact
    moment, _ = when_of(["2026-10-09 21:47"], ref)
    assert (moment.hour, moment.minute) == (21, 47)


def test_pages_never_let_file_text_close_the_script_tag():
    web = build_web({"t": {"kind": "table", "frame": pd.DataFrame(
        {"who": ["</script><script>alert(1)</script>", "</script><script>alert(1)</script>", "Ana Diaz"],
         "where": ["Accra Mall", "Accra Mall", "Accra Mall"]})}})
    html = nebula_html(web, topic_candidates(web)[0])
    assert html.count("</script>") == 1
    assert head_html().count("</script>") == 1


def test_timestamps_are_times_not_things():
    """A big table's date column must not turn every timestamp into its own dot."""
    frame = pd.DataFrame({"order": [f"WO-{i}" for i in range(300)],
                          "completed": pd.date_range("2025-01-01", periods=300, freq="7h"),
                          "equipment": [f"Pump {i % 5} Station" for i in range(300)]})
    web = build_web({"orders": {"frame": frame, "kind": "table"}})
    groups = {n["group"] for n in web.nodes.values() if n["kind"] == "thing"}
    assert "completed" not in groups
    assert any(n["when"] for n in web.nodes.values() if n["kind"] == "record")
