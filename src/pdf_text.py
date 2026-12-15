"""
Reads the text out of PDF files, one line at a time, remembering which page each line came from.
Works for PDFs that contain real text. Scanned PDFs are just pictures of pages, so they have no
text to read (that needs OCR, which comes later).
"""
from pypdf import PdfReader


def pdf_lines(file_path):
    """Every line of text in the PDF as (page_number, text). Empty list if there is no text."""
    lines = []
    reader = PdfReader(file_path)
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        for line in text.splitlines():
            lines.append((page_number, line))
    return lines


def describe_pdf(file_path):
    """Returns (kind, note) for a PDF, the same way detect.py describes other files."""
    try:
        reader = PdfReader(file_path)
        if reader.is_encrypted:
            return "not supported yet", "password-protected PDF"
        pages = len(reader.pages)
        lines = pdf_lines(file_path)
    except Exception as error:
        return "unreadable file", f"PDF could not be opened ({type(error).__name__})"
    if not any(text.strip() for _, text in lines):
        return "not supported yet", f"scanned PDF ({pages} pages), no text found; reading scans needs OCR"
    return "document", f"PDF, {pages} page{'s' if pages != 1 else ''} of text"
