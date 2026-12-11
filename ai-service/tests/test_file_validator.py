"""
Tests for file_validator — magic-byte detection for PDF and DOCX.

No real PDF/DOCX libraries are needed; we construct minimal valid byte
sequences to test the detection logic in isolation.
"""

import io
import zipfile

from app.core.file_validator import FileType, detect_file_type, is_valid_docx, is_valid_pdf


# ---------------------------------------------------------------------------
# Minimal valid file bytes
# ---------------------------------------------------------------------------

def _make_pdf_bytes(text: str = "hello") -> bytes:
    """Return bytes that start with the PDF magic header."""
    return b"%PDF-1.4 " + text.encode()


def _make_docx_bytes() -> bytes:
    """
    Return a minimal ZIP archive containing the DOCX required member
    'word/document.xml' so detect_file_type correctly identifies it as DOCX.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("[Content_Types].xml", "<Types/>")
    return buf.getvalue()


def _make_zip_bytes() -> bytes:
    """Return a plain ZIP archive (not DOCX — no word/document.xml)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("readme.txt", "not a docx")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF detection
# ---------------------------------------------------------------------------

class TestPdfDetection:
    def test_valid_pdf_magic(self):
        assert detect_file_type(_make_pdf_bytes()) == FileType.PDF

    def test_is_valid_pdf_true(self):
        assert is_valid_pdf(_make_pdf_bytes()) is True

    def test_non_pdf_bytes_rejected(self):
        assert detect_file_type(b"\x00\x01\x02\x03") == FileType.UNKNOWN

    def test_is_valid_pdf_false_for_junk(self):
        assert is_valid_pdf(b"This is not a PDF") is False

    def test_empty_bytes_rejected(self):
        assert detect_file_type(b"") == FileType.UNKNOWN

    def test_partial_magic_rejected(self):
        # Only 3 of 4 magic bytes — should not match
        assert detect_file_type(b"%PD") == FileType.UNKNOWN

    def test_pdf_with_version_header(self):
        assert detect_file_type(b"%PDF-2.0\n...") == FileType.PDF


# ---------------------------------------------------------------------------
# DOCX detection
# ---------------------------------------------------------------------------

class TestDocxDetection:
    def test_valid_docx_detected(self):
        assert detect_file_type(_make_docx_bytes()) == FileType.DOCX

    def test_is_valid_docx_true(self):
        assert is_valid_docx(_make_docx_bytes()) is True

    def test_plain_zip_not_docx(self):
        assert detect_file_type(_make_zip_bytes()) == FileType.UNKNOWN

    def test_is_valid_docx_false_for_plain_zip(self):
        assert is_valid_docx(_make_zip_bytes()) is False

    def test_pdf_not_docx(self):
        assert is_valid_docx(_make_pdf_bytes()) is False


# ---------------------------------------------------------------------------
# Unknown / corrupted files
# ---------------------------------------------------------------------------

class TestUnknownFiles:
    def test_random_bytes(self):
        assert detect_file_type(b"\xDE\xAD\xBE\xEF" * 10) == FileType.UNKNOWN

    def test_text_file(self):
        assert detect_file_type(b"Hello, world!\n") == FileType.UNKNOWN

    def test_png_header(self):
        # PNG magic: 89 50 4E 47
        assert detect_file_type(b"\x89PNG\r\n\x1a\n") == FileType.UNKNOWN

    def test_exe_header(self):
        # EXE / MZ magic
        assert detect_file_type(b"MZ\x90\x00") == FileType.UNKNOWN

