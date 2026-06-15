#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
PDF → Markdown → Text Cleaning Pipeline
=======================================
A standalone tool that:
  1. Batch-converts PDF files to Markdown using MinerU
  2. Cleans the extracted text:
     - Removes LaTeX fragments
     - Converts fullwidth → halfwidth characters
     - Removes image references
     - Normalizes spaces
     - Removes "References" sections
     - Filters short / noisy / English-heavy lines
     - Splits long lines at Chinese periods

Usage
-----
    # Full pipeline (PDF → MD → Clean)
    python main.py full

    # PDF → MD only
    python main.py pdf2md                    # CLI mode (default)
    python main.py pdf2md --mode api         # API mode (Python SDK)

    # Text cleaning only (from existing txt files)
    python main.py clean                     # from default txt directory
    python main.py clean --input path/to/txt

    # Clean a single file
    python main.py clean-file --input file.txt --output cleaned.txt
"""

import argparse
import os
import sys

# Ensure the project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import TXT_OUTPUT_DIR
from utils import log, ensure_dir


def cmd_full(args):
    """Run the complete pipeline: PDF → MD, then text cleaning."""
    import shutil
    from pdf_to_md import run_pdf_to_md
    from txt_clean import run_clean
    from config import TXT_OUTPUT_DIR

    log("╔══════════════════════════════════════════════════════════╗")
    log("║       PDF → Markdown → Text Cleaning Pipeline           ║")
    log("╚══════════════════════════════════════════════════════════╝")

    # Step 1: PDF → Markdown
    run_pdf_to_md(mode=getattr(args, 'mode', 'cli'))

    # Step 2: Text cleaning
    run_clean()

    # Step 3: Clean up intermediate directories (keep only final.txt and magic-pdf/)
    # magic-pdf/ is kept so that pdf_already_done() can skip converted PDFs on re-run
    if os.path.isdir(TXT_OUTPUT_DIR):
        shutil.rmtree(TXT_OUTPUT_DIR)
    log("Cleaned up intermediate files. Kept magic-pdf/ for resume tracking.")


def cmd_pdf2md(args):
    """Run only the PDF → Markdown step."""
    from pdf_to_md import run_pdf_to_md
    run_pdf_to_md(mode=getattr(args, 'mode', 'cli'))


def cmd_clean(args):
    """Run only the text cleaning step."""
    from txt_clean import run_clean
    input_dir = getattr(args, 'input', None) or TXT_OUTPUT_DIR
    run_clean(input_dir=input_dir)


def cmd_clean_file(args):
    """Clean a single .txt / .md file."""
    from txt_clean import clean_single_file
    if not args.input or not args.output:
        print("ERROR: --input and --output are required for clean-file.")
        sys.exit(1)
    clean_single_file(args.input, args.output)


def main():
    parser = argparse.ArgumentParser(
        description="PDF → Markdown → Text Cleaning Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py full                     # Full pipeline
  python main.py pdf2md                   # Only PDF → MD (CLI mode)
  python main.py pdf2md --mode api        # Only PDF → MD (API mode)
  python main.py clean                    # Only clean (default txt dir)
  python main.py clean --input my_txt/    # Only clean (custom dir)
  python main.py clean-file --input a.txt --output b.txt
        """,
    )
    sub = parser.add_subparsers(dest="command", help="Sub-command")

    # full
    p_full = sub.add_parser("full", help="Run full pipeline")
    p_full.add_argument("--mode", choices=["cli", "api"], default="cli",
                        help="PDF conversion mode (default: cli)")
    p_full.set_defaults(func=cmd_full)

    # pdf2md
    p_pdf = sub.add_parser("pdf2md", help="PDF → Markdown only")
    p_pdf.add_argument("--mode", choices=["cli", "api"], default="cli",
                       help="Conversion mode (default: cli)")
    p_pdf.set_defaults(func=cmd_pdf2md)

    # clean
    p_clean = sub.add_parser("clean", help="Text cleaning only")
    p_clean.add_argument("--input", "-i", default=None,
                         help="Directory of .txt files (default: output/txt)")
    p_clean.set_defaults(func=cmd_clean)

    # clean-file
    p_cf = sub.add_parser("clean-file", help="Clean a single file")
    p_cf.add_argument("--input", "-i", required=True, help="Input .txt file")
    p_cf.add_argument("--output", "-o", required=True, help="Output .txt file")
    p_cf.set_defaults(func=cmd_clean_file)

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    # Create output directories up front
    ensure_dir(os.path.join(os.path.dirname(__file__), "output"))

    args.func(args)


if __name__ == "__main__":
    main()
