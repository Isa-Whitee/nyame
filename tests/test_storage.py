"""Saving and loading workspaces. Runs on SQLite; the same code talks to PostgreSQL through DATABASE_URL."""
import pandas as pd

import storage


def test_round_trip(tmp_path):
    url = f"sqlite:///{tmp_path / 'nyame.db'}"
    datasets = {
        "orders": {"kind": "table", "source": "orders.csv", "note": "3 rows", "parent": None, "steps": [],
                   "frame": pd.DataFrame({"id": [1, 2, 3], "when": pd.to_datetime(["2026-01-01", "2026-01-02", None]),
                                          "who": ["Ana", None, "Bo"], "amount": [1.5, 2.0, None]})},
        "orders · cleaned": {"kind": "table", "source": "orders", "note": "", "parent": "orders",
                             "steps": [{"op": "filter", "column": "id", "operator": ">", "value": "1"}],
                             "frame": pd.DataFrame({"id": [2, 3]})},
    }
    wid = storage.save_workspace("test", datasets, url)
    listed = storage.list_workspaces(url)
    assert listed[0]["name"] == "test" and listed[0]["tables"] == 2 and listed[0]["rows"] == 5
    back = storage.load_workspace(wid, url)
    assert list(back) == list(datasets)
    pd.testing.assert_frame_equal(back["orders"]["frame"], datasets["orders"]["frame"], check_dtype=False)
    assert back["orders · cleaned"]["steps"] == datasets["orders · cleaned"]["steps"]
    assert back["orders · cleaned"]["parent"] == "orders"
    storage.delete_workspace(wid, url)
    assert storage.list_workspaces(url) == []


def test_wide_tables_stay_under_the_parameter_limit(tmp_path):
    url = f"sqlite:///{tmp_path / 'wide.db'}"
    frame = pd.DataFrame({f"c{i}": range(3000) for i in range(40)})
    wid = storage.save_workspace("wide", {"w": {"kind": "table", "frame": frame}}, url)
    assert len(storage.load_workspace(wid, url)["w"]["frame"]) == 3000
