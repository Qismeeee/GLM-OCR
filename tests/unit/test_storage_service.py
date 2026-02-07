"""Unit tests for Storage Service."""

import pytest
from pathlib import Path
from unittest.mock import AsyncMock

from src.services.storage_service import StorageService
from src.models.domain import ParsedResult


@pytest.fixture
def storage_service(tmp_path):
    """Create storage service with temporary directories."""
    from src.config import settings
    original_upload = settings.settings.UPLOAD_DIR
    original_parsed = settings.settings.PARSED_DIR
    
    settings.settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.settings.PARSED_DIR = str(tmp_path / "parsed")
    
    service = StorageService()
    
    yield service
    
    # Restore
    settings.settings.UPLOAD_DIR = original_upload
    settings.settings.PARSED_DIR = original_parsed


@pytest.mark.asyncio
async def test_save_upload(storage_service):
    """Test saving uploaded file."""
    mock_file = AsyncMock()
    mock_file.filename = "test.png"
    mock_file.read = AsyncMock(return_value=b"fake image data")
    
    file_info = await storage_service.save_upload(mock_file)
    
    assert file_info.doc_id.startswith("doc_")
    assert file_info.file_name == "test.png"
    assert file_info.file_type == ".png"
    assert file_info.status == "pending"


def test_generate_doc_id(storage_service):
    """Test document ID generation."""
    doc_id = storage_service._generate_doc_id()
    
    assert doc_id.startswith("doc_")
    assert len(doc_id) == 16


def test_save_result(storage_service):
    """Test saving parsed result."""
    result = ParsedResult(
        doc_id="test_123",
        file_name="test.png",
        content="Extracted text",
        tables=[],
        processing_time=5.0,
        confidence=0.95
    )
    
    result_path = storage_service.save_result(result)
    
    assert Path(result_path).exists()


def test_clear_all(storage_service):
    """Test clearing all files."""
    (Path(storage_service.upload_dir) / "test1.png").write_text("test")
    (Path(storage_service.parsed_dir) / "test1.json").write_text("{}")
    
    deleted = storage_service.clear_all()
    
    assert deleted >= 2
