"""Universal intake: any file or pasted text becomes typed tables."""
import io
import json
import sqlite3

import pandas as pd

from intake import find_entities, read_any, read_text, unique_name


def test_csv_gets_real_types_and_banner_is_skipped():
    data = b"[FICTIONAL DATA]\nname,amount,when,active\nAna,\"$1,200\",2026-03-14,yes\nBo,30,2026-03-15,no\nCy,4.5,2026-03-16,yes\n"
    (r,) = read_any("money.csv", data)
    f = r["frame"]
    assert list(f.columns) == ["name", "amount", "when", "active"]
    assert f["amount"].tolist() == [1200, 30, 4.5]
    assert str(f["when"].dtype).startswith("datetime64")
    assert f["active"].tolist() == [True, False, True]


def test_semicolon_and_pipe_files_are_sniffed():
    (r,) = read_any("x.txt", b"a|b|c\n1|2|3\n4|5|6\n")
    assert list(r["frame"].columns) == ["a", "b", "c"] and len(r["frame"]) == 2


def test_json_object_with_lists_becomes_one_dataset_per_list():
    data = json.dumps({"people": [{"id": 1, "home": {"city": "Accra"}}], "cars": [{"plate": "AB-12"}]}).encode()
    results = read_any("bundle.json", data)
    names = {r["name"] for r in results}
    assert names == {"bundle.people", "bundle.cars"}
    people = next(r for r in results if r["name"] == "bundle.people")["frame"]
    assert people.loc[0, "home.city"] == "Accra"


def test_json_lines():
    (r,) = read_any("log.jsonl", b'{"a": 1}\n{"a": 2}\n')
    assert r["frame"]["a"].tolist() == [1, 2]


def test_excel_reads_every_sheet():
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer) as writer:
        pd.DataFrame({"x": [1, 2]}).to_excel(writer, sheet_name="first", index=False)
        pd.DataFrame({"y": ["a"]}).to_excel(writer, sheet_name="second", index=False)
    names = {r["name"] for r in read_any("book.xlsx", buffer.getvalue())}
    assert names == {"book.first", "book.second"}


def test_sqlite_reads_every_table(tmp_path):
    path = tmp_path / "db.sqlite"
    con = sqlite3.connect(path)
    con.execute("create table calls (caller text, minutes int)")
    con.execute("insert into calls values ('555-0100', 4)")
    con.commit()
    con.close()
    (r,) = read_any("db.sqlite", path.read_bytes())
    assert r["name"] == "db.calls" and r["frame"].loc[0, "minutes"] == 4


def test_plain_text_becomes_lines_and_entities():
    text = "Called Maria Lopez at (555) 201-3344 about the $4,500 invoice.\nEmail: maria@example.com on 2026-03-14\n"
    results = read_text("notes.txt", text, ".txt")
    kinds = {r["kind"] for r in results}
    assert kinds == {"document", "entities"}
    entities = next(r for r in results if r["kind"] == "entities")["frame"]
    found = set(zip(entities["kind"], entities["value"]))
    assert {("name", "Maria Lopez"), ("phone", "(555) 201-3344"), ("money", "$4,500"),
            ("email", "maria@example.com"), ("date", "2026-03-14")} <= found


def test_phone_inside_url_is_not_a_phone():
    kinds = [k for k, _ in find_entities("see https://example.com/555-201-3344")]
    assert kinds == ["url"]


def test_broken_and_binary_files_are_reported_not_skipped():
    (broken,) = read_any("bad.json", b"{not json")
    assert broken["kind"] == "file" and "could not be read" in broken["note"]
    (image,) = read_any("photo.png", b"\x89PNG\r\n\x1a\n\x00\x00binary")
    assert image["kind"] == "file" and image["frame"].loc[0, "bytes"] > 0


def test_unique_names():
    assert unique_name("a", {"a": 1, "a (2)": 1}) == "a (3)"


def test_stray_items_in_a_json_list_dont_hide_the_records():
    data = json.dumps({"tips": [{"id": "H-01", "info": "white van"}, {"id": "H-02", "info": "red hoodie"}, "junk"]})
    (r,) = read_any("TIPS.json", data.encode())
    assert list(r["frame"].columns) == ["id", "info"] and len(r["frame"]) == 2
