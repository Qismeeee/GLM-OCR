"""Parser package — import all parsers to trigger registry decoration."""

from src.core.parsers.image_parser import ImageParser  # noqa: F401
from src.core.parsers.pdf_parser import PDFParser  # noqa: F401
from src.core.parsers.docx_parser import DOCXParser  # noqa: F401
from src.core.parsers.xlsx_parser import XLSXParser  # noqa: F401
