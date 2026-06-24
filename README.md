# PDF → Markdown → Text Cleaning Pipeline

A standalone tool that batch-converts PDF files to Markdown using [MinerU](https://github.com/opendatalab/MinerU), then runs a multi-stage text cleaning pipeline optimized for Chinese academic literature.

Results are appended directly to `output/final.txt`. Processed PDFs are tracked in `output/done.txt` so interrupted runs resume safely. Intermediate MinerU output is deleted after each PDF to save disk space.

## Directory structure

```
pdf_md_pipeline/
├── run_one_by_one.py    # Entry point — run this
├── config.py            # All settings in one place
├── utils.py             # Shared logging & helpers
├── requirements.txt     # Python dependencies
├── magic-pdf.json       # MinerU configuration template
├── pdf_input/           # ← Drop your PDFs here
└── output/
    ├── done.txt         #   Processed PDF names (resume tracking)
    └── final.txt        #   Final cleaned output (appended incrementally)
```

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Install MinerU
pip install magic-pdf

# 3. Edit magic-pdf.json — set model directory and device (cuda/cpu)

# 4. Put your PDFs in pdf_input/

# 5. Run
python run_one_by_one.py
```

Re-running is safe: already-processed PDFs (tracked in `done.txt`) are skipped automatically.

## Text cleaning pipeline

Each PDF's Markdown is cleaned in memory before being appended to `final.txt`:

| Stage | What it does |
|-------|-------------|
| **1** | Remove LaTeX fragments → convert common LaTeX symbols (×, ±, →, …) → fullwidth→halfwidth → strip `![](images/...)` lines |
| **2** | Remove single spaces between letters (`A B C` → `ABC`) → collapse 3+ spaces to one |
| **3** | Truncate at last occurrence of "参考文献" |
| **Filter** | Drop lines starting with 图/表/# or A–Z/a–z → drop lines with >20% English → split lines >200 chars at 。→ drop lines <20 chars |

## Configuration

Edit `config.py` to adjust thresholds and paths:

```python
MIN_LINE_LENGTH = 20        # Drop lines shorter than this
MAX_LINE_LENGTH = 200       # Split lines longer than this
MAX_ENGLISH_RATIO = 0.2     # Drop lines with English ratio above this
MINERU_BACKEND = "pipeline" # "pipeline" / "hybrid-auto-engine" / "vlm-auto-engine"
MINERU_PARSE_METHOD = "auto" # "auto" / "txt" / "ocr"
DELETE_PDF_AFTER_CONVERSION = False
```

## MinerU setup

1. Install: `pip install magic-pdf`
2. Download models into `PDF-Extract-Kit/models/` (or configure path in `magic-pdf.json`)
3. Set `device-mode` (`"cuda"` or `"cpu"`) in `magic-pdf.json`
4. Test with a single PDF before batch processing

### Common issues

- **`.PDF` uppercase extension**: rename to lowercase before dropping into `pdf_input/`.
- **Conversion fails on some PDFs**: scan-based or heavily formatted PDFs may fail. Try `MINERU_PARSE_METHOD = "ocr"` in `config.py`, or pre-process with WPS to regenerate the PDF.
- **`mineru` not found**: ensure MinerU is installed and its bin directory is on your PATH.
