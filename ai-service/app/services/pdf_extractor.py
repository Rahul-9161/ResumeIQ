"""PDF text extraction using pdfplumber with PyPDF2 as fallback."""

import io
import logging
import re

import pdfplumber
import PyPDF2

logger = logging.getLogger(__name__)

# Line-leading bullet representations emitted by PDF engines:
#   - pdfplumber/pdfminer missing glyph CID marker: (cid:127)
#   - PyPDF2 DEL control byte: \x7f
#   - Private Use Area Wingdings/Symbol bullets: \uf0b7, \uf0a7, \uf0d8, \uf076, \uf0fc
#   - Common Unicode bullet glyphs: • ● ○ ◦ ▪ ▫ ‣ ∙ ⁃
_PDF_BULLET_LINE_RE = re.compile(
    r"^[ \t]*(?:\(cid:127\)|[\x7f\u2022\u25cf\u25cb\u25e6\u25aa\u25ab\u2023\u2219\u2043\uf0b7\uf0a7\uf0d8\uf076\uf0fc])[ \t]*(?=\S)",
    re.MULTILINE,
)


def _normalize_extracted_bullets(text: str) -> str:
    """Normalize PDF bullet glyph variants at line starts into canonical '• '."""
    if not text:
        return ""
    return _PDF_BULLET_LINE_RE.sub("• ", text)


class PdfExtractor:
    """Extracts raw text from PDF bytes."""

    @staticmethod
    def extract(pdf_bytes: bytes) -> str:
        """
        Try pdfplumber first (better layout preservation),
        fall back to PyPDF2 for simple text-only PDFs.
        """
        text = PdfExtractor._extract_with_pdfplumber(pdf_bytes)
        if text.strip():
            return _normalize_extracted_bullets(text)

        logger.warning("pdfplumber returned empty text; trying PyPDF2 fallback.")
        return _normalize_extracted_bullets(PdfExtractor._extract_with_pypdf2(pdf_bytes))

    @staticmethod
    def _extract_with_pdfplumber(pdf_bytes: bytes) -> str:
        try:
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                pages_text = []
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        pages_text.append(text)
                return "\n".join(pages_text)
        except Exception as e:
            logger.error("pdfplumber extraction failed: %s", e)
            return ""

    @staticmethod
    def _extract_with_pypdf2(pdf_bytes: bytes) -> str:
        try:
            reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
            return "\n".join(
                page.extract_text() or "" for page in reader.pages
            )
        except Exception as e:
            logger.error("PyPDF2 extraction failed: %s", e)
            return ""
