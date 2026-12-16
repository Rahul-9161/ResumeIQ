"""
DOCX text extraction using Python's standard library (zipfile + ElementTree).

Design decision: stdlib OOXML parsing vs adding python-docx
-----------------------------------------------------------
DOCX files are standard ZIP archives containing OOXML files (primarily
`word/document.xml`, plus optional `word/header*.xml` and `word/footer*.xml`).
Extracting paragraph text with `zipfile` + `xml.etree.ElementTree` avoids adding
extra runtime dependencies while cleanly handling paragraphs, tables, tabs,
and line breaks without spawning external processes or writing temp files.
"""

import io
import logging
import xml.etree.ElementTree as ET
import zipfile

logger = logging.getLogger(__name__)

_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_P_TAG = f"{_WORD_NS}p"
_PPR_TAG = f"{_WORD_NS}pPr"
_NUMPR_TAG = f"{_WORD_NS}numPr"
_NUMID_TAG = f"{_WORD_NS}numId"
_VAL_ATTR = f"{_WORD_NS}val"
_T_TAG = f"{_WORD_NS}t"
_TAB_TAG = f"{_WORD_NS}tab"
_BR_TAG = f"{_WORD_NS}br"
_MAX_PART_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb safety cap
_EXISTING_LIST_PREFIX = (
    "•", "-", "*", "●", "○", "◦", "▪", "▫", "‣", "∙", "⁃"
)


class DocxExtractor:
    """Extracts plain text from DOCX bytes."""

    @staticmethod
    def extract(docx_bytes: bytes) -> str:
        """
        Extract text from header, main body, and footer XML entries in a DOCX archive.
        Returns empty string if the payload is not a valid or readable DOCX.
        """
        if not docx_bytes:
            return ""

        try:
            with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
                names = set(zf.namelist())
                if "word/document.xml" not in names:
                    logger.warning("DOCX archive missing word/document.xml")
                    return ""

                header_parts = sorted(
                    n for n in names if n.startswith("word/header") and n.endswith(".xml")
                )
                footer_parts = sorted(
                    n for n in names if n.startswith("word/footer") and n.endswith(".xml")
                )
                ordered_parts = header_parts + ["word/document.xml"] + footer_parts

                paragraphs: list[str] = []
                for part in ordered_parts:
                    info = zf.getinfo(part)
                    if info.file_size > _MAX_PART_UNCOMPRESSED_BYTES:
                        logger.warning(
                            "DOCX entry %s exceeds uncompressed limit (%d bytes)",
                            part,
                            info.file_size,
                        )
                        return ""
                    xml_data = zf.read(part)
                    paragraphs.extend(DocxExtractor._extract_paragraphs(xml_data))

                return "\n".join(paragraphs)
        except (zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
            logger.error("DOCX extraction failed: %s", exc)
            return ""
        except Exception as exc:
            logger.error("Unexpected DOCX extraction error: %s", exc)
            return ""

    @staticmethod
    def _is_list_paragraph(para: ET.Element) -> bool:
        """Return True when OOXML paragraph carries active list numbering (`w:pPr/w:numPr`)."""
        ppr = para.find(_PPR_TAG)
        if ppr is None:
            return False
        num_pr = ppr.find(_NUMPR_TAG)
        if num_pr is None:
            return False
        num_id = num_pr.find(_NUMID_TAG)
        if num_id is not None and num_id.attrib.get(_VAL_ATTR) == "0":
            return False
        return True

    @staticmethod
    def _extract_paragraphs(xml_bytes: bytes) -> list[str]:
        """Extract non-empty lines from OOXML paragraph (`w:p`) elements."""
        root = ET.fromstring(xml_bytes)
        lines: list[str] = []

        for para in root.iter(_P_TAG):
            chunks: list[str] = []
            for elem in para.iter():
                if elem.tag == _T_TAG and elem.text:
                    chunks.append(elem.text)
                elif elem.tag == _TAB_TAG:
                    chunks.append(" ")
                elif elem.tag == _BR_TAG:
                    chunks.append("\n")

            text = "".join(chunks).strip()
            if not text:
                continue
            if DocxExtractor._is_list_paragraph(para) and not text.startswith(_EXISTING_LIST_PREFIX):
                if not (len(text) > 2 and text[0].isdigit() and text[1] in ".)"):
                    text = f"• {text}"
            lines.append(text)

        return lines
