"""Engine factory — creates the OCR engine based on configuration."""

import logging

from src.config.settings import settings

logger = logging.getLogger(__name__)


def create_engine():
    """Create and return the DeepDoc + VietOCR engine."""
    from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine

    logger.info("Creating DeepDocVietOCR engine")
    return DeepDocVietOCREngine(
        deepdoc_root=settings.DEEPDOC_VIETOCR_PATH,
        num_threads=settings.DEEPDOC_NUM_THREADS,
    )
