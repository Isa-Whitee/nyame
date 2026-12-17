from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from intake import read_any
from investigate import build_index, candidates, lookup, replay, weighted_path
from normalize import parse_date
from review import evidence, run_review, suggest
from review_jobs import submit
from web import Web

ROOT = Path(__file__).resolve().parents[1]


def sample(prefix):
    folder = next(p for p in (ROOT / "data/raw").glob(prefix + "*") if p.is_dir())
    return {
        d["name"]: d
        for f in sorted(folder.iterdir())
        if f.is_file()
        for d in read_any(f.name, f.read_bytes())
    }


def test_shop():
    data = sample("shop_MOCK")
    assert suggest(data) == "Commercial"
    flags = run_review(data, "Commercial")["flags"]
    x = next(x for x in flags if "Line amount" in x["title"])
    assert x["rows"] == [2] and evidence(data, x).iloc[0]["subtotal"] == 285
    assert any("absent from orders" in x["title"] and x["rows"] == [5] for x in flags)
    assert any("Identical" in x["title"] and x["rows"] == [4, 5] for x in flags)
    assert all(x["follow"] for x in flags)


@pytest.mark.parametrize(
    "prefix,mode,expected",
    [
        ("case_MOCK-031", "Case review", "Unclear timing"),
        ("maintenance_MOCK", "Maintenance", "Recurring faults"),
    ],
)
def test_context(prefix, mode, expected):
    data = sample(prefix)
    assert suggest(data) == mode
    flags = run_review(data, mode)["flags"]
    assert any(expected in x["title"] for x in flags)
    assert not any(x["title"] == "Incomplete check" for x in flags)
    if mode == "Case review":
        assert all(x["follow"].endswith("?") for x in flags)


def test_case_override_never_gives_business_actions():
    flags = run_review(sample("shop_MOCK"), "Case review")["flags"]
    assert all(x["follow"].endswith("?") and "stock" not in x["title"].lower() for x in flags)


def test_research_and_worker():
    d = {
        "data": dict(kind="table", source="x", frame=pd.DataFrame({"measurement": list(range(25)) + [10000]}))
    }
    assert suggest(d) == "Research"
    assert submit(d, "Research").result(timeout=8)["flags"][0]["rows"] == [26]


def test_year():
    assert parse_date("2/29", datetime(2024, 1, 1)) == datetime(2024, 2, 29)
    assert parse_date("2/29", datetime(2025, 1, 1)) is None


def test_candidates_and_index():
    data = sample("shop_MOCK")
    rows, stats = candidates(data["orders"]["frame"].customer)
    assert any(r["Row A"] == 1 and r["Row B"] == 3 for r in rows)
    assert stats["compared"] < 15
    assert lookup(build_index(data), "northstar failed")[0][:2] == ("orders", 3)
    assert not lookup(build_index(data), "unknownnomatch")


def test_graph():
    w = Web()
    for n in ["A", "B", "C", "D", "E"]:
        w.nodes[n] = {"kind": "thing"}
    for a, b in [("A", "B"), ("B", "C"), ("A", "D"), ("D", "C"), ("B", "E")]:
        w.link(a, b, "common", "record")
    assert weighted_path(w, "A", "C")[0] == ["A", "D", "C"]


def test_derived_data():
    data = sample("shop_MOCK")
    data["m"] = dict(parent="orders", steps=[dict(op="limit", n=1)])
    data["z"] = dict(parent="m", steps=[dict(op="union", dataset="payments")])
    f, order = replay(data, "z")
    assert len(f) == 6 and order[-1] == "z"
    data["m"]["parent"] = "z"
    with pytest.raises(ValueError):
        replay(data, "z")


def test_paging_and_summary():
    from review import page_rows, summary

    data = {"one": dict(kind="table", source="x", frame=pd.DataFrame({"stock": [0] * 29 + [1]}))}
    report = run_review(data, "Commercial")
    x = next(x for x in report["flags"] if x["title"].startswith("Stock"))
    assert page_rows(x, 3) == [25, 26, 27, 28, 29]
    assert "Reviewer: verified" in summary(report, {0: dict(note="verified")})


def test_duckdb():
    pytest.importorskip("duckdb")
    from investigate import aggregate

    table = aggregate(sample("shop_MOCK")["orders"]["frame"], "status", "subtotal")
    assert table.iloc[0]["records"] == 5


def test_queue_serialization():
    pytest.importorskip("celery")
    from remote_review import compute, pack

    d = sample("shop_MOCK")
    payload = pack(d)
    assert compute(payload, "Commercial")["flags"] == run_review(d, "Commercial")["flags"]
    with pytest.raises(ValueError):
        compute(payload, "Case review")


def test_prose_context():
    for mode, s in [
        ("Commercial", "An unpaid invoice was resolved."),
        ("Case review", "Witness arrived around 9:40."),
    ]:
        data = {"x": dict(source="n.txt", kind="document", frame=pd.DataFrame({"text": [s], "line": [9]}))}
        assert suggest(data) == mode
        assert run_review(data, mode)["flags"]


def test_case_timing_conflict():
    f = pd.DataFrame({"Event ID": ["X", "X"], "timestamp": ["10:15", "11:30"]})
    result = run_review({"x": dict(source="records", kind="table", frame=f)}, "Case review")
    assert any("Several times" in x["title"] for x in result["flags"])
