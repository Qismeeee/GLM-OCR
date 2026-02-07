"""Parser interfaces and artifacts for document parsing pipeline."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Protocol


@dataclass
class PageArtifact:
    """Intermediate representation of a single page from a parser.
    
    A page has either native_text (already extracted) or image_path (needs OCR),
    or both (native text available but image also rendered for table detection).
    """
    page_index: int  # 1-based
    native_text: Optional[str] = None
    image_path: Optional[str] = None
    metadata: Dict = field(default_factory=dict)

    @property
    def needs_ocr(self) -> bool:
        return self.native_text is None and self.image_path is not None


@dataclass
class DocumentArtifact:
    """Intermediate result from parsing a document file.
    
    Contains per-page artifacts that DocumentProcessor will process
    (apply OCR to image pages, pass through native text pages).
    """
    pages: List[PageArtifact]
    total_pages: int
    metadata: Dict = field(default_factory=dict)


class ParserInterface(Protocol):
    """Protocol for document format parsers (Strategy pattern).
    
    Each parser handles one or more file formats and produces
    a DocumentArtifact with per-page data.
    """

    def parse(self, file_path: str, file_name: str) -> DocumentArtifact:
        """Parse a document file into page artifacts.
        
        Args:
            file_path: Absolute path to the file on disk.
            file_name: Original file name (for logging/metadata).
        
        Returns:
            DocumentArtifact with per-page results.
        
        Raises:
            FileProcessingError: If parsing fails.
        """
        ...
