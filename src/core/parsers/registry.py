"""Parser registry — maps file extensions to parser classes (Registry Pattern)."""

import logging
from typing import Dict, List, Type, Union

logger = logging.getLogger(__name__)


class ParserRegistry:
    """Registry that maps file extensions to parser classes.
    
    Design Pattern: Registry + Decorator.
    Usage:
        @ParserRegistry.register([".pdf"])
        class PDFParser: ...
    """
    _registry: Dict[str, Type] = {}

    @classmethod
    def register(cls, extensions: Union[str, List[str]]):
        """Decorator to register a parser class for given extensions."""
        def decorator(parser_class):
            if isinstance(extensions, str):
                exts = [extensions]
            else:
                exts = extensions
            for ext in exts:
                ext_lower = ext.lower()
                cls._registry[ext_lower] = parser_class
                logger.debug(f"Registered parser {parser_class.__name__} for {ext_lower}")
            return parser_class
        return decorator

    @classmethod
    def get_parser(cls, extension: str):
        """Get parser instance for a file extension.
        
        Args:
            extension: File extension including dot (e.g., ".pdf")
        
        Returns:
            Parser instance.
        
        Raises:
            ValueError: If no parser registered for extension.
        """
        parser_class = cls._registry.get(extension.lower())
        if parser_class is None:
            raise ValueError(
                f"No parser registered for '{extension}'. "
                f"Registered: {', '.join(sorted(cls._registry.keys()))}"
            )
        return parser_class()

    @classmethod
    def is_supported(cls, extension: str) -> bool:
        return extension.lower() in cls._registry

    @classmethod
    def supported_extensions(cls) -> set:
        return set(cls._registry.keys())
