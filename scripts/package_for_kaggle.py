#!/usr/bin/env python3
"""
Package the GLM-OCR project into a zip for uploading to Kaggle.

Workflow:
  1. Run this script  →  dist/glm-ocr-package.zip
  2. Upload zip to Kaggle as a dataset
  3. On target machine: download from Kaggle, extract, run scripts/run_local.bat

Usage:
    python scripts/package_for_kaggle.py
"""

import io
import os
import sys
import time
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = PROJECT_ROOT / "dist"
OUTPUT_ZIP = DIST_DIR / "glm-ocr-package.zip"

ZIP_PREFIX = "GLM-OCR"

EXCLUDE_DIRS = {
    "__pycache__",
    ".venv",
    ".git",
    ".pytest_cache",
    "node_modules",
}

EXCLUDE_EXTENSIONS = {".pyc", ".pyo"}

EXCLUDE_PATHS = {
    Path("data/uploads"),
    Path("data/parsed"),
    Path("logs"),
    Path("dist"),
}

# ── Content of generated helper scripts ──────────────────────────────────

RUN_LOCAL_BAT = r"""@echo off
REM GLM-OCR: one-click setup + start (Windows)
setlocal

set "ROOT=%~dp0.."
cd /d "%ROOT%"

echo ============================================
echo  GLM-OCR  -  Local Setup + Start
echo ============================================

REM 1. Create venv if missing
if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment ...
    python -m venv .venv
) else (
    echo [1/3] Virtual environment already exists.
)

call .venv\Scripts\activate.bat

REM 2. Install dependencies (CPU-only PyTorch)
echo [2/3] Installing requirements (CPU-only torch) ...
pip install --upgrade pip
pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

REM 3. Create .env from example if missing
if not exist ".env" (
    copy .env.example .env
    echo Created .env from .env.example
)

REM 4. Create data directories
if not exist "data\uploads" mkdir "data\uploads"
if not exist "data\parsed"  mkdir "data\parsed"
if not exist "logs"         mkdir "logs"

REM 5. Start server
echo [3/3] Starting FastAPI server ...
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
"""

RUN_LOCAL_SH = r"""#!/usr/bin/env bash
# GLM-OCR: one-click setup + start (Linux / macOS)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "============================================"
echo " GLM-OCR  -  Local Setup + Start"
echo "============================================"

# 1. Create venv if missing
if [ ! -f ".venv/bin/python" ]; then
    echo "[1/3] Creating virtual environment ..."
    python3 -m venv .venv
else
    echo "[1/3] Virtual environment already exists."
fi

source .venv/bin/activate

# 2. Install dependencies (CPU-only PyTorch)
echo "[2/3] Installing requirements (CPU-only torch) ..."
pip install --upgrade pip
pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# 3. Create .env from example if missing
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "Created .env from .env.example"
fi

# 4. Create data directories
mkdir -p data/uploads data/parsed logs

# 5. Start server
echo "[3/3] Starting FastAPI server ..."
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
"""


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def _should_exclude(rel: Path) -> bool:
    parts = rel.parts
    if any(p in EXCLUDE_DIRS for p in parts):
        return True
    if rel.suffix in EXCLUDE_EXTENSIONS:
        return True
    for exc in EXCLUDE_PATHS:
        try:
            rel.relative_to(exc)
            return True
        except ValueError:
            pass
    return False


def _collect_files() -> list[tuple[Path, Path]]:
    """Return list of (absolute_path, archive_relative_path)."""

    entries: list[tuple[Path, Path]] = []

    include_trees = [
        Path("src"),
        Path("engines/deepdoc_vietocr"),
    ]
    include_files = [
        Path("requirements.txt"),
        Path(".env.example"),
        Path("README.md"),
        Path("scripts/setup_models.py"),
    ]

    for tree in include_trees:
        tree_abs = PROJECT_ROOT / tree
        if not tree_abs.exists():
            print(f"  WARNING: {tree_abs} does not exist, skipping")
            continue
        for root, dirs, files in os.walk(tree_abs):
            root_path = Path(root)
            rel_root = root_path.relative_to(PROJECT_ROOT)
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            for fname in files:
                fpath = root_path / fname
                rel = rel_root / fname
                if not _should_exclude(rel):
                    entries.append((fpath, rel))

    for frel in include_files:
        fabs = PROJECT_ROOT / frel
        if fabs.exists():
            entries.append((fabs, frel))
        else:
            print(f"  WARNING: {fabs} does not exist, skipping")

    return entries


def main() -> None:
    print("=" * 60)
    print("  GLM-OCR  ─  Package for Kaggle Upload")
    print("=" * 60)
    print()

    DIST_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/4] Collecting files ...")
    entries = _collect_files()
    print(f"       Found {len(entries)} files to package")
    print()

    print("[2/4] Creating zip archive ...")
    t0 = time.time()

    with zipfile.ZipFile(OUTPUT_ZIP, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, (abs_path, rel_path) in enumerate(entries, 1):
            arc_name = f"{ZIP_PREFIX}/{rel_path.as_posix()}"
            zf.write(abs_path, arc_name)
            if i % 50 == 0 or i == len(entries):
                print(f"       [{i}/{len(entries)}] added", flush=True)

        print()
        print("[3/4] Adding helper scripts ...")
        zf.writestr(f"{ZIP_PREFIX}/scripts/run_local.bat", RUN_LOCAL_BAT.lstrip("\n"))
        zf.writestr(f"{ZIP_PREFIX}/scripts/run_local.sh", RUN_LOCAL_SH.lstrip("\n"))

    elapsed = time.time() - t0

    zip_size = OUTPUT_ZIP.stat().st_size
    print()
    print("[4/4] Done!")
    print()
    print("─" * 60)
    print(f"  Output : {OUTPUT_ZIP}")
    print(f"  Size   : {_human_size(zip_size)}")
    print(f"  Files  : {len(entries) + 2} (incl. helper scripts)")
    print(f"  Time   : {elapsed:.1f}s")
    print("─" * 60)
    print()
    print("Next steps:")
    print("  1. Upload dist/glm-ocr-package.zip to Kaggle as a dataset")
    print("  2. On target machine: download & extract")
    print("  3. Run  scripts\\run_local.bat  (Windows)")
    print("     or   bash scripts/run_local.sh  (Linux/macOS)")
    print()


if __name__ == "__main__":
    main()
