"""Reading what the files are about."""
import os

import pandas as pd

from case import read_case
from intake import read_any
from web import CASE_ID, build_web, connection_story, topic_candidates


def load(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            for r in read_any(name, open(path, "rb").read()):
                out[r["name"]] = r
    return out


def test_the_bookstore_case_is_a_homicide_of_its_victim():
    case = read_case(load("data/raw/case_MOCK-031_homicide"))
    assert case["kind"] == "homicide"
    assert case["title"] == "Homicide of Elena Voss"     # "She was found deceased" points back to the line before
    assert any("deceased" in phrase or "homicide" in phrase for phrase, _, _ in case["evidence"])


def test_the_missing_cook_is_a_disappearance():
    case = read_case(load("data/raw/case_MOCK-017"))
    assert case["kind"] == "missing person" and case["subject"] == "Jordan Hale"


def test_plain_data_is_not_a_case():
    case = read_case({"flights": {"kind": "table", "frame": pd.DataFrame({"carrier": ["UA", "DL"], "delay": [3, 9]})}})
    assert case["kind"] is None


def test_the_case_sits_at_the_centre_and_links_to_the_victim():
    datasets = load("data/raw/case_MOCK-031_homicide")
    web = build_web(datasets, read_case(datasets))
    assert topic_candidates(web)[0] == CASE_ID
    victim = [e for e in web.edges if e["from"] == CASE_ID and e["label"] == "victim"]
    assert victim and web.nodes[victim[0]["to"]]["label"] == "Elena Voss"
    story = connection_story(web, CASE_ID, "thing:marcus bell")
    assert story["path"][0] == CASE_ID and story["path"][-1] == "thing:marcus bell"
