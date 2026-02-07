"""
FastAPI application main entry point.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.endpoints import documents, health, files
from src.config.settings import settings
from src.core.engine_factory import create_engine
from src.utils.logger import setup_logging

# Setup logging
setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    
    Handles startup and shutdown events.
    """
    # Startup
    logger.info(f"Starting {settings.APP_NAME} v{settings.VERSION}")
    logger.info(f"Engine type: {settings.ENGINE_TYPE}")
    
    engine = create_engine()
    engine.load_model()
    app.state.ocr_engine = engine
    logger.info("OCR engine loaded successfully")
    
    yield
    
    logger.info("Shutting down application")
    try:
        engine.cleanup()
        logger.info("Resources cleaned up")
    except Exception:
        logger.exception("Error during cleanup")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.VERSION,
    description="Production GLM-OCR Service",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router)
app.include_router(documents.router, prefix=settings.API_PREFIX)
app.include_router(files.router, prefix=settings.API_PREFIX)

logger.info("FastAPI application configured")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "src.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )
