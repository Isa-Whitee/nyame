"""Layer 4: the link graph, and the page that draws it."""
from datetime import datetime

from analyze import build_case
from graph import build_graph
from graph_view import graph_html, safe_json


def test_graph_links_flags_to_their_events():
    case = build_case("data/raw/case_MOCK-017", datetime(2026, 3, 14))
    g = build_graph(case)
    flag_links = [e for e in g.edges if e["label"] == "involves"]
    assert len(flag_links) == sum(len(f["records"]) for f in case["flags"])
    assert all(e["to"] in g.nodes for e in flag_links)


def test_focus_keeps_only_nearby_things():
    g = build_graph(build_case("data/raw/case_MOCK-017", datetime(2026, 3, 14)))
    small = g.around("detail:red hoodie", 1)
    assert "detail:red hoodie" in small.nodes and len(small.nodes) < len(g.nodes)


def test_graph_page_renders_and_refits_when_shown():
    html = graph_html(build_graph(build_case("data/raw/case_MOCK-017", datetime(2026, 3, 14))))
    assert "new vis.Network" in html and "ResizeObserver" in html


def test_text_from_uploads_cannot_close_the_script_tag():
    assert "</script>" not in safe_json({"label": "</script><script>alert(1)</script>"})
