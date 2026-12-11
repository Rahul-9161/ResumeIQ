"""Unified document text extraction dispatcher for PDF and DOCX files."""

from app.core.file_validator import FileType
from app.services.docx_extractor import DocxExtractor
from app.services.pdf_extractor import PdfExtractor


class DocumentExtractor:
    """Dispatches raw document bytes to the format-specific text extractor."""

    @staticmethod
    def extract(file_bytes: bytes, file_type: FileType) -> str:
        """Extract plain text from supported document formats (PDF, DOCX)."""
        if file_type == FileType.PDF:
            return PdfExtractor.extract(file_bytes)
        if file_type == FileType.DOCX:
            return DocxExtractor.extract(file_bytes)
        raise ValueError(f"Unsupported document file type: {file_type}")
