"""
GLM-OCR Engine wrapper using llama-cpp-python.
Follows Singleton pattern to ensure single model instance.
"""

import logging
import time
from pathlib import Path
from typing import Optional

from llama_cpp import Llama

from src.config.settings import settings
from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError

logger = logging.getLogger(__name__)


class GLMOCREngine:
    """
    OCR Engine wrapper for GLM-OCR GGUF model.
    
    Responsibilities (SRP):
    - Model loading and initialization
    - Image-to-text inference
    - Resource management (cleanup)
    
    Design Pattern: Singleton (one model instance per application)
    """
    
    _instance: Optional["GLMOCREngine"] = None
    _model: Optional[Llama] = None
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
            logger.info("GLMOCREngine instance created")
    
    def load_model(self) -> None:
        """
        Load GGUF model into memory.
        
        Raises:
            FileNotFoundError: If model file doesn't exist
            Exception: If model loading fails
        """
        if self._is_loaded:
            logger.info("Model already loaded, skipping")
            return
        
        model_path = Path(settings.MODEL_PATH)
        
        if not model_path.exists():
            raise FileNotFoundError(
                f"Model file not found: {model_path}. "
                f"Please place glm-ocr-q8.gguf in {model_path.parent}/"
            )
        
        logger.info(f"Loading GLM-OCR model from {model_path}")
        logger.info(f"Config: n_ctx={settings.N_CTX}, n_threads={settings.N_THREADS}")
        
        try:
            start_time = time.time()
            
            self._model = Llama(
                model_path=str(model_path),
                n_ctx=settings.N_CTX,
                n_threads=settings.N_THREADS,
                verbose=False
            )
            
            load_time = time.time() - start_time
            self._is_loaded = True
            
            logger.info(f"Model loaded successfully in {load_time:.2f}s")
            logger.info(f"Model ready for inference")
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise
    
    def process_image(
        self,
        image_path: str,
        prompt: str = "Text Recognition:"
    ) -> OCRResult:
        """
        Process image and extract text.
        
        Args:
            image_path: Path to image file
            prompt: OCR prompt instruction
        
        Returns:
            OCRResult with extracted text and metadata
        
        Raises:
            ModelNotLoadedError: If model not loaded
            FileProcessingError: If processing fails
        """
        if not self._is_loaded or self._model is None:
            raise ModelNotLoadedError(
                "Model not loaded. Call load_model() first."
            )
        
        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image file not found: {image_path}")
        
        logger.info(f"Processing image: {Path(image_path).name}")
        
        try:
            start_time = time.time()
            
            # NOTE: llama-cpp-python for vision models requires special handling
            # For GLM-OCR, we need to use the image parameter in completion
            # This is a placeholder - actual implementation depends on llama.cpp vision support
            
            # For now, using text completion as reference
            # TODO: Update when llama-cpp-python adds proper vision model support
            response = self._model(
                prompt=f"{prompt}\nImage: {image_path}",
                max_tokens=4096,
                temperature=0.0,
                stop=["</s>"]
            )
            
            processing_time = time.time() - start_time
            
            # Extract text from response
            text = response.get("choices", [{}])[0].get("text", "").strip()
            tokens_processed = response.get("usage", {}).get("total_tokens", 0)
            
            # Calculate confidence (heuristic based on token count)
            confidence = min(0.95, tokens_processed / 100) if tokens_processed > 0 else 0.0
            
            result = OCRResult(
                text=text,
                confidence=confidence,
                processing_time=processing_time,
                tokens_processed=tokens_processed,
                metadata={
                    "image_path": image_path,
                    "prompt": prompt,
                    "model": "GLM-OCR-Q8_0"
                }
            )
            
            logger.info(
                f"Processing complete: {processing_time:.2f}s, "
                f"{tokens_processed} tokens, {len(text)} chars"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Image processing failed: {e}")
            raise FileProcessingError(f"Failed to process image: {str(e)}")
    
    def is_ready(self) -> bool:
        """Check if model is loaded and ready."""
        return self._is_loaded and self._model is not None
    
    def cleanup(self) -> None:
        """Release model resources."""
        if self._model is not None:
            logger.info("Cleaning up model resources")
            self._model = None
            self._is_loaded = False
            logger.info("Model resources released")
    
    def __del__(self):
        """Cleanup on deletion."""
        self.cleanup()
