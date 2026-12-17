"""Maintenance intelligence on the synthetic water plant: it should find the three stories hidden in it."""
import os

import pandas as pd

from case import read_case
from intake import day_comes_first, read_any
from maintenance import analyze
from web import CASE_ID, build_web, topic_candidates

PLANT = "data/raw/maintenance_MOCK-M01"


def load(folder):
    out = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            for r in read_any(name, open(path, "rb").read()):
                out[r["name"]] = r
    return out


def test_uk_dates_are_read_day_first():
    assert day_comes_first(pd.Series(["08/01/2025 11:15", "13/01/2025 09:00"]))
    assert not day_comes_first(pd.Series(["01/13/2025", "02/01/2025"]))
    frame = load(PLANT)["work_orders"]["frame"]
    assert frame["Date Raised"].iloc[0] == pd.Timestamp("2025-01-08 11:15")


def test_the_pump_with_repeat_bearing_failures_is_the_top_risk():
    report = analyze(load(PLANT))
    top = report["assets"].iloc[0]
    assert top["asset"] == "P-101A"
    assert top["top failure"] == "bearing failure"
    assert top["repeat failures"] >= 3
    assert top["alarms last 90d"] > 0


def test_every_spelling_lands_on_one_asset():
    report = analyze(load(PLANT))
    assert len(report["assets"]) == 18
    pump = next(r for r in report["matched"] if r["matched to"] == "P-101A")
    assert "PMP-0101-A" in pump["spellings"] and "P101A_VIB_HI" in pump["spellings"]


def test_findings_name_the_compressor_that_keeps_tripping():
    findings = " ".join(analyze(load(PLANT))["findings"])
    assert "C-2" in findings and "high temperature trip" in findings


def test_the_plant_reads_as_an_equipment_failure_at_the_centre():
    datasets = load(PLANT)
    case = read_case(datasets, analyze(datasets))
    assert case["kind"] == "equipment failure" and case["subject"] == "P-101A"
    web = build_web(datasets, case)
    assert topic_candidates(web)[0] == CASE_ID
    assert len([n for n in web.nodes.values() if n["group"] == "equipment"]) == 18


def test_no_work_orders_no_report():
    assert analyze({"t": {"kind": "table", "frame": pd.DataFrame({"a": [1, 2]})}}) is None
