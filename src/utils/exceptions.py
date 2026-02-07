"""Custom exceptions for the GLM-OCR service."""


class GLMOCRException(Exception):
    """Base exception for GLM-OCR service."""
    pass


class ModelNotLoadedError(GLMOCRException):
    """Raised when OCR model is not loaded."""
    pass


class FileProcessingError(GLMOCRException):
    """Raised when file processing fails."""
    pass


class UnsupportedFileTypeError(GLMOCRException):
    """Raised when file type is not supported."""
    pass


class FileTooLargeError(GLMOCRException):
    """Raised when uploaded file exceeds size limit."""
    pass


class DocumentNotFoundError(GLMOCRException):
    """Raised when document ID not found."""
    pass


class StorageError(GLMOCRException):
    """Raised when storage operation fails."""
    pass
