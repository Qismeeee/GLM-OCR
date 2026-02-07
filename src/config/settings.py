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
    
    # App Info
    APP_NAME: str = "GLM-OCR-Service"
    VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # OCR Engine Configuration
    ENGINE_TYPE: str = "deepdoc-vietocr"  # "ollama", "llama-cpp", "llama-cpp-binary", "paddleocr-vl", "deepdoc-vietocr"
    
    # llama-cpp Engine (if ENGINE_TYPE="llama-cpp")
    MODEL_PATH: str = "models/glm-ocr-q8.gguf"
    MMPROJ_PATH: str = "models/glm-ocr-mmproj.gguf"
    N_CTX: int = 4096  # Context window
    N_THREADS: int = 4  # CPU threads
    
    # Ollama Engine (if ENGINE_TYPE="ollama")
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "glm-ocr"
    
    # PaddleOCR-VL Engine (if ENGINE_TYPE="paddleocr-vl")
    PADDLEOCR_VL_DEVICE: str = "cpu"
    PADDLE_NUM_THREADS: int = 8
    
    # deepdoc_vietocr Engine (if ENGINE_TYPE="deepdoc-vietocr")
    DEEPDOC_VIETOCR_PATH: str = str(_PROJECT_ROOT / "engines" / "deepdoc_vietocr")
    DEEPDOC_NUM_THREADS: int = 4
    
    # Storage Paths
    UPLOAD_DIR: str = "data/uploads"
    PARSED_DIR: str = "data/parsed"
    MAX_FILE_SIZE_MB: int = 10
    
    # API Configuration
    API_PREFIX: str = "/api/v1"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: List[str] = ["*"]
    
    # Logging
    LOG_LEVEL: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True
    )
    
    @property
    def max_file_size_bytes(self) -> int:
        """Convert MB to bytes."""
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


# Global settings instance
settings = Settings()
