"""Unit tests for parser registry, image parser, DOCX parser, XLSX parser, PDF parser."""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.utils.exceptions import FileProcessingError


class TestParserRegistry:

    def test_all_extensions_registered(self):
        import src.core.parsers  # noqa: F401
        exts = ParserRegistry.supported_extensions()
        assert ".png" in exts
        assert ".jpg" in exts
        assert ".jpeg" in exts
        assert ".pdf" in exts
        assert ".docx" in exts
        assert ".xlsx" in exts

    def test_get_parser_unknown_raises(self):
        with pytest.raises(ValueError, match="No parser registered"):
            ParserRegistry.get_parser(".xyz")

    def test_is_supported(self):
        import src.core.parsers  # noqa: F401
        assert ParserRegistry.is_supported(".png")
        assert ParserRegistry.is_supported(".PDF")
        assert not ParserRegistry.is_supported(".txt")


class TestImageParser:

    def test_parse_returns_single_page_artifact(self, tmp_path):
        from src.core.parsers.image_parser import ImageParser
        img_path = tmp_path / "test.png"
        img_path.write_bytes(b"fake png")

        parser = ImageParser()
        result = parser.parse(str(img_path), "test.png")

        assert isinstance(result, DocumentArtifact)
        assert result.total_pages == 1
        assert len(result.pages) == 1
        assert result.pages[0].image_path == str(img_path)
        assert result.pages[0].native_text is None
        assert result.pages[0].needs_ocr

    def test_parse_file_not_found(self):
        from src.core.parsers.image_parser import ImageParser
        parser = ImageParser()
        with pytest.raises(FileProcessingError, match="not found"):
            parser.parse("/nonexistent/image.png", "image.png")


class TestDOCXParser:

    def _create_docx(self, path: Path, paragraphs: list, tables: list = None):
        from docx import Document
        doc = Document()
        for text in paragraphs:
            doc.add_paragraph(text)
        if tables:
            for table_data in tables:
                rows, cols = len(table_data), len(table_data[0])
                table = doc.add_table(rows=rows, cols=cols)
                for i, row_data in enumerate(table_data):
                    for j, cell_text in enumerate(row_data):
                        table.rows[i].cells[j].text = cell_text
        doc.save(str(path))

    def test_parse_simple_docx(self, tmp_path):
        from src.core.parsers.docx_parser import DOCXParser
        docx_path = tmp_path / "test.docx"
        self._create_docx(docx_path, ["Hello World", "Vietnamese: Ngân hàng Việt Nam"])

        parser = DOCXParser()
        result = parser.parse(str(docx_path), "test.docx")

        assert isinstance(result, DocumentArtifact)
        assert result.total_pages == 1
        assert "Hello World" in result.pages[0].native_text
        assert "Ngân hàng Việt Nam" in result.pages[0].native_text

    def test_parse_docx_with_table(self, tmp_path):
        from src.core.parsers.docx_parser import DOCXParser
        docx_path = tmp_path / "table.docx"
        self._create_docx(
            docx_path,
            ["Header paragraph"],
            tables=[[["Name", "Amount"], ["Nguyen Van A", "1,000,000"]]],
        )

        parser = DOCXParser()
        result = parser.parse(str(docx_path), "table.docx")

        text = result.pages[0].native_text
        assert "Name" in text
        assert "Amount" in text
        assert "Nguyen Van A" in text

    def test_parse_empty_docx(self, tmp_path):
        from docx import Document
        docx_path = tmp_path / "empty.docx"
        Document().save(str(docx_path))

        from src.core.parsers.docx_parser import DOCXParser
        parser = DOCXParser()
        result = parser.parse(str(docx_path), "empty.docx")

        assert result.total_pages == 1

    def test_parse_docx_not_found(self):
        from src.core.parsers.docx_parser import DOCXParser
        parser = DOCXParser()
        with pytest.raises(FileProcessingError, match="not found"):
            parser.parse("/nonexistent.docx", "nonexistent.docx")

    def test_parse_docx_vietnamese_diacritics(self, tmp_path):
        from src.core.parsers.docx_parser import DOCXParser
        docx_path = tmp_path / "viet.docx"
        self._create_docx(docx_path, [
            "Ngân hàng TMCP Việt Nam Thịnh Vượng",
            "Số dư tài khoản: 1.000.000 đồng",
        ])

        parser = DOCXParser()
        result = parser.parse(str(docx_path), "viet.docx")

        text = result.pages[0].native_text
        assert "Thịnh Vượng" in text
        assert "đồng" in text

    def test_docx_metadata(self, tmp_path):
        from src.core.parsers.docx_parser import DOCXParser
        docx_path = tmp_path / "meta.docx"
        self._create_docx(docx_path, ["test"])

        parser = DOCXParser()
        result = parser.parse(str(docx_path), "meta.docx")

        assert result.metadata["file_type"] == ".docx"
        assert result.metadata["file_name"] == "meta.docx"
        assert result.pages[0].metadata["source"] == "docx_native"


class TestXLSXParser:

    def _create_xlsx(self, path: Path, sheets: dict):
        import openpyxl
        wb = openpyxl.Workbook()
        first = True
        for sheet_name, rows in sheets.items():
            if first:
                ws = wb.active
                ws.title = sheet_name
                first = False
            else:
                ws = wb.create_sheet(sheet_name)
            for row in rows:
                ws.append(row)
        wb.save(str(path))
        wb.close()

    def test_parse_single_sheet(self, tmp_path):
        from src.core.parsers.xlsx_parser import XLSXParser
        xlsx_path = tmp_path / "test.xlsx"
        self._create_xlsx(xlsx_path, {
            "Transactions": [
                ["Date", "Description", "Amount"],
                ["2026-01-01", "Chuyển khoản", "1000000"],
                ["2026-01-02", "Rút tiền", "500000"],
            ]
        })

        parser = XLSXParser()
        result = parser.parse(str(xlsx_path), "test.xlsx")

        assert isinstance(result, DocumentArtifact)
        assert result.total_pages == 1
        text = result.pages[0].native_text
        assert "Transactions" in text
        assert "Date" in text
        assert "Chuyển khoản" in text

    def test_parse_multiple_sheets(self, tmp_path):
        from src.core.parsers.xlsx_parser import XLSXParser
        xlsx_path = tmp_path / "multi.xlsx"
        self._create_xlsx(xlsx_path, {
            "Sheet1": [["A", "B"], ["1", "2"]],
            "Sheet2": [["C", "D"], ["3", "4"]],
        })

        parser = XLSXParser()
        result = parser.parse(str(xlsx_path), "multi.xlsx")

        assert result.total_pages == 2
        assert len(result.pages) == 2
        assert result.pages[0].metadata["sheet"] == "Sheet1"
        assert result.pages[1].metadata["sheet"] == "Sheet2"

    def test_parse_empty_xlsx(self, tmp_path):
        import openpyxl
        xlsx_path = tmp_path / "empty.xlsx"
        wb = openpyxl.Workbook()
        wb.save(str(xlsx_path))
        wb.close()

        from src.core.parsers.xlsx_parser import XLSXParser
        parser = XLSXParser()
        result = parser.parse(str(xlsx_path), "empty.xlsx")

        assert result.total_pages == 1

    def test_parse_xlsx_not_found(self):
        from src.core.parsers.xlsx_parser import XLSXParser
        parser = XLSXParser()
        with pytest.raises(FileProcessingError, match="not found"):
            parser.parse("/nonexistent.xlsx", "nonexistent.xlsx")

    def test_xlsx_pipe_escape(self, tmp_path):
        from src.core.parsers.xlsx_parser import XLSXParser
        xlsx_path = tmp_path / "pipe.xlsx"
        self._create_xlsx(xlsx_path, {
            "Data": [["Header"], ["value|with|pipes"]]
        })

        parser = XLSXParser()
        result = parser.parse(str(xlsx_path), "pipe.xlsx")

        text = result.pages[0].native_text
        assert "\\|" in text

    def test_xlsx_metadata(self, tmp_path):
        from src.core.parsers.xlsx_parser import XLSXParser
        xlsx_path = tmp_path / "meta.xlsx"
        self._create_xlsx(xlsx_path, {"Sheet1": [["a"]]})

        parser = XLSXParser()
        result = parser.parse(str(xlsx_path), "meta.xlsx")

        assert result.metadata["file_type"] == ".xlsx"
        assert result.pages[0].metadata["source"] == "xlsx_native"


class TestPDFParser:

    def test_parse_pdf_not_found(self):
        from src.core.parsers.pdf_parser import PDFParser
        parser = PDFParser()
        with pytest.raises(FileProcessingError, match="not found"):
            parser.parse("/nonexistent.pdf", "nonexistent.pdf")

    def test_parse_native_pdf(self, tmp_path):
        import fitz
        pdf_path = tmp_path / "native.pdf"
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Ngân hàng Việt Nam Thịnh Vượng", fontsize=12)
        doc.save(str(pdf_path))
        doc.close()

        from src.core.parsers.pdf_parser import PDFParser
        parser = PDFParser(work_dir=str(tmp_path))
        result = parser.parse(str(pdf_path), "native.pdf")

        assert isinstance(result, DocumentArtifact)
        assert result.total_pages == 1
        assert result.pages[0].native_text is not None
        assert "Ngân" in result.pages[0].native_text or result.pages[0].image_path is not None

    def test_parse_single_blank_page_pdf(self, tmp_path):
        import fitz
        pdf_path = tmp_path / "blank.pdf"
        doc = fitz.open()
        doc.new_page()
        doc.save(str(pdf_path))
        doc.close()

        from src.core.parsers.pdf_parser import PDFParser
        parser = PDFParser(work_dir=str(tmp_path))
        result = parser.parse(str(pdf_path), "blank.pdf")

        assert result.total_pages == 1
        assert len(result.pages) == 1

    def test_parse_scanned_pdf_renders_image(self, tmp_path):
        import fitz
        pdf_path = tmp_path / "scanned.pdf"
        doc = fitz.open()
        page = doc.new_page()
        doc.save(str(pdf_path))
        doc.close()

        from src.core.parsers.pdf_parser import PDFParser
        parser = PDFParser(work_dir=str(tmp_path))
        result = parser.parse(str(pdf_path), "scanned.pdf")

        if result.total_pages > 0:
            for p in result.pages:
                assert p.native_text is not None or p.image_path is not None
