"""Nyame's sight and the emblem."""
from emblem import emblem_svg, watching_emblem_html
from graph import CaseGraph
from nyame_view import nyame_html


def test_landing_draws_nyame_with_no_data():
    html = nyame_html(None, landing=True)
    assert "drawEyes" in html and "Nothing is hidden from Nyame." in html


def test_uploaded_text_cannot_close_the_script_tag():
    g = CaseGraph()
    g.add_node("a", "</script><script>alert(1)</script>", "Row", "x")
    g.add_node("b", "B", "place", "y")
    g.add_edge("a", "b", "at", "file.csv, line 2")
    html = nyame_html(g, styles={"Row": {"color": "#fff"}, "place": {"color": "#f00"}})
    assert html.count("</script>") == 1 + html.count("<script src")   # only the page's own script tag closes


def test_emblem_eye_can_follow_the_mouse():
    assert 'id="pupil"' in emblem_svg(pupil_id="pupil")
    assert "mousemove" in watching_emblem_html()
