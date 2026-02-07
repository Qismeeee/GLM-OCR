"""File management endpoints (optional, for compatibility with reference API)."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import get_document_service
from src.services.document_service import DocumentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/files", tags=["Files"])


@router.get("/status/{file_id}")
def check_file_status(
    file_id: str,
    service: DocumentService = Depends(get_document_service)
):
    """Check file processing status."""
    try:
        uploads = service.list_documents().documents
        file = next((f for f in uploads if f["doc_id"] == file_id), None)
        
        if not file:
            raise HTTPException(status_code=404, detail="File not found")
        
        return {
            "file_id": file_id,
            "status": file.get("status", "unknown"),
            "error_message": file.get("error_message")
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
def list_files(
    service: DocumentService = Depends(get_document_service)
):
    """Get file list (alias for /documents/list)."""
    try:
        result = service.list_documents()
        return {
            "total": result.total,
            "files": result.documents
        }
    except Exception as e:
        logger.error(f"List failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/clean")
def clean_files(
    service: DocumentService = Depends(get_document_service)
):
    """Delete file list (alias for /documents/clear)."""
    try:
        result = service.clear_all_documents()
        return {
            "deleted_count": result.deleted_count,
            "message": result.message
        }
    except Exception as e:
        logger.error(f"Clean failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
