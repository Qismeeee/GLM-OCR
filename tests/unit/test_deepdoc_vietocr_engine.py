"""Unit tests for DeepDocVietOCREngine — runs without actual models or heavy deps."""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.models.domain import OCRResult
from src.utils.exceptions import ModelNotLoadedError, FileProcessingError


class TestDeepDocVietOCREngineInit:
    """Test engine initialization and configuration."""

    def test_init_with_default_settings(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        engine = DeepDocVietOCREngine(deepdoc_root="/tmp/fake", _ocr_factory=lambda: MagicMock())
        assert not engine.is_ready()

    def test_load_model_missing_directory(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        engine = DeepDocVietOCREngine(deepdoc_root="/nonexistent/path")
        with pytest.raises(FileNotFoundError, match="deepdoc_vietocr not found"):
            engine.load_model()

    def test_load_model_with_factory(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        with tempfile.TemporaryDirectory() as tmpdir:
            mock_ocr = MagicMock()
            engine = DeepDocVietOCREngine(
                deepdoc_root=tmpdir,
                _ocr_factory=lambda: mock_ocr,
            )
            engine.load_model()
            assert engine.is_ready()

    def test_load_model_idempotent(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        with tempfile.TemporaryDirectory() as tmpdir:
            call_count = 0
            def factory():
                nonlocal call_count
                call_count += 1
                return MagicMock()
            engine = DeepDocVietOCREngine(deepdoc_root=tmpdir, _ocr_factory=factory)
            engine.load_model()
            engine.load_model()
            assert call_count == 1

    def test_sets_cpu_env_vars(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = DeepDocVietOCREngine(
                deepdoc_root=tmpdir,
                num_threads=4,
                _ocr_factory=lambda: MagicMock(),
            )
            engine.load_model()
            assert os.environ.get("CUDA_VISIBLE_DEVICES") == ""
            assert os.environ.get("OMP_NUM_THREADS") == "4"


class TestDeepDocVietOCREngineProcessing:
    """Test OCR processing logic with mock OCR."""

    @pytest.fixture
    def loaded_engine(self, tmp_path):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        mock_ocr = MagicMock()
        mock_ocr.return_value = [
            ([(0, 10), (100, 10), (100, 20), (0, 20)], ("Dòng thứ hai", 0.85)),
            ([(0, 0), (100, 0), (100, 9), (0, 9)], ("Dòng đầu tiên", 0.95)),
        ]
        engine = DeepDocVietOCREngine(
            deepdoc_root=str(tmp_path),
            _ocr_factory=lambda: mock_ocr,
        )
        engine.load_model()
        return engine

    def test_process_not_loaded_raises(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        engine = DeepDocVietOCREngine(deepdoc_root="/tmp/fake", _ocr_factory=lambda: MagicMock())
        with pytest.raises(ModelNotLoadedError):
            engine.process_image("/any/path.png")

    def test_process_file_not_found(self, loaded_engine):
        with pytest.raises(FileNotFoundError):
            loaded_engine.process_image("/nonexistent/image.png")

    @patch("src.core.deepdoc_vietocr_engine.cv2", create=True)
    def test_process_returns_sorted_text(self, mock_cv2_module, loaded_engine, tmp_path):
        img_path = tmp_path / "test.png"
        img_path.write_bytes(b"fake_png_data")

        sys.modules["cv2"] = mock_cv2_module
        mock_cv2_module.imread.return_value = MagicMock()

        result = loaded_engine.process_image(str(img_path))

        assert isinstance(result, OCRResult)
        lines = result.text.split("\n")
        assert lines[0] == "Dòng đầu tiên"
        assert lines[1] == "Dòng thứ hai"

    @patch("src.core.deepdoc_vietocr_engine.cv2", create=True)
    def test_confidence_is_average(self, mock_cv2_module, loaded_engine, tmp_path):
        img_path = tmp_path / "test.png"
        img_path.write_bytes(b"fake_png_data")

        sys.modules["cv2"] = mock_cv2_module
        mock_cv2_module.imread.return_value = MagicMock()

        result = loaded_engine.process_image(str(img_path))

        expected_confidence = (0.95 + 0.85) / 2
        assert abs(result.confidence - expected_confidence) < 0.01

    @patch("src.core.deepdoc_vietocr_engine.cv2", create=True)
    def test_metadata_flags(self, mock_cv2_module, loaded_engine, tmp_path):
        img_path = tmp_path / "test.png"
        img_path.write_bytes(b"fake_png_data")

        sys.modules["cv2"] = mock_cv2_module
        mock_cv2_module.imread.return_value = MagicMock()

        result = loaded_engine.process_image(str(img_path))

        assert result.metadata["engine"] == "deepdoc-vietocr"
        assert result.metadata["gpu_used"] is False
        assert result.metadata["external_api_called"] is False
        assert result.metadata["diacritic_correction_applied"] is False

    @patch("src.core.deepdoc_vietocr_engine.cv2", create=True)
    def test_process_empty_result(self, mock_cv2_module, tmp_path):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        mock_ocr = MagicMock()
        mock_ocr.return_value = None  # OCR returns None for blank image

        engine = DeepDocVietOCREngine(
            deepdoc_root=str(tmp_path),
            _ocr_factory=lambda: mock_ocr,
        )
        engine.load_model()

        img_path = tmp_path / "blank.png"
        img_path.write_bytes(b"fake")

        sys.modules["cv2"] = mock_cv2_module
        mock_cv2_module.imread.return_value = MagicMock()

        result = engine.process_image(str(img_path))
        assert result.text == ""
        assert result.confidence == 0.0

    @patch("src.core.deepdoc_vietocr_engine.cv2", create=True)
    def test_vietnamese_diacritics_preserved(self, mock_cv2_module, tmp_path):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        vietnamese_text = "Ngân hàng TMCP Việt Nam Thịnh Vượng"
        mock_ocr = MagicMock()
        mock_ocr.return_value = [
            ([(0, 0), (100, 0), (100, 10), (0, 10)], (vietnamese_text, 0.92)),
        ]
        engine = DeepDocVietOCREngine(
            deepdoc_root=str(tmp_path),
            _ocr_factory=lambda: mock_ocr,
        )
        engine.load_model()

        img_path = tmp_path / "viet.png"
        img_path.write_bytes(b"fake")

        sys.modules["cv2"] = mock_cv2_module
        mock_cv2_module.imread.return_value = MagicMock()

        result = engine.process_image(str(img_path))
        assert result.text == vietnamese_text
        assert "ệ" in result.text
        assert "ị" in result.text
        assert "ượ" in result.text


class TestDeepDocVietOCREngineCleanup:
    """Test resource cleanup."""

    def test_cleanup(self):
        from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
        with tempfile.TemporaryDirectory() as tmpdir:
            engine = DeepDocVietOCREngine(
                deepdoc_root=tmpdir,
                _ocr_factory=lambda: MagicMock(),
            )
            engine.load_model()
            assert engine.is_ready()
            engine.cleanup()
            assert not engine.is_ready()


class TestEngineFactory:
    """Test engine factory creates correct engine types."""

    def test_create_deepdoc_vietocr_engine(self):
        with patch.dict(os.environ, {"ENGINE_TYPE": "deepdoc-vietocr"}):
            from src.core.engine_factory import create_engine
            engine = create_engine("deepdoc-vietocr")
            from src.core.deepdoc_vietocr_engine import DeepDocVietOCREngine
            assert isinstance(engine, DeepDocVietOCREngine)

    def test_unknown_engine_type_raises(self):
        from src.core.engine_factory import create_engine
        with pytest.raises(ValueError, match="Unknown ENGINE_TYPE"):
            create_engine("nonexistent-engine")
