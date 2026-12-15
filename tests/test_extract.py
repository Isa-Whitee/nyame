"""Layer 2b: times, clothing and vehicles pulled out of plain English."""
from datetime import datetime

import pytest

from extract import find_time

DAY = datetime(2026, 3, 14)


@pytest.mark.parametrize("sentence, hour, minute", [
    ("like 830? maybe 8:45 i dunno", 20, 30),
    ("jordan left around 9:30. blue work jacket.", 21, 30),     # the period once hid this time
    ("14 March 2026 ~10pm NORTHSIDE FUEL cam", 22, 0),
    ("States he left at 1945 hrs and did not return.", 19, 45),
    ("Jordan clocked out at 9:38 pm.", 21, 38),
    ("A: 11ish", 23, 0),
])
def test_finds_times_in_sentences(sentence, hour, minute):
    time, *_ = find_time(sentence, DAY)
    assert (time.hour, time.minute) == (hour, minute)


@pytest.mark.parametrize("sentence", [
    "maybe twenty minutes later things went quiet",
    "maybe 20 minutes later",
    "Keycard log shows card 0042",
    "young guy paid cash at pump 4",
    "jordan h 24yo 5ft10ish brwn hair",
    "car = grey civic 2012??",
    "Taken: March 17, 2026",
])
def test_numbers_that_are_not_times(sentence):
    assert find_time(sentence, DAY) is None


def test_after_midnight_with_hrs():
    time, approximate, *_ = find_time("sun 3/15 approx 0014 hrs last ping", DAY)
    assert time == datetime(2026, 3, 15, 0, 14) and approximate
