"""Application constants."""

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf", ".docx", ".xlsx"}


class OCRTask:
    TEXT = "text"
    MARKDOWN = "markdown"
    TABLE = "table"


class ProcessingStatus:
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    ERROR = "error"


DEFAULT_PROMPT = "Text Recognition:"

PAGE_BREAK_STR = "\n\n---\n\n"
PDF_TEXT_LEN_THRESHOLD = 20
PDF_RENDER_DPI = 150
PDF_MAX_PAGES = 500
