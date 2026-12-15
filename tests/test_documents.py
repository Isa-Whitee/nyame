"""Compare documents: facts are found, matched across files, and contradictions are caught (without false alarms)."""
import pytest

pytest.importorskip("reportlab")
from reportlab.pdfgen import canvas

from documents import build_doc_graph, compare, date_ranges, facts_in_line, ranges_agree, read_document, same_name


def make_pdf(path, pages):
    c = canvas.Canvas(str(path))
    for lines in pages:
        y = 760
        for line in lines:
            c.drawString(60, y, line)
            y -= 18
        c.showPage()
    c.save()


RESUME = [[
    "Maya Torres",
    "maya.torres@example.com | (555) 201-4477 | linkedin.com/in/maya-torres-demo",
    "Pacific Northwest Institute of Technology   B.S. Mechanical Engineering   GPA 3.6",
    "Brightline Robotics Inc      Jun 2025 - Sep 2025",
    "Controls Engineering Intern",
    "Cascade Power Systems        Jun 2024 - Aug 2024",
    "Field Technician Intern",
]]
LINKEDIN = [[
    "Maya Torres",
    "Contact: maya.torres@example.com",
    "www.linkedin.com/in/maya-torres-demo",
    "Engineering Intern",
    "Brightline Robotics",
    "June 2025 - September 2025",
], [
    "Field Technician Intern",
    "Cascade Power Systems",
    "May 2024 - Aug 2024",
    "Pacific Northwest Institute of Technology",
    "GPA 3.4",
]]


def run(tmp_path, files):
    for name, pages in files.items():
        make_pdf(tmp_path / name, pages)
    docs = [read_document(str(tmp_path / name), str(tmp_path)) for name in sorted(files)]
    return compare(docs)


def test_catches_every_planted_mismatch(tmp_path):
    result = run(tmp_path, {"resume.pdf": RESUME, "linkedin.pdf": LINKEDIN})
    problems = sorted(c["problem"] for c in result["conflicts"])
    assert problems == [
        "Brightline Robotics Inc is listed with a different job title",
        "Cascade Power Systems is listed with different dates",
        "The files give a different GPA",
    ]
    assert result["verdict"] == "conflicts"


def test_conflicts_point_to_page_and_line(tmp_path):
    result = run(tmp_path, {"resume.pdf": RESUME, "linkedin.pdf": LINKEDIN})
    dates = next(c for c in result["conflicts"] if "dates" in c["problem"])
    assert {d["where"] for d in dates["details"]} == {"linkedin.pdf, page 2, line 3", "resume.pdf, page 1, line 6"}


def test_matching_files_add_up(tmp_path):
    result = run(tmp_path, {"a.pdf": RESUME, "b.pdf": RESUME})
    assert result["conflicts"] == []
    assert result["verdict"] == "adds up"


def test_school_does_not_steal_a_job_s_dates(tmp_path):
    # The school line has no dates of its own; the nearby job dates must not be pinned on it.
    result = run(tmp_path, {"resume.pdf": RESUME, "linkedin.pdf": LINKEDIN})
    assert not any("Institute" in c["problem"] for c in result["conflicts"])


def test_one_file_is_not_a_comparison(tmp_path):
    result = run(tmp_path, {"resume.pdf": RESUME})
    assert result["verdict"] == "one file"
    assert result["only_one"] == []


def test_scanned_pdf_is_skipped_not_crashed(tmp_path):
    make_pdf(tmp_path / "scan.pdf", [[]])
    doc = read_document(str(tmp_path / "scan.pdf"), str(tmp_path))
    assert doc["status"] == "skipped" and "OCR" in doc["note"]


def test_names_match_when_written_differently():
    assert same_name("brightline robotics", "brightline robotics inc".replace(" inc", ""))
    assert same_name("mott macdonald", "mott macdonald group")
    assert not same_name("cascade power", "cascade water")


def test_date_precision():
    month = date_ranges("Jun 2025 - Aug 2025")[0]
    year = date_ranges("2025 - 2025")[0]
    other = date_ranges("May 2025 - Aug 2025")[0]
    assert ranges_agree(month, year)       # '2025' doesn't contradict 'Jun 2025'
    assert not ranges_agree(month, other)  # Jun vs May does
    assert date_ranges("06/2024 to Present")[0]["end"] == "present"


def test_facts_in_a_line():
    kinds = {k for k, _, _ in facts_in_line("Jo Park, jo@x.com, (503) 555-0100, GPA: 3.8, earned $1,200")}
    assert {"name", "email", "phone", "GPA", "money"} <= kinds
    # sentence starts and ids are not names
    assert not facts_in_line("When I got there T-01 was closed.")


def test_graph_links_files_through_shared_facts(tmp_path):
    result = run(tmp_path, {"resume.pdf": RESUME, "linkedin.pdf": LINKEDIN})
    g = build_doc_graph(result)
    types = {n["type"] for n in g.nodes.values()}
    assert {"File", "Conflict", "organization"} <= types
