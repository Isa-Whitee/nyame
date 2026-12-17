from collections import Counter
import pandas as pd

from web import MAX_RECORDS, build_web
from constellation import index, lead_notes


def test_big_import_shares_budget_without_changing_tables():
    data = {f"source-{i}": {"kind": "table", "frame":pd.DataFrame(
        {"equipment":["Aster Mill"]*5000, "row":range(5000)})} for i in range(20)}
    w = build_web(data)
    counts = Counter(n["group"] for n in w.nodes.values() if n["kind"]=="record")
    assert len(counts)==20 and sum(counts.values()) == MAX_RECORDS
    assert w.total_rows==100000 and len(data["source-0"]["frame"])==5000
    graph=index(w)
    center=max(graph,key=lambda k:len(graph[k]))
    assert len(graph[center])>=125
    neighbor=next(iter(graph[center]))
    assert center in graph[neighbor]
    assert w.nodes[neighbor]["source"] in lead_notes(w,graph,center,[neighbor])
