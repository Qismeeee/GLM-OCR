"""
Storage service for file management.
Handles upload storage, result storage, and file operations.
"""

import json
import logging
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

from fastapi import UploadFile

from src.config.constants import SUPPORTED_EXTENSIONS
from src.config.settings import settings
from src.models.domain import FileInfo, PageResult, ParsedResult
from src.utils.exceptions import StorageError, DocumentNotFoundError

logger = logging.getLogger(__name__)


class StorageService:
    """
    File storage service.
    
    Responsibilities (SRP):
    - Save uploaded files
    - Save parsed results
    - Retrieve files
    - List and delete files
    
    Design Pattern: Repository pattern for file system operations
    """
    
    def __init__(self):
        """Initialize storage directories."""
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.parsed_dir = Path(settings.PARSED_DIR)
        
        # Create directories if not exist
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.parsed_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Storage initialized: uploads={self.upload_dir}, parsed={self.parsed_dir}")
    
    async def save_upload(self, file: UploadFile, doc_id: Optional[str] = None) -> FileInfo:
        """
        Save uploaded file to storage.
        
        Args:
            file: Uploaded file from FastAPI
            doc_id: Optional document ID (generates if not provided)
        
        Returns:
            FileInfo with file metadata
        
        Raises:
            StorageError: If save operation fails
        """
        if doc_id is None:
            doc_id = self._generate_doc_id()
        
        try:
            # Extract file extension
            file_ext = Path(file.filename).suffix.lower()
            file_path = self.upload_dir / f"{doc_id}{file_ext}"
            
            # Save file
            logger.info(f"Saving upload: {file.filename} -> {file_path.name}")
            
            with file_path.open("wb") as f:
                content = await file.read()
                f.write(content)
            
            file_size = file_path.stat().st_size
            
            file_info = FileInfo(
                doc_id=doc_id,
                file_name=file.filename,
                file_path=str(file_path),
                file_size=file_size,
                file_type=file_ext,
                uploaded_at=datetime.now(),
                status="pending"
            )
            
            # Save metadata
            self._save_metadata(file_info)
            
            logger.info(f"Upload saved: {doc_id}, size={file_size} bytes")
            
            return file_info
            
        except Exception as e:
            logger.error(f"Failed to save upload: {e}")
            raise StorageError(f"Failed to save file: {str(e)}")
    
    def save_result(self, parsed_result: ParsedResult) -> str:
        """
        Save parsed result to JSON file.
        
        Args:
            parsed_result: Parsed document result
        
        Returns:
            Path to saved result file
        
        Raises:
            StorageError: If save fails
        """
        try:
            result_path = self.parsed_dir / f"{parsed_result.doc_id}.json"
            
            logger.info(f"Saving parse result: {result_path.name}")
            
            with result_path.open("w", encoding="utf-8") as f:
                json.dump(parsed_result.to_dict(), f, ensure_ascii=False, indent=2)
            
            logger.info(f"Result saved: {parsed_result.doc_id}")
            
            return str(result_path)
            
        except Exception as e:
            logger.error(f"Failed to save result: {e}")
            raise StorageError(f"Failed to save result: {str(e)}")
    
    def get_upload_path(self, doc_id: str) -> Path:
        """Get upload file path for document ID."""
        for ext in sorted(SUPPORTED_EXTENSIONS):
            path = self.upload_dir / f"{doc_id}{ext}"
            if path.exists():
                return path

        raise DocumentNotFoundError(f"Upload file not found for doc_id: {doc_id}")
    
    def get_result_path(self, doc_id: str) -> Path:
        """Get result file path for document ID."""
        result_path = self.parsed_dir / f"{doc_id}.json"
        
        if not result_path.exists():
            raise DocumentNotFoundError(f"Result file not found for doc_id: {doc_id}")
        
        return result_path
    
    def load_result(self, doc_id: str) -> ParsedResult:
        """
        Load parsed result from JSON file.
        
        Args:
            doc_id: Document ID
        
        Returns:
            ParsedResult object
        
        Raises:
            DocumentNotFoundError: If result not found
        """
        result_path = self.get_result_path(doc_id)
        
        try:
            with result_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            
            pages = [
                PageResult(
                    page_index=p["page_index"],
                    content=p.get("content", ""),
                    tables=p.get("tables", []),
                    confidence=p.get("confidence", 0.0),
                    metadata=p.get("metadata", {}),
                )
                for p in data.get("pages", [])
            ]

            return ParsedResult(
                doc_id=data["doc_id"],
                file_name=data["file_name"],
                content=data["content"],
                tables=data.get("tables", []),
                pages=pages,
                total_pages=data.get("total_pages", 1),
                processed_at=datetime.fromisoformat(data["processed_at"]),
                processing_time=data.get("processing_time", 0.0),
                confidence=data.get("confidence", 0.0),
                metadata=data.get("metadata", {}),
            )
            
        except Exception as e:
            logger.error(f"Failed to load result: {e}")
            raise StorageError(f"Failed to load result: {str(e)}")
    
    def list_uploads(self) -> List[FileInfo]:
        """List all uploaded files."""
        files = []
        
        for file_path in self.upload_dir.glob("*"):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
                # Load metadata if exists
                doc_id = file_path.stem
                metadata_path = self.upload_dir / f"{doc_id}.meta.json"
                
                if metadata_path.exists():
                    try:
                        with metadata_path.open("r") as f:
                            data = json.load(f)
                        
                        files.append(FileInfo(
                            doc_id=data["doc_id"],
                            file_name=data["file_name"],
                            file_path=data["file_path"],
                            file_size=data["file_size"],
                            file_type=data["file_type"],
                            uploaded_at=datetime.fromisoformat(data["uploaded_at"]),
                            status=data.get("status", "pending"),
                            error_message=data.get("error_message")
                        ))
                    except:
                        pass
        
        return sorted(files, key=lambda x: x.uploaded_at, reverse=True)
    
    def clear_all(self) -> int:
        """
        Delete all files from storage.
        
        Returns:
            Number of files deleted
        """
        deleted_count = 0
        
        # Clear uploads
        for file_path in self.upload_dir.glob("*"):
            if file_path.is_file():
                file_path.unlink()
                deleted_count += 1
        
        # Clear parsed results
        for file_path in self.parsed_dir.glob("*"):
            if file_path.is_file():
                file_path.unlink()
                deleted_count += 1
        
        logger.info(f"Cleared {deleted_count} files from storage")
        
        return deleted_count
    
    def _generate_doc_id(self) -> str:
        """Generate unique document ID."""
        return f"doc_{uuid4().hex[:12]}"
    
    def _save_metadata(self, file_info: FileInfo) -> None:
        """Save file metadata as JSON."""
        metadata_path = self.upload_dir / f"{file_info.doc_id}.meta.json"
        
        with metadata_path.open("w", encoding="utf-8") as f:
            json.dump(file_info.to_dict(), f, ensure_ascii=False, indent=2)
    
    def update_file_status(
        self,
        doc_id: str,
        status: str,
        error_message: Optional[str] = None
    ) -> None:
        """Update file processing status."""
        metadata_path = self.upload_dir / f"{doc_id}.meta.json"
        
        if metadata_path.exists():
            with metadata_path.open("r") as f:
                data = json.load(f)
            
            data["status"] = status
            if error_message:
                data["error_message"] = error_message
            
            with metadata_path.open("w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
