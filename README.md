# GLM-OCR

Production OCR service for Vietnamese banking documents. CPU-only, no GPU required.

## Engine

**DeepDoc + VietOCR** — PaddleOCR text detection (ONNX) + VietOCR Seq2Seq recognition (PyTorch).

- 100% success rate (40/40 test images)
- ~6.4s/page on 4 vCPU
- 2x more accurate Vietnamese diacritics than PaddleOCR v5

## Supported Formats

PNG, JPG, JPEG, PDF (native + scanned), DOCX, XLSX

## Quick Start

```bash
# 1. Clone
git clone https://github.com/Qismeeee/GLM-OCR.git
cd GLM-OCR

# 2. Create venv & install deps (CPU-only PyTorch)
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install torch torchvision --extra-index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt

# 3. Download models (~500MB) — choose one method:
# Option A: Git LFS (models are in engines/deepdoc_vietocr via LFS)
cd engines/deepdoc_vietocr && git lfs pull && cd ../..
# Option B: SCP from EC2
python scripts/setup_models.py --method scp

# 4. Verify setup
python scripts/verify_local_setup.py

# 5. Run
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/documents/upload` | Upload document |
| POST | `/api/v1/documents/parse` | OCR parse document |
| GET | `/api/v1/documents/list` | List documents |
| GET | `/api/v1/documents/download/{doc_id}` | Download result |
| DELETE | `/api/v1/documents/clear` | Clear all |
| GET | `/health` | Health check |

Swagger UI: `http://localhost:8000/docs`

## Project Structure

```
GLM-OCR/
├── src/
│   ├── api/endpoints/        # FastAPI routes
│   ├── config/               # Settings, constants
│   ├── core/                 # OCR engine, parsers, document processor
│   ├── models/               # Domain models
│   ├── services/             # Application services
│   └── utils/                # Logging, exceptions
├── engines/
│   └── deepdoc_vietocr/      # OCR engine (cloned from GitHub)
│       ├── module/           # OCR, layout, table structure
│       ├── onnx/             # ONNX models (det, layout, tsr)
│       └── vietocr/weight/   # VietOCR weights (vgg_seq2seq.pth)
├── tests/                    # Unit + integration tests (56 tests)
├── scripts/                  # Setup, verify, package scripts
├── docs/                     # Benchmark reports
└── requirements.txt
```

## Testing

```bash
pytest tests/ -v
```

## Kaggle Packaging

```bash
python scripts/package_for_kaggle.py
# Output: dist/glm-ocr-package.zip — upload to Kaggle as dataset
```

## Requirements

- Python 3.10+
- 8GB+ RAM
- CPU only (no GPU needed)

## License

MIT
