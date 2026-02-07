"""OCR Engine interface — all engines implement this protocol (DIP/SOLID)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from src.models.domain import OCRResult


@runtime_checkable
class OCREngineInterface(Protocol):
    """Common interface for all OCR engines.
    
    Design Pattern: Strategy (via Protocol) + Dependency Inversion Principle.
    Each engine provides its own implementation; callers depend only on this interface.
    """

    def load_model(self) -> None:
        """Load/initialize model resources. Must be idempotent."""
        ...

    def process_image(self, image_path: str, prompt: str = "") -> OCRResult:
        """Run OCR on a single image file and return structured result."""
        ...

    def is_ready(self) -> bool:
        """True when the engine can serve inference requests."""
        ...

    def cleanup(self) -> None:
        """Release resources (best-effort, idempotent)."""
        ...
