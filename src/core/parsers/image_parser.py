"""Parser for image files (.png, .jpg, .jpeg) — passes through to OCR engine."""

import logging
from pathlib import Path

from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.utils.exceptions import FileProcessingError

logger = logging.getLogger(__name__)


@ParserRegistry.register([".png", ".jpg", ".jpeg"])
class ImageParser:
    """Parser for image files.
    
    Images are single-page documents that always need OCR.
    The parser simply wraps the image path in a PageArtifact.
    """

    def parse(self, file_path: str, file_name: str) -> DocumentArtifact:
        path = Path(file_path)
        if not path.exists():
            raise FileProcessingError(f"Image file not found: {file_path}")

        logger.info(f"[Parse] Image file: {file_name}")

        return DocumentArtifact(
            pages=[
                PageArtifact(
                    page_index=1,
                    image_path=file_path,
                    metadata={"source": "image", "format": path.suffix.lower()},
                )
            ],
            total_pages=1,
            metadata={"file_name": file_name, "file_type": path.suffix.lower()},
        )
