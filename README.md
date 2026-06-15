# PDF → Markdown → Text Cleaning Pipeline

A standalone tool that batch-converts PDF files to Markdown using [MinerU](https://github.com/opendatalab/MinerU), then runs a multi-stage text cleaning pipeline optimized for Chinese academic literature.

## Directory structure

```
pdf_md_pipeline/
├── main.py              # CLI entry point (run this)
├── config.py            # All settings in one place
├── pdf_to_md.py         # Batch PDF → Markdown via MinerU
├── txt_clean.py         # Text cleaning pipeline
├── utils.py             # Shared logging & helpers
├── requirements.txt     # Python dependencies
├── magic-pdf.json       # MinerU configuration template
├── pdf_input/           # ← Drop your PDFs here
└── output/              # ← All results land here
    ├── magic-pdf/       #   Per-PDF MinerU output folders
    ├── txt/             #   .md files copied as .txt
    ├── stage1/          #   After LaTeX + fullwidth + image removal
    ├── stage2/          #   After space normalization
    ├── stage3/          #   After references removal
    ├── all.txt          #   Merged file
    └── final.txt        #   Final cleaned output
```

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Install MinerU (if not already installed)
pip install magic-pdf

# 3. Edit magic-pdf.json to set your model directory and device
#    (see MinerU documentation for details)

# 4. Put your PDFs in pdf_input/

# 5. Run the full pipeline
python main.py full

# Or run individual steps:
python main.py pdf2md            # PDF → Markdown only
python main.py clean             # Text cleaning only
```

## Usage

```
python main.py full                     # Full pipeline (PDF→MD→Clean)
python main.py pdf2md                   # PDF→MD only (CLI mode, recommended)
python main.py pdf2md --mode api        # PDF→MD only (Python API mode)
python main.py clean                    # Clean existing txt files
python main.py clean --input my_txt/    # Clean from a custom directory
python main.py clean-file -i a.txt -o b.txt   # Clean a single file
```

## PDF conversion

Uses [MinerU](https://github.com/opendatalab/MinerU) under the hood.

- **CLI mode** (default): calls `magic-pdf` as a subprocess. Recommended for batch processing — more robust, better skip/resume.
- **API mode**: uses MinerU's Python API (`UNIPipe`). Requires `magic-pdf` installed.

Supports automatic skip of already-converted PDFs (checks output folder existence), so interrupted runs can be resumed safely.

## Text cleaning pipeline

### Per-file stages

| Stage | What it does |
|-------|-------------|
| **1** | Remove LaTeX fragments (`\mathrm{Au}`, `$...$`, `\{...\}`, etc.) → Convert fullwidth characters to halfwidth → Remove `![](images/...)` lines → Remove blank lines |
| **2** | Remove single spaces between individual letters (`A B C` → `ABC`) → Collapse 3+ consecutive spaces to one |
| **3** | Find the **last** occurrence of "参考文献" (References) and delete that line + everything after it |

### Aggregate stages (after merging all files)

| Step | What it does |
|------|-------------|
| **Merge** | Combine all .txt files into `all.txt` |
| **Short-line filter** | Remove lines with < 20 characters |
| **First-char filter** | Remove lines starting with 图/表/#/A-Z/a-z |
| **English-ratio filter** | Remove lines where >20% of characters are English letters |
| **Long-line split** | Split lines > 200 characters at Chinese periods (。) |
| **Final filter** | Remove lines < 20 characters again after splitting |

## Configuration

Edit `config.py` to adjust thresholds, paths, and MinerU settings:

```python
# Tweak these to your needs:
MIN_LINE_LENGTH = 20        # Drop lines shorter than this
MAX_LINE_LENGTH = 200       # Split lines longer than this
MAX_ENGLISH_RATIO = 0.2     # Drop lines with English ratio above this
MINERU_MODEL_MODE = "lite"  # "lite" (fast) or "full" (accurate)
DELETE_PDF_AFTER_CONVERSION = False  # Delete PDFs after conversion?
```

## MinerU setup

1. Install MinerU: `pip install magic-pdf` (or follow [official docs](https://github.com/opendatalab/MinerU))
2. Download models into `PDF-Extract-Kit/models/` (or configure path in `magic-pdf.json`)
3. Edit `magic-pdf.json` to set `device-mode` (`"cuda"` or `"cpu"`) and model paths
4. On first run, test with a single PDF to verify the setup

### Common issues

- **`.PDF` uppercase extension**: The pipeline auto-renames to lowercase.
- **Conversion fails on some PDFs**: Scan-based PDFs or those with heavy formatting may fail. Try `--mode full` for higher accuracy, or pre-process with WPS/other tools to generate image-based PDFs.
- **`magic-pdf` not found**: Ensure MinerU is installed and its bin directory is on your PATH.
