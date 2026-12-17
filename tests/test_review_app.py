from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "src/app.py")


@pytest.mark.parametrize(
    "sample,mode", [("shop", "Commercial"), ("case", "Case review"), ("plant", "Maintenance")]
)
def test_ui(sample, mode):
    a = AppTest.from_file(APP, default_timeout=30).run()
    a.switch_page("views/data_in.py").run()
    a.button(key="sample-" + sample).click().run()
    assert not a.exception and a.radio[0].value == mode
    assert len(a.metric) == 4
    next(x for x in [*a.radio, *a.selectbox] if x.label == "Select a flag").set_value(1).run()
    assert not a.exception
    a.radio[0].set_value("General").run()
    assert not a.exception
    if sample != "shop":
        return
    a.switch_page("views/compare.py").run()
    a.text_input[0].set_value("northstar").run()
    assert not a.exception
    for tool in ("Similar labels", "Connection path", "Timeline", "Replay pipeline"):
        a.radio[0].set_value(tool).run()
        assert not a.exception
        if tool == "Similar labels":
            a.selectbox[1].set_value("customer").run()
            next(b for b in a.button if b.label == "Compare labels").click().run()
            assert not a.exception and len(a.dataframe)
    a.switch_page("views/web_page.py").run()
    assert not a.exception


def test_home_shop_and_notes():
    a = AppTest.from_file(APP, default_timeout=30).run()
    next(b for b in a.button if b.label == "PC shop").click().run()
    assert not a.exception
    assert "285.00" in a.session_state["review_report"]["flags"][1]["why"]
    a.text_area[0].set_value("Confirmed order").run()
    a.radio[1].set_value(0).run()
    a.radio[1].set_value(1).run()
    assert a.text_area[0].value == "Confirmed order"


def test_large_background_review():
    import pandas as pd

    a = AppTest.from_file(APP, default_timeout=30).run()
    a.session_state['ws'] = {
        'batch': dict(frame=pd.DataFrame(dict(order_id=range(30000),stock=0)),
                      source='test.csv',kind='table',parent=None,note='',steps=[])
    }
    a.switch_page('views/review_page.py').run()
    if 'review_job' in a.session_state:
        a.session_state['review_job'].result(timeout=10)
        a.run()
    assert not a.exception
    assert a.session_state['review_report']['flags'][0]['count']==30000
    assert a.metric[1].value=='30,000'
