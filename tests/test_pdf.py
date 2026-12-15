"""PDF reading: text PDFs are read with page numbers, scans and broken files are reported, not crashed on."""
from datetime import datetime

import pytest

reportlab = pytest.importorskip("reportlab")
from reportlab.pdfgen import canvas

from detect import describe_file
from extract import extract_mentions


def make_pdf(path, pages):
    """Writes a PDF where each item in pages is a list of lines for that page."""
    c = canvas.Canvas(str(path))
    for lines in pages:
        y = 760
        for line in lines:
            c.drawString(60, y, line)
            y -= 16
        c.showPage()
    c.save()


def test_text_pdf_is_a_document(tmp_path):
    pdf = tmp_path / "statement.pdf"
    make_pdf(pdf, [["Interview notes"], ["He left at 9:30 pm."]])
    kind, note = describe_file(str(pdf))
    assert kind == "document"
    assert "2 pages" in note


def test_pdf_mentions_keep_page_and_line(tmp_path):
    pdf = tmp_path / "statement.pdf"
    make_pdf(pdf, [["Interview notes", "Nothing useful here."],
                   ["Some filler.", "She saw him at 9:30 pm in a red hoodie."]])
    mentions = extract_mentions(str(pdf), datetime(2026, 3, 14))
    assert len(mentions) == 1
    m = mentions[0]
    assert (m["page"], m["line"]) == (2, 2)  # line counts restart on each page
    assert m["time"].hour == 21 and m["time"].minute == 30
    assert m["clothing"] == "red hoodie"


def test_pdf_with_no_text_is_reported_as_scan(tmp_path):
    pdf = tmp_path / "scan.pdf"
    make_pdf(pdf, [[]])  # a page with nothing written on it, like a scanned image
    kind, note = describe_file(str(pdf))
    assert kind == "not supported yet"
    assert "no text found" in note


def test_broken_pdf_does_not_crash(tmp_path):
    pdf = tmp_path / "broken.pdf"
    pdf.write_bytes(b"%PDF-1.4 this file was cut off")
    kind, note = describe_file(str(pdf))
    assert kind == "unreadable file"


def test_text_files_have_no_page(tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("Saw him at 9:30 pm.\n")
    m = extract_mentions(str(txt), datetime(2026, 3, 14))[0]
    assert m["page"] is None and m["line"] == 1
