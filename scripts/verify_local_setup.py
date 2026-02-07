#!/usr/bin/env python3
"""
Verify that the local GLM-OCR setup is complete and ready to run.

Checks:
  - Python version
  - Engine directory and model files
  - Required Python packages
  - OCR engine import

Usage:
    python scripts/verify_local_setup.py
"""

import importlib
import platform
import struct
import sys
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = PROJECT_ROOT / "engines" / "deepdoc_vietocr"

# ── Model manifest ───────────────────────────────────────────────────────


class ModelFile(NamedTuple):
    rel_path: str
    min_bytes: int
    description: str


EXPECTED_MODELS: list[ModelFile] = [
    ModelFile("onnx/det.onnx", 1_024, "text detection"),
    ModelFile("onnx/rec.onnx", 1_024, "text recognition"),
    ModelFile("onnx/layout.onnx", 1_024, "layout detection"),
    ModelFile("onnx/layout.paper.onnx", 1_024, "layout detection (paper)"),
    ModelFile("onnx/layout.manual.onnx", 1_024, "layout detection (manual)"),
    ModelFile("onnx/layout.laws.onnx", 1_024, "layout detection (laws)"),
    ModelFile("onnx/tsr.onnx", 1_024, "table structure recognition"),
    ModelFile("onnx/ocr.res", 100, "character dictionary"),
    ModelFile("onnx/cnn.onnx", 1_024, "VietOCR CNN encoder"),
    ModelFile("onnx/encoder.onnx", 1_024, "VietOCR encoder"),
    ModelFile("onnx/decoder.onnx", 1_024, "VietOCR decoder"),
    ModelFile("vietocr/weight/vgg_seq2seq.pth", 1_048_576, "VietOCR weight (>1 MB)"),
]

REQUIRED_PACKAGES = [
    "fastapi",
    "uvicorn",
    "pydantic",
    "pydantic_settings",
    "dotenv",
    "cv2",
    "PIL",
    "numpy",
    "fitz",
    "onnxruntime",
    "torch",
    "torchvision",
    "openpyxl",
    "docx",
    "shapely",
    "pyclipper",
]

LFS_POINTER_MAX = 200

# ── Helpers ──────────────────────────────────────────────────────────────

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"


def _ok(msg: str) -> str:
    return f"{GREEN}OK{RESET}    {msg}"


def _fail(msg: str) -> str:
    return f"{RED}FAIL{RESET}  {msg}"


def _warn(msg: str) -> str:
    return f"{YELLOW}WARN{RESET}  {msg}"


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _is_lfs_pointer(path: Path) -> bool:
    if not path.exists() or path.stat().st_size > LFS_POINTER_MAX:
        return False
    try:
        return path.read_bytes()[:50].startswith(b"version https://git-lfs.github.com/spec/")
    except Exception:
        return False


# ── Checks ───────────────────────────────────────────────────────────────

def check_python() -> tuple[bool, list[str]]:
    lines: list[str] = []
    v = sys.version_info
    version_str = f"{v.major}.{v.minor}.{v.micro}"
    arch = f"{struct.calcsize('P') * 8}-bit"
    ok = v >= (3, 10)
    tag = _ok if ok else _fail
    lines.append(tag(f"Python {version_str} ({arch}) — {sys.executable}"))
    if not ok:
        lines.append(f"       Requires Python >= 3.10")
    return ok, lines


def check_engine_dir() -> tuple[bool, list[str]]:
    lines: list[str] = []
    exists = ENGINE_DIR.is_dir()
    tag = _ok if exists else _fail
    lines.append(tag(f"Engine directory: {ENGINE_DIR}"))
    return exists, lines


def check_models() -> tuple[bool, list[str]]:
    lines: list[str] = []
    all_ok = True
    for mf in EXPECTED_MODELS:
        fp = ENGINE_DIR / mf.rel_path
        if not fp.exists():
            lines.append(_fail(f"{mf.rel_path:<40s}  MISSING  ({mf.description})"))
            all_ok = False
        elif _is_lfs_pointer(fp):
            lines.append(_fail(f"{mf.rel_path:<40s}  LFS PTR  ({mf.description})"))
            all_ok = False
        elif fp.stat().st_size < mf.min_bytes:
            actual = _human_size(fp.stat().st_size)
            expected = _human_size(mf.min_bytes)
            lines.append(_warn(f"{mf.rel_path:<40s}  {actual:>8s} < {expected}  ({mf.description})"))
            all_ok = False
        else:
            size = _human_size(fp.stat().st_size)
            lines.append(_ok(f"{mf.rel_path:<40s}  {size:>8s}  ({mf.description})"))
    return all_ok, lines


def check_packages() -> tuple[bool, list[str]]:
    lines: list[str] = []
    all_ok = True
    for pkg in REQUIRED_PACKAGES:
        try:
            mod = importlib.import_module(pkg)
            ver = getattr(mod, "__version__", "")
            ver_str = f"  v{ver}" if ver else ""
            lines.append(_ok(f"{pkg:<25s}{ver_str}"))
        except ImportError:
            lines.append(_fail(f"{pkg:<25s}  not installed"))
            all_ok = False
    return all_ok, lines


def check_ocr_import() -> tuple[bool, list[str]]:
    lines: list[str] = []
    engine_path = str(ENGINE_DIR)
    added = False
    if engine_path not in sys.path:
        sys.path.insert(0, engine_path)
        added = True
    try:
        from module.ocr import OCR
        lines.append(_ok("from module.ocr import OCR  — importable"))
        ok = True
    except Exception as exc:
        lines.append(_fail(f"from module.ocr import OCR  — {type(exc).__name__}: {exc}"))
        ok = False
    finally:
        if added and engine_path in sys.path:
            sys.path.remove(engine_path)
    return ok, lines


# ── Main ─────────────────────────────────────────────────────────────────

def main() -> None:
    sections: list[tuple[str, bool, list[str]]] = []

    ok, lines = check_python()
    sections.append(("Python", ok, lines))

    ok, lines = check_engine_dir()
    sections.append(("Engine Directory", ok, lines))

    ok, lines = check_models()
    sections.append(("Model Files", ok, lines))

    ok, lines = check_packages()
    sections.append(("Python Packages", ok, lines))

    ok, lines = check_ocr_import()
    sections.append(("OCR Engine Import", ok, lines))

    # Print report
    print()
    print(f"{BOLD}{'=' * 64}{RESET}")
    print(f"{BOLD}  GLM-OCR  ─  Local Setup Verification{RESET}")
    print(f"{BOLD}{'=' * 64}{RESET}")

    overall = True
    for title, ok, lines in sections:
        print()
        status = f"{GREEN}PASS{RESET}" if ok else f"{RED}FAIL{RESET}"
        print(f"  {BOLD}[{status}{BOLD}] {title}{RESET}")
        for line in lines:
            print(f"        {line}")
        if not ok:
            overall = False

    print()
    print("=" * 64)
    if overall:
        print(f"  {GREEN}{BOLD}ALL CHECKS PASSED{RESET} — ready to run")
        print(f"  Start with:  python -m uvicorn src.main:app --host 0.0.0.0 --port 8000")
    else:
        print(f"  {RED}{BOLD}SOME CHECKS FAILED{RESET} — see details above")
    print("=" * 64)
    print()

    sys.exit(0 if overall else 1)


if __name__ == "__main__":
    main()
