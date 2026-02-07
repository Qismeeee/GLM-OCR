#!/usr/bin/env python3
"""
Download / transfer model files for the deepdoc_vietocr engine.

Two methods are available:
  1. huggingface  – pull ONNX models from InfiniFlow/deepdoc on HF Hub
  2. scp          – copy from an EC2 server via SCP

Usage (CLI):
    python scripts/setup_models.py --method huggingface
    python scripts/setup_models.py --method scp

Usage (module):
    from scripts.setup_models import download_huggingface, download_scp
    download_huggingface()
"""

import argparse
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENGINE_DIR = PROJECT_ROOT / "engines" / "deepdoc_vietocr"
ONNX_DIR = ENGINE_DIR / "onnx"
VIETOCR_WEIGHT_DIR = ENGINE_DIR / "vietocr" / "weight"

# SCP configuration
SCP_KEY = Path(r"C:\Users\LOQ\Downloads\GLMO.pem")
SCP_HOST = "ec2-user@13.213.34.170"
SCP_ONNX_SRC = "/home/ec2-user/deepdoc_vietocr/onnx"
SCP_VIETOCR_SRC = "/home/ec2-user/deepdoc_vietocr/vietocr/weight/vgg_seq2seq.pth"

# HuggingFace configuration
HF_REPO_ID = "InfiniFlow/deepdoc"

# ---------------------------------------------------------------------------
# Expected model manifest  (relative to ENGINE_DIR, expected min bytes)
# ---------------------------------------------------------------------------


class ModelFile(NamedTuple):
    rel_path: str
    min_bytes: int
    required: bool
    description: str


EXPECTED_MODELS: List[ModelFile] = [
    ModelFile("onnx/det.onnx", 4_000_000, True, "text detection"),
    ModelFile("onnx/rec.onnx", 10_000_000, False, "text recognition (placeholder)"),
    ModelFile("onnx/layout.onnx", 60_000_000, False, "layout detection"),
    ModelFile("onnx/layout.paper.onnx", 60_000_000, False, "layout detection (paper)"),
    ModelFile("onnx/layout.manual.onnx", 60_000_000, False, "layout detection (manual)"),
    ModelFile("onnx/layout.laws.onnx", 60_000_000, False, "layout detection (laws)"),
    ModelFile("onnx/tsr.onnx", 10_000_000, False, "table structure recognition"),
    ModelFile("onnx/ocr.res", 10_000, False, "character dictionary"),
    ModelFile(
        "vietocr/weight/vgg_seq2seq.pth",
        80_000_000,
        True,
        "VietOCR recognition model",
    ),
]

LFS_POINTER_MAX_SIZE = 200


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _is_lfs_pointer(path: Path) -> bool:
    """Return True if *path* looks like a Git LFS pointer (tiny text stub)."""
    if not path.exists():
        return False
    if path.stat().st_size > LFS_POINTER_MAX_SIZE:
        return False
    try:
        head = path.read_bytes(200) if hasattr(path.read_bytes, '__code__') else path.read_bytes()[:200]
        return head.startswith(b"version https://git-lfs.github.com/spec/")
    except Exception:
        return False


def _human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024  # type: ignore[assignment]
    return f"{n:.1f} TB"


def verify_models() -> Dict[str, str]:
    """Check every expected model file.  Returns {rel_path: status}."""
    results: Dict[str, str] = {}
    for mf in EXPECTED_MODELS:
        fp = ENGINE_DIR / mf.rel_path
        if not fp.exists():
            results[mf.rel_path] = "MISSING"
        elif _is_lfs_pointer(fp):
            results[mf.rel_path] = "LFS_POINTER"
        elif fp.stat().st_size < mf.min_bytes:
            actual = _human_size(fp.stat().st_size)
            expected = _human_size(mf.min_bytes)
            results[mf.rel_path] = f"TOO_SMALL ({actual} < {expected})"
        else:
            results[mf.rel_path] = "OK"
    return results


def print_summary(results: Dict[str, str]) -> None:
    log.info("=" * 64)
    log.info("Model file verification summary")
    log.info("=" * 64)
    all_ok = True
    for mf in EXPECTED_MODELS:
        status = results.get(mf.rel_path, "UNKNOWN")
        fp = ENGINE_DIR / mf.rel_path
        size_str = _human_size(fp.stat().st_size) if fp.exists() else "---"
        tag = "REQUIRED" if mf.required else "optional"
        mark = "OK" if status == "OK" else f"!! {status}"
        log.info(f"  [{mark:>20s}] {mf.rel_path:<35s} {size_str:>10s}  ({tag})")
        if status != "OK" and mf.required:
            all_ok = False
    log.info("=" * 64)
    if all_ok:
        log.info("All required models are present.")
    else:
        log.warning("Some REQUIRED models are missing or invalid — the engine may not work.")


# ---------------------------------------------------------------------------
# Method 1: HuggingFace Hub
# ---------------------------------------------------------------------------
def download_huggingface(force: bool = False) -> Dict[str, str]:
    """Download ONNX models from InfiniFlow/deepdoc on HuggingFace Hub,
    then verify the VietOCR weight is present (it is NOT on HF).
    """
    try:
        from huggingface_hub import snapshot_download  # type: ignore[import-untyped]
    except ImportError:
        log.error(
            "huggingface_hub is not installed.  "
            "Install it with:  pip install huggingface_hub"
        )
        sys.exit(1)

    ONNX_DIR.mkdir(parents=True, exist_ok=True)

    log.info(f"Downloading ONNX models from HuggingFace repo '{HF_REPO_ID}' ...")
    log.info(f"  target directory: {ONNX_DIR}")

    snapshot_download(
        repo_id=HF_REPO_ID,
        local_dir=str(ONNX_DIR),
        local_dir_use_symlinks=False,
        force_download=force,
    )
    log.info("HuggingFace download complete.")

    _check_for_lfs_pointers()

    vietocr_weight = VIETOCR_WEIGHT_DIR / "vgg_seq2seq.pth"
    if not vietocr_weight.exists() or vietocr_weight.stat().st_size < 80_000_000:
        log.warning(
            f"VietOCR weight not found or too small at {vietocr_weight}.  "
            "The HuggingFace repo does not contain this file.  "
            "Use --method scp to fetch it from the EC2 server, or copy it manually."
        )

    results = verify_models()
    print_summary(results)
    return results


def _check_for_lfs_pointers() -> None:
    """Warn about any .onnx / .pth files that are still Git LFS pointers."""
    lfs_files: List[Path] = []
    for ext in ("*.onnx", "*.pth"):
        for fp in ONNX_DIR.rglob(ext):
            if _is_lfs_pointer(fp):
                lfs_files.append(fp)

    if lfs_files:
        log.warning(
            "The following files appear to be Git LFS pointer stubs "
            "(< 200 bytes and start with 'version https://git-lfs'):"
        )
        for fp in lfs_files:
            log.warning(f"  {fp}")
        log.warning(
            "You may need to run 'git lfs pull' inside the onnx directory, "
            "or use --method scp to get the real model files."
        )


# ---------------------------------------------------------------------------
# Method 2: SCP from EC2
# ---------------------------------------------------------------------------
def _run_scp(
    src: str,
    dst: Path,
    *,
    recursive: bool = False,
    key: Optional[Path] = None,
) -> None:
    key = key or SCP_KEY
    if not key.exists():
        raise FileNotFoundError(f"SSH key not found: {key}")

    cmd = [
        "scp",
        "-o", "StrictHostKeyChecking=no",
        "-i", str(key),
    ]
    if recursive:
        cmd.append("-r")
    cmd += [src, str(dst)]

    log.info(f"  > {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        log.error(f"SCP failed (exit {result.returncode}): {result.stderr.strip()}")
        raise RuntimeError(f"SCP failed: {result.stderr.strip()}")


def download_scp(key: Optional[Path] = None) -> Dict[str, str]:
    """Copy model files from the EC2 server over SCP."""
    key = key or SCP_KEY
    ONNX_DIR.mkdir(parents=True, exist_ok=True)
    VIETOCR_WEIGHT_DIR.mkdir(parents=True, exist_ok=True)

    log.info("Downloading ONNX models via SCP ...")
    log.info(f"  source:  {SCP_HOST}:{SCP_ONNX_SRC}/*")
    log.info(f"  target:  {ONNX_DIR}")

    _run_scp(
        f"{SCP_HOST}:{SCP_ONNX_SRC}/",
        ONNX_DIR,
        recursive=True,
        key=key,
    )

    log.info("Downloading VietOCR weight via SCP ...")
    log.info(f"  source:  {SCP_HOST}:{SCP_VIETOCR_SRC}")
    log.info(f"  target:  {VIETOCR_WEIGHT_DIR}")

    _run_scp(
        f"{SCP_HOST}:{SCP_VIETOCR_SRC}",
        VIETOCR_WEIGHT_DIR / "vgg_seq2seq.pth",
        key=key,
    )

    log.info("SCP download complete.")

    results = verify_models()
    print_summary(results)
    return results


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download / transfer model files for deepdoc_vietocr.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  python scripts/setup_models.py --method huggingface\n"
            "  python scripts/setup_models.py --method scp\n"
            "  python scripts/setup_models.py --verify\n"
        ),
    )
    parser.add_argument(
        "--method",
        choices=["huggingface", "scp"],
        help="Download method to use.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-download even if files exist (huggingface only).",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Only verify existing model files without downloading.",
    )
    parser.add_argument(
        "--ssh-key",
        type=Path,
        default=SCP_KEY,
        help=f"Path to SSH key for SCP method (default: {SCP_KEY}).",
    )
    return parser


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    if args.verify:
        results = verify_models()
        print_summary(results)
        missing_required = any(
            results.get(mf.rel_path) != "OK"
            for mf in EXPECTED_MODELS
            if mf.required
        )
        sys.exit(1 if missing_required else 0)

    if not args.method:
        parser.error("--method is required when not using --verify")

    if args.method == "huggingface":
        download_huggingface(force=args.force)
    elif args.method == "scp":
        download_scp(key=args.ssh_key)


if __name__ == "__main__":
    main()
