"""
PaddleOCR-VL-1.5 OCR Engine wrapper.
Follows Singleton pattern to ensure single model instance.
"""

import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Optional

from src.config.settings import settings
from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError

logger = logging.getLogger(__name__)


class PaddleOCRVLEngine:
    """
    OCR Engine wrapper for PaddleOCR-VL-1.5 model.

    Responsibilities (SRP):
    - Model loading and initialization
    - Image-to-text inference with markdown output
    - Resource management (cleanup)

    Design Pattern: Singleton (one model instance per application)
    """

    _instance: Optional["PaddleOCRVLEngine"] = None
    _pipeline: Optional[object] = None
    _is_loaded: bool = False

    def __new__(cls):
        """Singleton pattern: ensure single instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize engine (singleton, only runs once)."""
        if not hasattr(self, '_initialized'):
            self._initialized = True
            logger.info("PaddleOCRVLEngine instance created")

    def load_model(self) -> None:
        """
        Load PaddleOCR-VL pipeline.

        Raises:
            Exception: If model loading fails
        """
        if self._is_loaded:
            logger.info("Model already loaded, skipping")
            return

        logger.info("Loading PaddleOCR-VL-1.5 model")
        logger.info(f"Config: device={settings.PADDLEOCR_VL_DEVICE}, threads={settings.PADDLE_NUM_THREADS}")

        try:
            os.environ["OMP_NUM_THREADS"] = str(settings.PADDLE_NUM_THREADS)
            os.environ["PADDLE_NUM_THREADS"] = str(settings.PADDLE_NUM_THREADS)

            start_time = time.time()

            from paddleocr import PaddleOCRVL

            self._pipeline = PaddleOCRVL(
                vl_rec_backend="native",
                device=settings.PADDLEOCR_VL_DEVICE,
            )

            load_time = time.time() - start_time
            self._is_loaded = True

            logger.info(f"Model loaded successfully in {load_time:.2f}s")
            logger.info("Model ready for inference")

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise

    def process_image(
        self,
        image_path: str,
        prompt: str = "doc_parser",
    ) -> OCRResult:
        """
        Process image and extract text as markdown.

        Args:
            image_path: Path to image file
            prompt: PaddleOCR-VL task prompt

        Returns:
            OCRResult with extracted markdown text and metadata

        Raises:
            ModelNotLoadedError: If model not loaded
            FileProcessingError: If processing fails
        """
        if not self._is_loaded or self._pipeline is None:
            raise ModelNotLoadedError(
                "Model not loaded. Call load_model() first."
            )

        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image file not found: {image_path}")

        logger.info(f"Processing image: {Path(image_path).name}")

        try:
            start_time = time.time()

            output = list(self._pipeline.predict(image_path))

            md_text = self._results_to_markdown(output)

            processing_time = time.time() - start_time

            result = OCRResult(
                text=md_text,
                confidence=0.90,
                processing_time=processing_time,
                tokens_processed=0,
                metadata={
                    "image_path": image_path,
                    "prompt": prompt,
                    "model": "PaddleOCR-VL-1.5",
                    "engine": "paddleocr-vl",
                    "num_results": len(output),
                },
            )

            logger.info(
                f"Processing complete: {processing_time:.2f}s, "
                f"{len(md_text)} chars"
            )

            return result

        except (ModelNotLoadedError, FileNotFoundError):
            raise
        except Exception as e:
            logger.error(f"Image processing failed: {e}")
            raise FileProcessingError(f"Failed to process image: {str(e)}")

    def _results_to_markdown(self, results: list) -> str:
        """Convert PaddleOCR-VL results to markdown text."""
        with tempfile.TemporaryDirectory() as tmpdir:
            for res in results:
                res.save_to_markdown(save_path=tmpdir)

            md_files = sorted(Path(tmpdir).rglob("*.md"))
            parts = []
            for md_file in md_files:
                parts.append(md_file.read_text(encoding="utf-8"))

            return "\n\n".join(parts)

    def is_ready(self) -> bool:
        """Check if model is loaded and ready."""
        return self._is_loaded and self._pipeline is not None

    def cleanup(self) -> None:
        """Release model resources."""
        if self._pipeline is not None:
            logger.info("Cleaning up model resources")
            self._pipeline = None
            self._is_loaded = False
            logger.info("Model resources released")

    def __del__(self):
        """Cleanup on deletion."""
        self.cleanup()
