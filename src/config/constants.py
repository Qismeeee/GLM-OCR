"""Application constants."""

# Supported file extensions
SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf", ".docx", ".xlsx"}

# OCR Task types
class OCRTask:
    TEXT = "text"
    MARKDOWN = "markdown"
    TABLE = "table"

# Processing status
class ProcessingStatus:
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    ERROR = "error"

# Engine types
class EngineType:
    OLLAMA = "ollama"
    LLAMA_CPP = "llama-cpp"
    LLAMA_CPP_BINARY = "llama-cpp-binary"
    PADDLEOCR_VL = "paddleocr-vl"
    DEEPDOC_VIETOCR = "deepdoc-vietocr"

# Default OCR prompt
DEFAULT_PROMPT = "Text Recognition:"

# Multi-page / PDF constants
PAGE_BREAK_STR = "\n\n---\n\n"
PDF_TEXT_LEN_THRESHOLD = 20  # min chars per page to consider "has native text"
PDF_RENDER_DPI = 150  # DPI for rendering scanned PDF pages to images
PDF_MAX_PAGES = 500  # safety limit
