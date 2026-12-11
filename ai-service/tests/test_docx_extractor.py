"""Tests for DocxExtractor and DocumentExtractor."""

import io
import sys
import types
import zipfile
from unittest.mock import MagicMock, patch

import pytest

# Stub PDF libs so DocumentExtractor can be imported cleanly in any env
for _mod_name, _attrs in [
    ("pdfplumber", {"open": MagicMock()}),
    ("PyPDF2", {"PdfReader": MagicMock()}),
]:
    if _mod_name not in sys.modules:
        _m = types.ModuleType(_mod_name)
        for _k, _v in _attrs.items():
            setattr(_m, _k, _v)
        sys.modules[_mod_name] = _m

from app.core.file_validator import FileType
from app.services.document_extractor import DocumentExtractor
from app.services.docx_extractor import DocxExtractor


def _build_docx(
    paragraphs: list[str],
    header_lines: list[str] | None = None,
    include_document_xml: bool = True,
) -> bytes:
    """Build a minimal valid OOXML DOCX archive in memory."""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def _xml_for_lines(lines: list[str]) -> str:
        body = "".join(
            f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines
        )
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<w:document xmlns:w="{ns}"><w:body>{body}</w:body></w:document>'
        )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        if include_document_xml:
            zf.writestr("word/document.xml", _xml_for_lines(paragraphs))
        if header_lines:
            zf.writestr("word/header1.xml", _xml_for_lines(header_lines))
    return buf.getvalue()


class TestDocxExtractor:
    def test_extracts_paragraphs_cleanly(self):
        docx_bytes = _build_docx(["Alex Mercer", "alex@example.com", "SKILLS", "Python, Go"])
        text = DocxExtractor.extract(docx_bytes)
        assert "Alex Mercer" in text
        assert "alex@example.com" in text
        assert "Python, Go" in text

    def test_extracts_header_and_body(self):
        docx_bytes = _build_docx(
            paragraphs=["SUMMARY", "Backend engineer"],
            header_lines=["Alex Mercer"],
        )
        text = DocxExtractor.extract(docx_bytes)
        assert text.startswith("Alex Mercer")
        assert "Backend engineer" in text

    def test_empty_bytes_returns_empty_string(self):
        assert DocxExtractor.extract(b"") == ""

    def test_corrupted_zip_returns_empty_string(self):
        assert DocxExtractor.extract(b"PK\x03\x04corrupted_not_a_zip") == ""

    def test_zip_without_document_xml_returns_empty_string(self):
        docx_bytes = _build_docx([], include_document_xml=False)
        assert DocxExtractor.extract(docx_bytes) == ""

    def test_malformed_xml_returns_empty_string(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("word/document.xml", "<w:document><unclosed>")
        assert DocxExtractor.extract(buf.getvalue()) == ""


class TestDocumentExtractorDispatch:
    def test_dispatches_docx(self):
        docx_bytes = _build_docx(["Jane Doe", "Python developer"])
        text = DocumentExtractor.extract(docx_bytes, FileType.DOCX)
        assert "Jane Doe" in text

    def test_dispatches_pdf(self):
        with patch("app.services.document_extractor.PdfExtractor.extract", return_value="PDF text") as mock_pdf:
            text = DocumentExtractor.extract(b"%PDF-1.4 dummy", FileType.PDF)
        mock_pdf.assert_called_once()
        assert text == "PDF text"

    def test_unsupported_type_raises_value_error(self):
        with pytest.raises(ValueError, match="Unsupported document file type"):
            DocumentExtractor.extract(b"123", FileType.UNKNOWN)
