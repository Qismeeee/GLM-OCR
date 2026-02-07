"""DOCX parser — native text extraction via python-docx for Vietnamese banking documents."""

import logging
from pathlib import Path
from typing import List
from xml.etree.ElementTree import Element

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.utils.exceptions import FileProcessingError

logger = logging.getLogger(__name__)

_HEADING_PREFIX = {
    0: "# ",
    1: "# ",
    2: "## ",
    3: "### ",
    4: "#### ",
    5: "##### ",
    6: "###### ",
}


def _iter_block_items(parent) -> list:
    body = parent.element.body
    for child in body:
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def _paragraph_has_page_break(paragraph: Paragraph) -> bool:
    for run in paragraph.runs:
        for child in run._element:
            if child.tag == qn("w:br"):
                if child.get(qn("w:type")) == "page":
                    return True
    for child in paragraph._element:
        if child.tag == qn("w:pPr"):
            for sub in child:
                if sub.tag == qn("w:sectPr"):
                    return True
    return False


def _get_cell_text(cell) -> str:
    return "\n".join(p.text for p in cell.paragraphs).strip()


def _table_to_markdown(table: Table) -> str:
    rows = table.rows
    if not rows:
        return ""

    matrix: List[List[str]] = []
    for row in rows:
        matrix.append([_get_cell_text(cell) for cell in row.cells])

    if not matrix:
        return ""

    col_count = max(len(r) for r in matrix)
    for row in matrix:
        while len(row) < col_count:
            row.append("")

    lines: List[str] = []
    header = "| " + " | ".join(matrix[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    lines.append(header)
    lines.append(separator)

    for row in matrix[1:]:
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)


def _format_paragraph(paragraph: Paragraph) -> str:
    text = paragraph.text.strip()
    if not text:
        return ""

    style_name = paragraph.style.name if paragraph.style else ""

    if style_name.startswith("Heading"):
        try:
            level = int(style_name.split()[-1])
        except (ValueError, IndexError):
            level = 1
        prefix = _HEADING_PREFIX.get(level, "# ")
        return prefix + text

    return text


@ParserRegistry.register([".docx"])
class DOCXParser:
    """Production DOCX parser with page-break detection and markdown table conversion.

    Extracts native text directly — no OCR or LibreOffice dependency.
    Preserves Vietnamese diacritics as-is (UTF-8 passthrough).
    """

    def parse(self, file_path: str, file_name: str) -> DocumentArtifact:
        path = Path(file_path)
        if not path.exists():
            raise FileProcessingError(f"DOCX file not found: {file_path}")

        try:
            doc = Document(file_path)
        except Exception as exc:
            raise FileProcessingError(f"Failed to open DOCX {file_name}: {exc}") from exc

        try:
            pages = self._split_into_pages(doc)
            total_pages = len(pages)

            logger.info(f"[Parse] DOCX: {file_name}, {total_pages} page(s)")

            page_artifacts: List[PageArtifact] = []
            for i, page_text in enumerate(pages):
                page_artifacts.append(
                    PageArtifact(
                        page_index=i + 1,
                        native_text=page_text,
                        metadata={"source": "docx_native", "page": i + 1},
                    )
                )

            return DocumentArtifact(
                pages=page_artifacts,
                total_pages=total_pages,
                metadata={
                    "file_name": file_name,
                    "file_type": ".docx",
                },
            )

        except FileProcessingError:
            raise
        except Exception as exc:
            raise FileProcessingError(f"Failed to parse DOCX {file_name}: {exc}") from exc

    def _split_into_pages(self, doc: Document) -> List[str]:
        current_blocks: List[str] = []
        pages: List[str] = []

        for block in _iter_block_items(doc):
            if isinstance(block, Paragraph):
                has_break = _paragraph_has_page_break(block)

                if has_break and current_blocks:
                    pages.append("\n\n".join(b for b in current_blocks if b))
                    current_blocks = []

                formatted = _format_paragraph(block)
                if formatted:
                    current_blocks.append(formatted)

            elif isinstance(block, Table):
                md = _table_to_markdown(block)
                if md:
                    current_blocks.append(md)

        if current_blocks:
            pages.append("\n\n".join(b for b in current_blocks if b))

        if not pages:
            pages.append("")

        return pages
