"""PDF parser — native text extraction via PyMuPDF + OCR fallback for scanned pages."""

import gc
import logging
import re
import tempfile
from pathlib import Path
from typing import List

import fitz

from src.config.constants import (
    PDF_MAX_PAGES,
    PDF_RENDER_DPI,
    PDF_TEXT_LEN_THRESHOLD,
)
from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.utils.exceptions import FileProcessingError

logger = logging.getLogger(__name__)

_VALID_CHARS_RE = re.compile(
    r"[a-zA-Z0-9\s.,;:!?()'\-/\\@#$%&*+=\[\]{}<>\""
    r"àáảãạăắằẳẵặâấầẩẫậèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợ"
    r"ùúủũụưứừửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẮẰẲẴẶÂẤẦẨẪẬÈÉẺẼẸÊẾỀỂỄỆÌÍỈĨỊÒÓỎÕỌÔỐỒỔỖỘƠỚỜỞỠỢ"
    r"ÙÚỦŨỤƯỨỪỬỮỰỲÝỶỸỴĐ]"
)


@ParserRegistry.register([".pdf"])
class PDFParser:
    """Production PDF parser supporting native text, scanned, and mixed PDFs.

    - Native text pages: extracted via PyMuPDF ``page.get_text()``
    - Scanned pages: rendered to PNG for downstream OCR
    - Phantom text layer: detected by valid-character ratio heuristic
    """

    def __init__(self, work_dir: str = ""):
        self._work_dir = work_dir

    def parse(self, file_path: str, file_name: str) -> DocumentArtifact:
        path = Path(file_path)
        if not path.exists():
            raise FileProcessingError(f"PDF file not found: {file_path}")

        doc = None
        render_dir = self._resolve_work_dir()

        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)

            if total_pages == 0:
                return DocumentArtifact(pages=[], total_pages=0, metadata={"file_name": file_name})

            if total_pages > PDF_MAX_PAGES:
                raise FileProcessingError(
                    f"PDF has {total_pages} pages, exceeds limit of {PDF_MAX_PAGES}"
                )

            logger.info(f"[Parse] PDF: {file_name}, {total_pages} page(s)")

            pages: List[PageArtifact] = []
            native_count = 0
            scanned_count = 0

            for i in range(total_pages):
                page = doc.load_page(i)
                text = page.get_text("text").strip()

                if len(text) >= PDF_TEXT_LEN_THRESHOLD and self._is_valid_text(text):
                    pages.append(
                        PageArtifact(
                            page_index=i + 1,
                            native_text=text,
                            metadata={"source": "pdf_native", "page": i + 1},
                        )
                    )
                    native_count += 1
                else:
                    image_path = self._render_page(page, i, render_dir)
                    pages.append(
                        PageArtifact(
                            page_index=i + 1,
                            image_path=image_path,
                            metadata={"source": "pdf_scanned", "page": i + 1},
                        )
                    )
                    scanned_count += 1

                if (i + 1) % 10 == 0:
                    gc.collect()

            logger.info(
                f"[Parse] PDF done: {file_name} — "
                f"{native_count} native, {scanned_count} scanned"
            )

            return DocumentArtifact(
                pages=pages,
                total_pages=total_pages,
                metadata={
                    "file_name": file_name,
                    "file_type": ".pdf",
                    "native_pages": native_count,
                    "scanned_pages": scanned_count,
                },
            )

        except FileProcessingError:
            raise
        except Exception as exc:
            raise FileProcessingError(f"Failed to parse PDF {file_name}: {exc}") from exc
        finally:
            if doc is not None:
                doc.close()
            gc.collect()

    @staticmethod
    def _is_valid_text(text: str, threshold: float = 0.5) -> bool:
        """Return True if text has enough valid chars (not garbled/phantom)."""
        if not text:
            return False
        valid_count = len(_VALID_CHARS_RE.findall(text))
        return (valid_count / len(text)) >= threshold

    def _render_page(self, page, page_index: int, render_dir: str) -> str:
        scale = PDF_RENDER_DPI / 72.0
        mat = fitz.Matrix(scale, scale)
        pix = page.get_pixmap(matrix=mat, colorspace=fitz.csRGB)
        image_path = str(Path(render_dir) / f"page_{page_index + 1:04d}.png")
        pix.save(image_path)
        del pix
        return image_path

    def _resolve_work_dir(self) -> str:
        if self._work_dir and Path(self._work_dir).exists():
            return self._work_dir
        d = tempfile.mkdtemp(prefix="glm_pdf_")
        self._work_dir = d
        return d
