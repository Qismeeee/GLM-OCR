"""
llama.cpp Binary OCR Engine - NO Python wrapper needed!
Uses llama-server.exe HTTP API
"""

import requests
import base64
import logging
from pathlib import Path
from typing import Optional
import time

from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError

logger = logging.getLogger(__name__)


class LlamaCppBinaryEngine:
    """
    OCR Engine using llama.cpp binary server (llama-server.exe).
    
    NO llama-cpp-python wrapper needed!
    NO torch dependency!
    NO Anaconda conflicts!
    
    Perfect for banking production deployment.
    """
    
    def __init__(
        self,
        server_url: str = "http://127.0.0.1:8080",
        model_loaded: bool = False
    ):
        """
        Initialize llama.cpp binary engine.
        
        Args:
            server_url: llama-server.exe HTTP endpoint
            model_loaded: Whether server is already running
        """
        self.server_url = server_url
        self._model_loaded = model_loaded
        self.completion_endpoint = f"{server_url}/completion"
        logger.info(f"LlamaCppBinaryEngine initialized: {server_url}")
    
    def load_model(self) -> None:
        """
        Check if llama-server.exe is running.
        
        Server should be started externally:
        ```
        E:\llama-cpp\llama-server.exe `
          -m glm-ocr-q8.gguf `
          --mmproj glm-ocr-mmproj.gguf `
          -c 4096 `
          --port 8080 `
          --host 127.0.0.1
        ```
        """
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            if response.status_code == 200:
                self._model_loaded = True
                logger.info("llama-server.exe is running and ready")
            else:
                raise ModelNotLoadedError(
                    f"llama-server responded with status {response.status_code}"
                )
        except requests.exceptions.RequestException as e:
            raise ModelNotLoadedError(
                f"llama-server.exe not reachable at {self.server_url}. "
                f"Please start the server manually. Error: {e}"
            )
    
    def process_image(
        self,
        image_path: str,
        prompt: str = "Extract all text from this image:"
    ) -> OCRResult:
        """
        Process image using llama-server.exe HTTP API.
        
        Args:
            image_path: Path to image file
            prompt: OCR instruction prompt
        
        Returns:
            OCRResult with extracted text
        
        Raises:
            FileProcessingError: If processing fails
        """
        if not Path(image_path).exists():
            raise FileNotFoundError(f"Image not found: {image_path}")
        
        logger.info(f"Processing via llama.cpp binary: {Path(image_path).name}")
        
        try:
            # Read and encode image
            with open(image_path, 'rb') as f:
                image_data = f.read()
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            
            # Build request payload
            payload = {
                "prompt": prompt,
                "image_data": [{
                    "data": image_base64,
                    "id": 1
                }],
                "n_predict": 2048,  # Max tokens
                "temperature": 0.1,  # Low temperature for accuracy
                "stop": ["</output>", "\n\n\n"],
                "stream": False
            }
            
            # Call llama-server HTTP API
            start_time = time.time()
            
            response = requests.post(
                self.completion_endpoint,
                json=payload,
                timeout=120  # 2 min timeout
            )
            response.raise_for_status()
            
            processing_time = time.time() - start_time
            
            # Parse response
            result_json = response.json()
            text = result_json.get("content", "").strip()
            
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
                    "model": "glm-ocr-q8.gguf",
                    "engine": "llama.cpp-binary",
                    "server": self.server_url
                }
            )
            
            logger.info(
                f"Binary OCR complete: {processing_time:.2f}s, "
                f"{len(text)} chars extracted"
            )
            
            return result
            
        except requests.exceptions.Timeout:
            logger.error("llama-server timeout")
            raise FileProcessingError("OCR processing timeout (>120s)")
        except requests.exceptions.RequestException as e:
            logger.error(f"llama-server request failed: {e}")
            raise FileProcessingError(f"Failed to call llama-server: {str(e)}")
        except Exception as e:
            logger.error(f"Image processing error: {e}")
            raise FileProcessingError(f"OCR failed: {str(e)}")
    
    def is_ready(self) -> bool:
        """Check if llama-server is running and responsive."""
        try:
            response = requests.get(
                f"{self.server_url}/health",
                timeout=2
            )
            return response.status_code == 200
        except:
            return False
    
    def cleanup(self) -> None:
        """
        NO cleanup needed - server runs externally.
        Server should be stopped manually or via systemd/docker.
        """
        logger.info("llama.cpp binary engine cleanup (no-op)")
