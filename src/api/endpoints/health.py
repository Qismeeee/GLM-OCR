"""Health check and monitoring endpoints."""

import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends

from src.api.dependencies import get_ocr_engine
from src.config.settings import settings
from src.models.responses import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])

# Track service start time
SERVICE_START_TIME = time.time()


@router.get("/", response_model=dict)
def home():
    """Service home endpoint."""
    return {
        "service": settings.APP_NAME,
        "version": settings.VERSION,
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


@router.get("/health", response_model=HealthResponse)
def health_check(
    engine=Depends(get_ocr_engine)
):
    """
    Health check endpoint.
    
    - Checks if OCR model is loaded and ready
    - Returns service status and uptime
    """
    uptime = time.time() - SERVICE_START_TIME
    
    return HealthResponse(
        status="healthy" if engine.is_ready() else "degraded",
        model_loaded=engine.is_ready(),
        version=settings.VERSION,
        uptime_seconds=uptime
    )


@router.get("/test_timeout")
async def test_timeout():
    """Test endpoint for timeout testing."""
    import asyncio
    await asyncio.sleep(5)
    return {"message": "Completed after 5s"}


@router.get("/test_rate_limit")
def test_rate_limit():
    """Test endpoint for rate limit testing."""
    return {
        "timestamp": datetime.now().isoformat(),
        "message": "Rate limit test endpoint"
    }
