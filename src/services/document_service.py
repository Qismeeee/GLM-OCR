"""Document service — application layer for document operations."""

import logging
from pathlib import Path

from fastapi import UploadFile

from src.config.constants import SUPPORTED_EXTENSIONS
from src.config.settings import settings
from src.core.document_processor import DocumentProcessor
from src.models.domain import FileInfo, ParsedResult
from src.models.requests import ParseRequest
from src.models.responses import (
    ClearResponse,
    DocumentListResponse,
    DocumentResponse,
    ParseResponse,
)
from src.services.storage_service import StorageService
from src.utils.exceptions import FileTooLargeError, UnsupportedFileTypeError

logger = logging.getLogger(__name__)


class DocumentService:
    """Application-layer service coordinating upload, parse, and storage."""

    def __init__(self, ocr_engine):
        self.storage = StorageService()
        self.ocr_engine = ocr_engine
        self.processor = DocumentProcessor(
            ocr_engine=self.ocr_engine,
            storage=self.storage,
        )
        logger.info("DocumentService initialized")

    async def upload_document(self, file: UploadFile) -> DocumentResponse:
        logger.info(f"Upload request: {file.filename}")

        await self._validate_file_size(file)
        self._validate_file_type(file.filename)

        file_info = await self.storage.save_upload(file)

        return DocumentResponse(
            doc_id=file_info.doc_id,
            file_name=file_info.file_name,
            file_size=file_info.file_size,
            status=file_info.status,
            uploaded_at=file_info.uploaded_at,
        )

    async def parse_document(self, request: ParseRequest) -> ParseResponse:
        doc_id = request.doc_id
        task = request.task

        logger.info(f"Parse request: {doc_id}, task={task}")

        upload_path = self.storage.get_upload_path(doc_id)
        uploads = self.storage.list_uploads()
        file_info = next((f for f in uploads if f.doc_id == doc_id), None)

        if not file_info:
            file_info = FileInfo(
                doc_id=doc_id,
                file_name=upload_path.name,
                file_path=str(upload_path),
                file_size=upload_path.stat().st_size,
                file_type=upload_path.suffix.lower(),
            )

        parsed_result = self.processor.process_document(file_info, task=task)

        return ParseResponse(
            status="success",
            doc_id=parsed_result.doc_id,
            file_name=parsed_result.file_name,
            content=parsed_result.content,
            pages=[p.to_dict() for p in parsed_result.pages],
            total_pages=parsed_result.total_pages,
            tables=parsed_result.tables,
            processing_time=parsed_result.processing_time,
            confidence=parsed_result.confidence,
            processed_at=parsed_result.processed_at,
        )

    def list_documents(self) -> DocumentListResponse:
        uploads = self.storage.list_uploads()
        return DocumentListResponse(
            total=len(uploads),
            documents=[f.to_dict() for f in uploads],
        )

    def get_result(self, doc_id: str) -> ParsedResult:
        return self.storage.load_result(doc_id)

    def clear_all_documents(self) -> ClearResponse:
        deleted_count = self.storage.clear_all()
        return ClearResponse(
            deleted_count=deleted_count,
            message=f"Successfully cleared {deleted_count} files",
        )

    async def _validate_file_size(self, file: UploadFile) -> None:
        chunk = await file.read(settings.max_file_size_bytes + 1)
        size = len(chunk)
        await file.seek(0)

        if size > settings.max_file_size_bytes:
            raise FileTooLargeError(
                f"File size ({size} bytes) exceeds limit ({settings.MAX_FILE_SIZE_MB}MB)"
            )

    @staticmethod
    def _validate_file_type(filename: str) -> None:
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"File type {ext} not supported. "
                f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )
