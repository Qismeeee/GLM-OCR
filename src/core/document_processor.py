"""Document processor — orchestrates parsing and OCR for all supported formats."""

import gc
import logging
import time
from pathlib import Path
from typing import List

import src.core.parsers  # noqa: F401  — trigger parser registration
from src.config.constants import PAGE_BREAK_STR, SUPPORTED_EXTENSIONS
from src.core.interfaces.ocr_engine_interface import OCREngineInterface
from src.core.parsers.interfaces import DocumentArtifact, PageArtifact
from src.core.parsers.registry import ParserRegistry
from src.models.domain import FileInfo, PageResult, ParsedResult
from src.services.storage_service import StorageService
from src.config.constants import ProcessingStatus
from src.utils.exceptions import FileProcessingError, UnsupportedFileTypeError

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Orchestrates document processing: parse file → OCR scanned pages → aggregate.

    Design Pattern: Facade — coordinates parsers, OCR engine, and storage.
    """

    def __init__(
        self,
        ocr_engine: OCREngineInterface,
        storage: StorageService,
    ):
        self.ocr_engine = ocr_engine
        self.storage = storage
        logger.info("DocumentProcessor initialized")

    def process_document(
        self,
        file_info: FileInfo,
        task: str = "markdown",
    ) -> ParsedResult:
        doc_id = file_info.doc_id
        logger.info(f"Processing document: {doc_id} ({file_info.file_name}), task={task}")

        try:
            self.storage.update_file_status(doc_id, ProcessingStatus.PROCESSING)

            self._validate(file_info)

            start = time.time()

            artifact = self._parse_file(file_info)
            page_results = self._process_pages(artifact, task)

            elapsed = time.time() - start

            content = PAGE_BREAK_STR.join(p.content for p in page_results if p.content)
            avg_conf = (
                sum(p.confidence for p in page_results) / len(page_results)
                if page_results
                else 0.0
            )

            parsed_result = ParsedResult(
                doc_id=doc_id,
                file_name=file_info.file_name,
                content=content,
                tables=[],
                pages=page_results,
                total_pages=artifact.total_pages,
                processing_time=elapsed,
                confidence=avg_conf,
                metadata={
                    "task": task,
                    "file_type": file_info.file_type,
                    **artifact.metadata,
                },
            )

            self.storage.save_result(parsed_result)
            self.storage.update_file_status(doc_id, ProcessingStatus.SUCCESS)

            logger.info(
                f"Processing complete: {doc_id}, "
                f"{artifact.total_pages} page(s), "
                f"{elapsed:.2f}s, {len(content)} chars"
            )
            return parsed_result

        except (FileProcessingError, UnsupportedFileTypeError):
            self.storage.update_file_status(
                doc_id, ProcessingStatus.ERROR, error_message=str(doc_id)
            )
            raise
        except Exception as exc:
            self.storage.update_file_status(
                doc_id, ProcessingStatus.ERROR, error_message=str(exc)
            )
            raise FileProcessingError(f"Failed to process document: {exc}") from exc
        finally:
            gc.collect()

    def _validate(self, file_info: FileInfo) -> None:
        file_path = Path(file_info.file_path)
        if not file_path.exists():
            raise FileProcessingError(f"File not found: {file_path}")

        ext = file_info.file_type.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise UnsupportedFileTypeError(
                f"Unsupported file type: {ext}. "
                f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
            )

    def _parse_file(self, file_info: FileInfo) -> DocumentArtifact:
        ext = file_info.file_type.lower()
        parser = ParserRegistry.get_parser(ext)
        return parser.parse(file_info.file_path, file_info.file_name)

    def _process_pages(
        self,
        artifact: DocumentArtifact,
        task: str,
    ) -> List[PageResult]:
        prompt = self._get_prompt_for_task(task)
        page_results: List[PageResult] = []

        for page in artifact.pages:
            if page.native_text is not None:
                page_results.append(
                    PageResult(
                        page_index=page.page_index,
                        content=page.native_text,
                        confidence=1.0,
                        metadata=page.metadata,
                    )
                )
            elif page.image_path is not None:
                ocr_result = self.ocr_engine.process_image(
                    image_path=page.image_path,
                    prompt=prompt,
                )
                page_results.append(
                    PageResult(
                        page_index=page.page_index,
                        content=ocr_result.text,
                        confidence=ocr_result.confidence,
                        metadata={
                            **page.metadata,
                            "ocr_time": ocr_result.processing_time,
                        },
                    )
                )
            else:
                logger.warning(f"Page {page.page_index}: no text and no image")
                page_results.append(
                    PageResult(
                        page_index=page.page_index,
                        content="",
                        confidence=0.0,
                        metadata=page.metadata,
                    )
                )

        return page_results

    @staticmethod
    def _get_prompt_for_task(task: str) -> str:
        prompts = {
            "text": "Text Recognition:",
            "markdown": "Text Recognition: Extract all text and preserve structure in Markdown format.",
            "table": "Text Recognition: Focus on table structure and extract all data accurately.",
        }
        return prompts.get(task, prompts["text"])
