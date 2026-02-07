"""
Configuration settings for GLM-OCR service.
Follows Pydantic Settings pattern for environment variable management.
"""

from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    APP_NAME: str = "GLM-OCR-Service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False

    # DeepDoc + VietOCR Engine
    DEEPDOC_VIETOCR_PATH: str = str(
        _PROJECT_ROOT / "engines" / "deepdoc_vietocr")
    DEEPDOC_NUM_THREADS: int = 4

    # Storage
    UPLOAD_DIR: str = "data/uploads"
    PARSED_DIR: str = "data/parsed"
    MAX_FILE_SIZE_MB: int = 10

    # API
    API_PREFIX: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: List[str] = ["*"]

    # Logging
    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


settings = Settings()
