"""
Ollama API wrapper for OCR engine.
Alternative implementation when GGUF vision models not supported.
"""

import base64
import logging
import time
from pathlib import Path
from typing import Optional

import requests

from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError

logger = logging.getLogger(__name__)


class OllamaOCREngine:
    """
    OCR Engine using Ollama API (localhost).
    
    NO torch dependency, NO llama-cpp-python.
    Requires Ollama service running on localhost:11434.
    """
    
    def __init__(self, model_name: str = "glm-ocr", base_url: str = "http://localhost:11434"):
        """
        Initialize Ollama OCR engine.
        
        Args:
            model_name: Ollama model name
            base_url: Ollama API base URL
        """
        self.model_name = model_name
        self.base_url = base_url
        self.api_url = f"{base_url}/api/generate"
        logger.info(f"OllamaOCREngine initialized: {model_name}")
    
    def load_model(self) -> None:
        """Check if Ollama service is running."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            
            models = response.json().get("models", [])
            model_names = [m["name"] for m in models]
            
            if self.model_name not in model_names:
                logger.warning(f"Model {self.model_name} not found in Ollama. Available: {model_names}")
            else:
                logger.info(f"Ollama service ready, model {self.model_name} available")
                
        except requests.exceptions.RequestException as e:
            raise ModelNotLoadedError(
                f"Ollama service not reachable at {self.base_url}. "
                f"Make sure Ollama is running. Error: {e}"
            )
    
    def process_image(
        self,
        image_path: str,
        prompt: str = "Text Recognition:"
    ) -> OCRResult:
        """
        Process image with Ollama API.
        
        Args:
            image_path: Path to image file
            prompt: OCR prompt instruction
        
        Returns:
            OCRResult with extracted text
        
        Raises:
            FileProcessingError: If processing fails
        """
        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image file not found: {image_path}")
        
        logger.info(f"Processing image via Ollama: {Path(image_path).name}")
        
        try:
            # Read and encode image
            with open(image_path, 'rb') as f:
                image_data = f.read()
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            
            # Call Ollama API
            start_time = time.time()
            
            response = requests.post(
                self.api_url,
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "images": [image_base64],
                    "stream": False
                },
                timeout=120
            )
            response.raise_for_status()
            
            processing_time = time.time() - start_time
            
            # Parse response
            result_data = response.json()
            text = result_data.get("response", "").strip()
            
            # Calculate confidence (heuristic)
            confidence = 0.95 if len(text) > 100 else 0.85
            
            result = OCRResult(
                text=text,
                confidence=confidence,
                processing_time=processing_time,
                tokens_processed=len(text.split()),
                metadata={
                    "image_path": image_path,
                    "prompt": prompt,
                    "model": self.model_name,
                    "engine": "ollama"
                }
            )
            
            logger.info(
                f"Ollama processing complete: {processing_time:.2f}s, "
                f"{len(text)} chars"
            )
            
            return result
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API call failed: {e}")
            raise FileProcessingError(f"Failed to process image with Ollama: {str(e)}")
        except Exception as e:
            logger.error(f"Image processing failed: {e}")
            raise FileProcessingError(f"Failed to process image: {str(e)}")
    
    def is_ready(self) -> bool:
        """Check if Ollama service is ready."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return response.status_code == 200
        except:
            return False
    
    def cleanup(self) -> None:
        """Nothing to cleanup for API calls."""
        logger.info("Ollama engine cleanup (no-op)")
