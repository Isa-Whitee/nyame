"""Claude as the analyst, tested with a stand-in client: no network, no key needed."""
from types import SimpleNamespace

import ai
from workspace import case_from_ai


class FakeStream:
    def __init__(self, chunks):
        self.text_stream = iter(chunks)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        return SimpleNamespace(stop_reason="end_turn")


class FakeMessages:
    def __init__(self):
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        reading = ai.CaseReading(kind="homicide", title="Homicide of Elena Voss", subject="Elena Voss",
                                 summary="Found dead on Saturday morning.", key_people=["Marcus Bell"],
                                 open_questions=["Who used card 0042 at 9:05 PM?"], confidence=0.9,
                                 evidence=[ai.Evidence(quote="found deceased", source="case_summary · line 6")])
        return SimpleNamespace(stop_reason="end_turn", parsed_output=reading)

    def stream(self, **kwargs):
        self.calls.append(kwargs)
        return FakeStream(["Marcus Bell ", "left at 7:45 PM [export_17 · row 3]."])


def fake_client():
    messages = FakeMessages()
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_read_case_sends_sources_and_asks_for_structure():
    client, messages = fake_client()
    reading = ai.read_case([("She was found deceased.", "case_summary · line 6")], api=client)
    call = messages.calls[0]
    assert call["model"] == ai.MODEL and call["output_format"] is ai.CaseReading
    assert "[case_summary · line 6] She was found deceased." in call["messages"][0]["content"]
    assert reading.title == "Homicide of Elena Voss"


def test_claude_reading_becomes_the_case_at_the_centre():
    client, _ = fake_client()
    case = case_from_ai(ai.read_case([("x", "y")], api=client))
    assert case["kind"] == "homicide" and case["by"] == "Claude"
    assert case["evidence"][0][2] == "case_summary · line 6"


def test_ask_streams_and_caches_the_files():
    client, messages = fake_client()
    answer = "".join(ai.ask("When did Marcus leave?", [], "Records: ...", api=client))
    assert answer == "Marcus Bell left at 7:45 PM [export_17 · row 3]."
    system = messages.calls[0]["system"]
    assert system[1]["cache_control"] == {"type": "ephemeral"} and "Records: ..." in system[1]["text"]


def test_material_says_when_it_is_cut():
    text = ai.material([("a" * 50, "s1"), ("b" * 50, "s2"), ("c" * 50, "s3")], limit=120)
    assert "[s1]" in text and "more lines not included" in text
