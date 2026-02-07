"""FastAPI dependency injection — all state comes from app.state (set in lifespan)."""

import logging
from fastapi import Request

from src.services.document_service import DocumentService

logger = logging.getLogger(__name__)


def get_ocr_engine(request: Request):
    """Get OCR engine from app state (loaded once in lifespan)."""
    engine = getattr(request.app.state, "ocr_engine", None)
    if engine is None:
        raise RuntimeError("OCR engine not initialized. Check startup logs.")
    return engine


def get_document_service(request: Request) -> DocumentService:
    """Get document service (creates per-request with shared engine)."""
    engine = get_ocr_engine(request)
    return DocumentService(ocr_engine=engine)
