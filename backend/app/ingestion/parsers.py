"""File-type dispatcher for user-uploaded documents.

Unlike sec2md (which understands SEC filings' HTML structure — Items,
XBRL tags, page-anchored sections), these parsers only know how to pull
plain text out of arbitrary user files. No section-awareness, no
guaranteed "Item 7"-style structure — just (page_number, text) pairs.
This is the accepted quality regression named in the changeover plan.
"""

from pathlib import Path

from pypdf import PdfReader
from docx import Document as DocxDocument


class UnsupportedFileType(Exception):
    pass


def parse_pdf(file_bytes: bytes) -> list[tuple[int, str]]:
    """Returns [(page_number, text), ...], 1-indexed pages."""
    import io

    reader = PdfReader(io.BytesIO(file_bytes))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append((i, text))
    return pages


def parse_docx(file_bytes: bytes) -> list[tuple[int, str]]:
    """DOCX has no native page concept (pagination is a rendering-time
    property, not stored in the file) — everything is page 1. Citations
    for DOCX uploads will not include a page number; this is a known,
    accepted gap for this file type specifically."""
    import io

    doc = DocxDocument(io.BytesIO(file_bytes))
    full_text = "\n\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(1, full_text)]

def parse_text(file_bytes: bytes) -> list[tuple[int, str]]:
    """TXT/MD — no page concept either, same as DOCX.

    Detects a UTF-16 BOM (common when a file was saved via Windows
    PowerShell's Out-File, which defaults to UTF-16LE) and decodes
    accordingly. Uses the generic "utf-16" codec (not "utf-16-le"/"utf-16-be"
    explicitly) specifically because only the generic codec consumes the
    BOM bytes as a marker -- the explicit-endianness codecs decode the BOM
    into a literal U+FEFF character left sitting in the text, confirmed via
    a real chunk that had one.
    """
    if file_bytes[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = file_bytes.decode("utf-16", errors="replace")
    elif file_bytes.startswith(b"\xef\xbb\xbf"):
        text = file_bytes.decode("utf-8-sig", errors="replace")
    else:
        text = file_bytes.decode("utf-8", errors="replace")
    return [(1, text)]


_PARSERS = {
    "application/pdf": parse_pdf,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": parse_docx,
    "text/plain": parse_text,
    "text/markdown": parse_text,
}


def parse_file(content_type: str, file_bytes: bytes) -> list[tuple[int, str]]:
    """Dispatches to the right parser by content type. Raises
    UnsupportedFileType for anything not in the allowlist — matches the
    same ALLOWED_CONTENT_TYPES already enforced at upload time in
    documents.py, so this should never actually trigger in practice,
    but it's a real guard, not just a comment."""
    parser = _PARSERS.get(content_type)
    if parser is None:
        raise UnsupportedFileType(f"No parser for content type: {content_type}")
    pages = parser(file_bytes)
    # Postgres text/JSONB columns reject NUL bytes outright regardless of
    # source — strip them here as a safety net beyond the UTF-16 handling
    # in parse_text specifically.
    return [(page_num, text.replace("\x00", "")) for page_num, text in pages]