"""Document API endpoints."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from src.api.dependencies import get_document_service
from src.models.requests import ParseRequest
from src.models.responses import (
    DocumentResponse,
    ParseResponse,
    DocumentListResponse,
    ClearResponse,
    ErrorResponse
)
from src.services.document_service import DocumentService
from src.utils.exceptions import (
    GLMOCRException,
    DocumentNotFoundError,
    FileTooLargeError,
    UnsupportedFileTypeError
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    service: DocumentService = Depends(get_document_service)
):
    """
    Upload a document for OCR processing.
    
    - **file**: Document file (PNG, JPG, PDF)
    - Returns document metadata with doc_id for tracking
    """
    try:
        return await service.upload_document(file)
    except FileTooLargeError as e:
        raise HTTPException(status_code=413, detail=str(e))
    except UnsupportedFileTypeError as e:
        raise HTTPException(status_code=415, detail=str(e))
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@router.post("/parse", response_model=ParseResponse)
async def parse_document(
    request: ParseRequest,
    service: DocumentService = Depends(get_document_service)
):
    """
    Parse an uploaded document with OCR.
    
    - **doc_id**: Document ID from upload
    - **task**: Task type (text, markdown, table)
    - Returns extracted text content
    """
    try:
        return await service.parse_document(request)
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except GLMOCRException as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"Parse failed: {e}")
        raise HTTPException(status_code=500, detail=f"Parse failed: {str(e)}")


@router.get("/list", response_model=DocumentListResponse)
def list_documents(
    service: DocumentService = Depends(get_document_service)
):
    """
    List all uploaded documents.
    
    - Returns list of documents with metadata
    """
    try:
        return service.list_documents()
    except Exception as e:
        logger.error(f"List failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/download/{doc_id}")
def download_result(
    doc_id: str,
    service: DocumentService = Depends(get_document_service)
):
    """
    Download parsed result as JSON.
    
    - **doc_id**: Document ID
    - Returns JSON file with parsed content
    """
    try:
        result = service.get_result(doc_id)
        
        # Return as JSON response
        return JSONResponse(content=result.to_dict())
        
    except DocumentNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Download failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/clear", response_model=ClearResponse)
def clear_documents(
    service: DocumentService = Depends(get_document_service)
):
    """
    Delete all documents and results.
    
    - Returns count of deleted files
    """
    try:
        return service.clear_all_documents()
    except Exception as e:
        logger.error(f"Clear failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))
