"""PDF text extraction using pdfplumber with PyPDF2 as fallback."""

import io
import logging

import pdfplumber
import PyPDF2

logger = logging.getLogger(__name__)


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
            return text

        logger.warning("pdfplumber returned empty text; trying PyPDF2 fallback.")
        return PdfExtractor._extract_with_pypdf2(pdf_bytes)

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
