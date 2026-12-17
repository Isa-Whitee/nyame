"""Fuzzy matching: the same equipment, written different ways, is one thing; different things stay apart."""
import pytest

from fuzzy import canonical_tag, find_tags, match_references, match_report


@pytest.mark.parametrize("written", ["P-101A", "Pump 101A", "PMP-0101-A", "pump no. 101 a", "P101A", "P101A_VIB_HI",
                                     "raw water pump 101A"])
def test_one_pump_many_spellings(written):
    assert canonical_tag(written) == "P-101A"


@pytest.mark.parametrize("written,tag", [("Compressor #2", "C-2"), ("COMP-02", "C-2"), ("HX-04", "E-4"),
                                         ("heat exchanger 4", "E-4"), ("FAN-012-B", "F-12B"), ("Motor 7", "M-7")])
def test_other_equipment(written, tag):
    assert canonical_tag(written) == tag


@pytest.mark.parametrize("not_a_tag", ["card 0042", "MOCK-117", "Room 101", "a 3 day job", "f 7", "Harlow Books"])
def test_lookalikes_are_left_alone(not_a_tag):
    assert canonical_tag(not_a_tag) is None


def test_tags_in_free_text():
    assert find_tags("Pump 101 A vibrating again; checked P-102 and motor 7.") == ["P-101A", "P-102", "M-7"]


def test_close_spellings_join_and_different_names_dont():
    mapping, method = match_references(["Harlow Water Works", "harlow water works", "Harlow Water-Works ",
                                        "Riverside Plant", "Harlow Water Works"])
    assert mapping["harlow water works"] == mapping["Harlow Water-Works"] == "Harlow Water Works"
    assert mapping["Riverside Plant"] == "Riverside Plant"
    assert method["harlow water works"] == "similar"


def test_report_lists_merged_spellings():
    rows = match_report(["P-101A", "pump 101a", "P101A", "Valve 14"])
    assert rows[0]["matched to"] == "P-101A" and rows[0]["ways written"] == 3
