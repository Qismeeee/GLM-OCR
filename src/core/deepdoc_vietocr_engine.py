"""
DeepDoc + VietOCR combined OCR Engine.
CPU-only, optimised for Vietnamese documents with diacritics.
"""

import logging
import os
import time
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError

logger = logging.getLogger(__name__)


class DeepDocVietOCREngine:
    """
    OCR Engine that combines DeepDoc layout analysis with VietOCR text recognition.

    Args:
        deepdoc_root: Path to the deepdoc_vietocr installation directory.
        num_threads: Number of CPU threads for OMP / MKL.
        _ocr_factory: Optional callable that returns a ready-to-call OCR object.
                       Intended for testing without real models.
    """

    def __init__(
        self,
        deepdoc_root: str = "",
        num_threads: int = 4,
        _ocr_factory: Optional[Callable] = None,
    ):
        self._deepdoc_root = deepdoc_root
        self._num_threads = num_threads
        self._ocr_factory = _ocr_factory
        self._ocr: Optional[object] = None
        self._is_loaded: bool = False

    def load_model(self) -> None:
        if self._is_loaded:
            return

        root = Path(self._deepdoc_root)
        if not root.exists():
            raise FileNotFoundError(
                f"deepdoc_vietocr not found at {self._deepdoc_root}"
            )

        os.environ["CUDA_VISIBLE_DEVICES"] = ""
        os.environ["OMP_NUM_THREADS"] = str(self._num_threads)

        if self._ocr_factory is not None:
            self._ocr = self._ocr_factory()
        else:
            try:
                import sys
                sys.path.insert(0, str(root))
                from module.ocr import OCR  # type: ignore
                self._ocr = OCR()
            except ImportError as exc:
                raise ImportError(
                    f"Cannot import deepdoc_vietocr from {root}: {exc}"
                ) from exc

        self._is_loaded = True
        logger.info("DeepDocVietOCREngine loaded successfully")

    def process_image(self, image_path: str, prompt: str = "") -> OCRResult:
        if not self._is_loaded or self._ocr is None:
            raise ModelNotLoadedError(
                "Model not loaded. Call load_model() first."
            )

        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image file not found: {image_path}")

        try:
            import cv2
            start_time = time.time()

            img = cv2.imread(image_path)
            if img is None:
                raise FileProcessingError(
                    f"Failed to read image (corrupted or unsupported format): {image_path}"
                )
            raw_results = self._ocr(img)

            if not raw_results:
                return OCRResult(
                    text="",
                    confidence=0.0,
                    processing_time=time.time() - start_time,
                    metadata=self._base_metadata(image_path, prompt),
                )

            sorted_results = sorted(
                raw_results,
                key=lambda r: min(pt[1] for pt in r[0]),
            )

            lines: List[str] = []
            confidences: List[float] = []
            for box, (text, conf) in sorted_results:
                lines.append(text)
                confidences.append(conf)

            avg_conf = sum(confidences) / len(confidences) if confidences else 0.0

            return OCRResult(
                text="\n".join(lines),
                confidence=avg_conf,
                processing_time=time.time() - start_time,
                metadata=self._base_metadata(image_path, prompt),
            )

        except (ModelNotLoadedError, FileNotFoundError):
            raise
        except Exception as exc:
            logger.error(f"Image processing failed: {exc}")
            raise FileProcessingError(
                f"Failed to process image: {exc}"
            ) from exc

    def _base_metadata(self, image_path: str, prompt: str = "") -> dict:
        return {
            "engine": "deepdoc-vietocr",
            "image_path": image_path,
            "gpu_used": False,
            "external_api_called": False,
            "diacritic_correction_applied": False,
            "prompt_ignored": bool(prompt),
        }

    def is_ready(self) -> bool:
        return self._is_loaded and self._ocr is not None

    def cleanup(self) -> None:
        if self._ocr is not None:
            logger.info("Cleaning up DeepDocVietOCREngine resources")
            self._ocr = None
            self._is_loaded = False
