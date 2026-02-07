"""XLSX parser — converts Excel spreadsheets to markdown via openpyxl."""

import logging
from pathlib import Path
from typing import List, Optional

import openpyxl

from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.utils.exceptions import FileProcessingError

logger = logging.getLogger(__name__)


@ParserRegistry.register([".xlsx"])
class XLSXParser:
    """Production Excel parser for Vietnamese banking documents.

    Each worksheet is treated as one page. Cell data is converted to
    markdown tables with proper escaping.
    """

    def parse(self, file_path: str, file_name: str) -> DocumentArtifact:
        path = Path(file_path)
        if not path.exists():
            raise FileProcessingError(f"Excel file not found: {file_path}")

        workbook = None
        try:
            workbook = openpyxl.load_workbook(
                file_path, read_only=True, data_only=True
            )
            sheets = workbook.worksheets
            if not sheets:
                return DocumentArtifact(
                    pages=[PageArtifact(page_index=1, native_text="*Empty workbook*",
                                       metadata={"source": "xlsx_native"})],
                    total_pages=1,
                    metadata={"file_name": file_name, "file_type": ".xlsx"},
                )

            page_artifacts: List[PageArtifact] = []
            for i, sheet in enumerate(sheets):
                md = self._sheet_to_markdown(sheet)
                page_artifacts.append(
                    PageArtifact(
                        page_index=i + 1,
                        native_text=md,
                        metadata={"source": "xlsx_native", "sheet": sheet.title},
                    )
                )

            logger.info(f"[Parse] XLSX: {file_name}, {len(page_artifacts)} sheet(s)")

            return DocumentArtifact(
                pages=page_artifacts,
                total_pages=len(page_artifacts),
                metadata={"file_name": file_name, "file_type": ".xlsx"},
            )

        except FileProcessingError:
            raise
        except Exception as exc:
            raise FileProcessingError(
                f"Failed to parse Excel {file_name}: {exc}"
            ) from exc
        finally:
            if workbook is not None:
                workbook.close()

    def _sheet_to_markdown(self, sheet) -> str:
        raw_rows = self._extract_rows(sheet)
        if not raw_rows:
            return f"# Sheet: {sheet.title}\n\n*Empty sheet*"

        trimmed = self._trim_empty_trailing_rows(raw_rows)
        if not trimmed:
            return f"# Sheet: {sheet.title}\n\n*Empty sheet*"

        col_count = max(len(r) for r in trimmed)
        normalized = [r + [""] * (col_count - len(r)) for r in trimmed]

        headers, data_rows = self._split_header(normalized)

        lines: List[str] = [f"# Sheet: {sheet.title}\n"]
        lines.append("| " + " | ".join(headers) + " |")
        lines.append("| " + " | ".join("---" for _ in headers) + " |")
        for row in data_rows:
            lines.append("| " + " | ".join(row) + " |")

        return "\n".join(lines)

    @staticmethod
    def _extract_rows(sheet) -> List[List[str]]:
        rows: List[List[str]] = []
        for row in sheet.iter_rows(values_only=True):
            rows.append([XLSXParser._cell_to_str(c) for c in row])
        return rows

    @staticmethod
    def _cell_to_str(value) -> str:
        if value is None:
            return ""
        text = str(value).strip()
        text = text.replace("|", "\\|")
        text = text.replace("\n", "<br>").replace("\r", "")
        return text

    @staticmethod
    def _trim_empty_trailing_rows(rows: List[List[str]]) -> List[List[str]]:
        while rows and not any(rows[-1]):
            rows.pop()
        return rows

    @staticmethod
    def _split_header(
        normalized: List[List[str]],
    ) -> tuple:
        first_row = normalized[0]
        has_header = any(
            c and not c.replace(".", "").replace("-", "").replace(",", "").isdigit()
            for c in first_row
        )

        if has_header and len(normalized) > 1:
            return first_row, normalized[1:]

        auto_headers = [f"Column {i + 1}" for i in range(len(first_row))]
        return auto_headers, normalized
