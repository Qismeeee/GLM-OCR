"""Integration tests for API endpoints — uses mock OCR engine."""

import io
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.main import app
from src.models.domain import OCRResult


@pytest.fixture(autouse=True)
def mock_engine():
    """Inject a mock OCR engine into app.state for all tests."""
    engine = MagicMock()
    engine.is_ready.return_value = True
    engine.process_image.return_value = OCRResult(
        text="Mock OCR text",
        confidence=0.95,
        processing_time=1.0,
        tokens_processed=0,
        metadata={"engine": "mock"},
    )
    app.state.ocr_engine = engine
    yield engine
    del app.state.ocr_engine


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


def test_home_endpoint(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["service"] == "GLM-OCR-Service"


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["model_loaded"] is True


def test_upload_document(client):
    file = ("test.png", io.BytesIO(b"fake image data"), "image/png")
    response = client.post("/api/v1/documents/upload", files={"file": file})
    assert response.status_code == 200
    data = response.json()
    assert "doc_id" in data
    assert data["status"] == "pending"


def test_upload_pdf_accepted(client):
    file = ("test.pdf", io.BytesIO(b"fake pdf"), "application/pdf")
    response = client.post("/api/v1/documents/upload", files={"file": file})
    assert response.status_code == 200
    assert response.json()["status"] == "pending"


def test_upload_docx_accepted(client):
    file = ("test.docx", io.BytesIO(b"fake docx"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    response = client.post("/api/v1/documents/upload", files={"file": file})
    assert response.status_code == 200


def test_upload_xlsx_accepted(client):
    file = ("test.xlsx", io.BytesIO(b"fake xlsx"), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response = client.post("/api/v1/documents/upload", files={"file": file})
    assert response.status_code == 200


def test_upload_unsupported_type(client):
    file = ("test.txt", io.BytesIO(b"plain text"), "text/plain")
    response = client.post("/api/v1/documents/upload", files={"file": file})
    assert response.status_code == 415


def test_list_documents(client):
    response = client.get("/api/v1/documents/list")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "documents" in data


def test_clear_documents(client):
    response = client.delete("/api/v1/documents/clear")
    assert response.status_code == 200
    assert "deleted_count" in response.json()


def test_download_nonexistent(client):
    response = client.get("/api/v1/documents/download/nonexistent_id")
    assert response.status_code == 404
