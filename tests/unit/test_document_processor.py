"""Unit tests for DocumentProcessor — multi-format orchestration."""

import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.core.document_processor import DocumentProcessor
from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.models.domain import FileInfo, OCRResult, PageResult, ParsedResult
from src.utils.exceptions import FileProcessingError, UnsupportedFileTypeError


@pytest.fixture
def mock_engine():
    engine = MagicMock()
    engine.is_ready.return_value = True
    engine.process_image.return_value = OCRResult(
        text="OCR extracted text",
        confidence=0.90,
        processing_time=2.0,
        metadata={"engine": "mock"},
    )
    return engine


@pytest.fixture
def mock_storage(tmp_path):
    from src.config import settings
    original_upload = settings.settings.UPLOAD_DIR
    original_parsed = settings.settings.PARSED_DIR
    settings.settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.settings.PARSED_DIR = str(tmp_path / "parsed")

    from src.services.storage_service import StorageService
    storage = StorageService()
    yield storage

    settings.settings.UPLOAD_DIR = original_upload
    settings.settings.PARSED_DIR = original_parsed


@pytest.fixture
def processor(mock_engine, mock_storage):
    return DocumentProcessor(ocr_engine=mock_engine, storage=mock_storage)


class TestDocumentProcessorImageFlow:

    def test_process_image_calls_ocr(self, processor, mock_engine, tmp_path):
        img_path = tmp_path / "test.png"
        img_path.write_bytes(b"fake image")

        file_info = FileInfo(
            doc_id="doc_001",
            file_name="test.png",
            file_path=str(img_path),
            file_size=100,
            file_type=".png",
        )

        result = processor.process_document(file_info)

        assert isinstance(result, ParsedResult)
        assert result.total_pages == 1
        assert result.content == "OCR extracted text"
        assert len(result.pages) == 1
        assert result.pages[0].content == "OCR extracted text"
        mock_engine.process_image.assert_called_once()


class TestDocumentProcessorDOCXFlow:

    def _create_docx(self, path: Path):
        from docx import Document
        doc = Document()
        doc.add_paragraph("Ngân hàng TMCP Việt Nam")
        doc.add_paragraph("Số tiền: 1,000,000 VNĐ")
        doc.save(str(path))

    def test_process_docx_no_ocr(self, processor, mock_engine, tmp_path):
        docx_path = tmp_path / "test.docx"
        self._create_docx(docx_path)

        file_info = FileInfo(
            doc_id="doc_002",
            file_name="test.docx",
            file_path=str(docx_path),
            file_size=5000,
            file_type=".docx",
        )

        result = processor.process_document(file_info)

        assert isinstance(result, ParsedResult)
        assert "Ngân hàng TMCP Việt Nam" in result.content
        assert result.total_pages == 1
        assert result.pages[0].confidence == 1.0
        mock_engine.process_image.assert_not_called()


class TestDocumentProcessorXLSXFlow:

    def _create_xlsx(self, path: Path):
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Transactions"
        ws.append(["Date", "Amount"])
        ws.append(["2026-01-01", "500000"])
        wb.save(str(path))
        wb.close()

    def test_process_xlsx_no_ocr(self, processor, mock_engine, tmp_path):
        xlsx_path = tmp_path / "test.xlsx"
        self._create_xlsx(xlsx_path)

        file_info = FileInfo(
            doc_id="doc_003",
            file_name="test.xlsx",
            file_path=str(xlsx_path),
            file_size=3000,
            file_type=".xlsx",
        )

        result = processor.process_document(file_info)

        assert isinstance(result, ParsedResult)
        assert "Transactions" in result.content
        assert "Date" in result.content
        assert result.total_pages == 1
        mock_engine.process_image.assert_not_called()


class TestDocumentProcessorValidation:

    def test_file_not_found(self, processor):
        file_info = FileInfo(
            doc_id="doc_404",
            file_name="missing.png",
            file_path="/nonexistent/missing.png",
            file_size=100,
            file_type=".png",
        )

        with pytest.raises(FileProcessingError, match="not found"):
            processor.process_document(file_info)

    def test_unsupported_file_type(self, processor, tmp_path):
        txt_path = tmp_path / "test.txt"
        txt_path.write_text("hello")

        file_info = FileInfo(
            doc_id="doc_bad",
            file_name="test.txt",
            file_path=str(txt_path),
            file_size=5,
            file_type=".txt",
        )

        with pytest.raises(UnsupportedFileTypeError):
            processor.process_document(file_info)


class TestDocumentProcessorMultiPage:

    def test_pdf_multi_page(self, processor, mock_engine, tmp_path):
        import fitz
        pdf_path = tmp_path / "multi.pdf"
        doc = fitz.open()
        for i in range(3):
            page = doc.new_page()
            page.insert_text((72, 72), f"Page {i+1} content", fontsize=12)
        doc.save(str(pdf_path))
        doc.close()

        file_info = FileInfo(
            doc_id="doc_multi",
            file_name="multi.pdf",
            file_path=str(pdf_path),
            file_size=10000,
            file_type=".pdf",
        )

        result = processor.process_document(file_info)

        assert result.total_pages == 3
        assert len(result.pages) == 3
        for page in result.pages:
            assert page.content
