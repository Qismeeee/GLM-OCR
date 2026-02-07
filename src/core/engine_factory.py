"""
Engine factory — creates the correct OCR engine based on configuration.
Design Pattern: Factory Method + Strategy (via registry).
"""

import logging
from typing import Callable, Dict, Optional

from src.config.settings import settings

logger = logging.getLogger(__name__)


def create_engine(engine_type: Optional[str] = None):
    """
    Create OCR engine based on ENGINE_TYPE setting.

    Args:
        engine_type: Override engine type. If None, uses settings.ENGINE_TYPE.

    Returns:
        Configured OCR engine implementing OCREngineInterface.

    Raises:
        ValueError: If engine_type is not recognized.
    """
    engine_type = (engine_type or settings.ENGINE_TYPE or "deepdoc-vietocr").strip()
    logger.info("Creating OCR engine: %s", engine_type)

    registry: Dict[str, Callable] = {
        "ollama": _create_ollama,
        "llama-cpp": _create_llama_cpp,
        "llama-cpp-binary": _create_llama_cpp_binary,
        "paddleocr-vl": _create_paddleocr_vl,
        "deepdoc-vietocr": _create_deepdoc_vietocr,
    }

    factory_fn = registry.get(engine_type)
    if factory_fn is None:
        raise ValueError(
            f"Unknown ENGINE_TYPE: '{engine_type}'. "
            f"Supported: {', '.join(sorted(registry.keys()))}"
        )

    return factory_fn()


def _create_ollama():
    from src.core.ollama_ocr_engine import OllamaOCREngine
    return OllamaOCREngine(
        model_name=settings.OLLAMA_MODEL,
        base_url=settings.OLLAMA_BASE_URL,
    )


def _create_llama_cpp():
    from src.core.ocr_engine import GLMOCREngine
    return GLMOCREngine()


def _create_llama_cpp_binary():
    from src.core.llamacpp_binary_engine import LlamaCppBinaryEngine
    return LlamaCppBinaryEngine()


def _create_paddleocr_vl():
    from src.core.paddleocr_vl_engine import PaddleOCRVLEngine
    return PaddleOCRVLEngine()


def _create_deepdoc_vietocr():
    from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
    return DeepDocVietOCREngine(
        deepdoc_root=settings.DEEPDOC_VIETOCR_PATH,
        num_threads=settings.DEEPDOC_NUM_THREADS,
    )
