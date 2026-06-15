# -*- coding: utf-8 -*-
"""
Batch PDF → Markdown conversion using MinerU.

Supports two modes:
  - CLI mode:  Calls `mineru` subprocess for each PDF (recommended for batch).
  - API mode:  Uses MinerU's Python API directly (requires MinerU installed as a package).

Skips already-converted PDFs so interrupted runs can resume safely.
After conversion, moves .md files to a flat txt directory and optionally
deletes source PDFs that were successfully converted.
"""

import os
import re
import shutil
import subprocess
import sys
from typing import List, Set, Tuple

from config import (
    PDF_INPUT_DIR,
    MINERU_OUTPUT_DIR,
    TXT_OUTPUT_DIR,
    MAGIC_PDF_CONFIG,
    MINERU_BACKEND,
    MINERU_PARSE_METHOD,
    DELETE_PDF_AFTER_CONVERSION,
)
from utils import log, ensure_dir


def gather_pdfs(pdf_dir: str) -> List[str]:
    """Return sorted list of .pdf file paths in pdf_dir (case-insensitive .pdf / .PDF)."""
    if not os.path.isdir(pdf_dir):
        log(f"ERROR: PDF input directory not found: {pdf_dir}")
        return []
    pdfs = sorted(
        os.path.join(pdf_dir, f)
        for f in os.listdir(pdf_dir)
        if f.lower().endswith(".pdf")
    )
    log(f"Found {len(pdfs)} PDF file(s) in {pdf_dir}")
    return pdfs


def pdf_already_done(pdf_path: str) -> bool:
    """Check whether a PDF has already been converted by looking for its output folder."""
    folder_name = os.path.splitext(os.path.basename(pdf_path))[0]
    output_path = os.path.join(MINERU_OUTPUT_DIR, folder_name)
    if os.path.exists(output_path):
        # Check for .md files recursively (handles nested parse_method subfolder)
        for _root, _dirs, files in os.walk(output_path):
            if any(f.endswith(".md") for f in files):
                return True
    return False


# ── CLI mode (subprocess) ─────────────────────────────────────────────

def convert_one_cli(pdf_path: str) -> bool:
    """
    Convert a single PDF to Markdown via `mineru` CLI.
    Returns True on success, False on failure.
    """
    # Rename uppercase .PDF to .pdf if needed
    if pdf_path.endswith(".PDF"):
        new_path = pdf_path[:-4] + ".pdf"
        os.rename(pdf_path, new_path)
        log(f"Renamed: {os.path.basename(pdf_path)} → {os.path.basename(new_path)}")
        pdf_path = new_path

    name_no_ext = os.path.splitext(os.path.basename(pdf_path))[0]
    output_dir = os.path.join(MINERU_OUTPUT_DIR, name_no_ext)

    cmd = [
        "conda", "run", "-n", "pdfmd", "--no-capture-output",
        "mineru",
        "-p", pdf_path,
        "-o", output_dir,
        "-b", MINERU_BACKEND,
        "-m", MINERU_PARSE_METHOD,
    ]

    log(f"Converting: {os.path.basename(pdf_path)}  (backend={MINERU_BACKEND})")

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if result.returncode != 0:
            log(f"  ✗ FAILED (exit {result.returncode})")
            # Print last few lines of stderr for debugging
            stderr_tail = result.stderr.strip().split("\n")[-5:]
            for line in stderr_tail:
                log(f"    stderr: {line}")
            return False
        log(f"  ✓ OK")
        return True
    except subprocess.TimeoutExpired:
        log(f"  ✗ TIMEOUT (>1 hour)")
        return False
    except FileNotFoundError:
        log("  ✗ ERROR: `mineru` command not found. Is MinerU installed and on PATH?")
        sys.exit(1)


def batch_convert_cli(pdf_paths: List[str]) -> Tuple[int, int, int]:
    """
    Convert all PDFs using the CLI. Tracks skips, successes, failures.
    Returns (skipped, success, fail).
    """
    skipped = success = fail = 0
    for i, pdf_path in enumerate(pdf_paths, 1):
        name = os.path.basename(pdf_path)
        log(f"[{i}/{len(pdf_paths)}] {name}")

        if pdf_already_done(pdf_path):
            log(f"  → Skipped (already converted)")
            skipped += 1
            continue

        if convert_one_cli(pdf_path):
            success += 1
        else:
            fail += 1

    return skipped, success, fail


# ── API mode (Python SDK) ─────────────────────────────────────────────

def convert_one_api(pdf_path: str) -> bool:
    """
    Convert a single PDF using MinerU's Python API (do_parse).
    Requires: pip install mineru
    """
    try:
        from mineru.cli.common import do_parse, read_fn
    except ImportError:
        log("✗ ERROR: mineru Python package not installed. Run: pip install mineru")
        return False

    name_no_ext = os.path.splitext(os.path.basename(pdf_path))[0]
    output_dir = os.path.join(MINERU_OUTPUT_DIR, name_no_ext)
    try:
        pdf_bytes = read_fn(pdf_path)
        do_parse(
            output_dir=output_dir,
            pdf_file_names=[name_no_ext],
            pdf_bytes_list=[pdf_bytes],
            p_lang_list=["ch"],
            backend=MINERU_BACKEND,
            parse_method=MINERU_PARSE_METHOD,
        )
        log(f"  ✓ OK (API)")
        return True
    except Exception as e:
        log(f"  ✗ FAILED (API): {e}")
        return False


def batch_convert_api(pdf_paths: List[str]) -> Tuple[int, int, int]:
    skipped = success = fail = 0
    for i, pdf_path in enumerate(pdf_paths, 1):
        name = os.path.basename(pdf_path)
        log(f"[{i}/{len(pdf_paths)}] {name}")
        if pdf_already_done(pdf_path):
            log(f"  → Skipped (already converted)")
            skipped += 1
            continue
        if convert_one_api(pdf_path):
            success += 1
        else:
            fail += 1
    return skipped, success, fail


# ── Post-conversion: move .md → .txt ──────────────────────────────────

def move_md_to_txt(source_dir: str = None, target_dir: str = None) -> Tuple[int, int]:
    """
    Walk source_dir, find every .md file, copy to target_dir as .txt.
    Handles both:
      - Old structure: output/<pdf_name>/<pdf_name>.md
      - New structure: output/<pdf_name>/<parse_method>/<pdf_name>.md
    Returns (copied, missing_folders_deleted).
    """
    source_dir = source_dir or MINERU_OUTPUT_DIR
    target_dir = target_dir or TXT_OUTPUT_DIR

    os.makedirs(target_dir, exist_ok=True)
    copied = 0
    missing_folders = []

    if not os.path.isdir(source_dir):
        log(f"WARNING: source directory does not exist: {source_dir}")
        return 0, 0

    # Walk recursively to find all .md files
    for root, dirs, files in os.walk(source_dir):
        for f in files:
            if f.endswith(".md"):
                src = os.path.join(root, f)
                dst = os.path.join(target_dir, os.path.splitext(f)[0] + ".txt")
                shutil.copyfile(src, dst)
                copied += 1

    # Delete empty output folders
    deleted = 0
    if os.path.isdir(source_dir):
        for entry in os.listdir(source_dir):
            entry_path = os.path.join(source_dir, entry)
            if os.path.isdir(entry_path):
                # Check if this folder tree contains any .md file
                has_md = False
                for root, dirs, files in os.walk(entry_path):
                    if any(f.endswith(".md") for f in files):
                        has_md = True
                        break
                if not has_md:
                    shutil.rmtree(entry_path, ignore_errors=True)
                    log(f"Deleted empty output folder: {entry_path}")
                    deleted += 1

    log(f"Moved {copied} .md → .txt files to {target_dir}")
    log(f"Removed {deleted} empty output folder(s)")
    return copied, deleted


# ── Post-conversion: delete source PDFs (optional) ────────────────────

def delete_converted_pdfs(pdf_dir: str = None, output_dir: str = None) -> int:
    """
    Delete PDFs from pdf_dir that have a corresponding output folder in output_dir.
    Returns count of deleted PDFs.
    """
    pdf_dir = pdf_dir or PDF_INPUT_DIR
    output_dir = output_dir or MINERU_OUTPUT_DIR
    deleted = 0

    for fname in os.listdir(pdf_dir):
        if not fname.lower().endswith(".pdf"):
            continue
        folder_name = os.path.splitext(fname)[0]
        folder_path = os.path.join(output_dir, folder_name)
        if os.path.isdir(folder_path):
            pdf_path = os.path.join(pdf_dir, fname)
            os.remove(pdf_path)
            log(f"Deleted source PDF: {fname}")
            deleted += 1

    log(f"Deleted {deleted} source PDF(s)")
    return deleted


# ── Main entry point ──────────────────────────────────────────────────

def run_pdf_to_md(mode: str = "cli"):
    """
    Full PDF→MD pipeline:
      1. Gather PDFs
      2. Convert each (CLI or API)
      3. Move .md files → flat .txt output
      4. Optionally delete source PDFs
    """
    log("=" * 60)
    log("STEP: PDF → Markdown conversion")
    log(f"PDF input:     {PDF_INPUT_DIR}")
    log(f"Output:        {MINERU_OUTPUT_DIR}")
    log(f"Mode:          {mode}")
    log("=" * 60)

    pdf_paths = gather_pdfs(PDF_INPUT_DIR)
    if not pdf_paths:
        log("No PDFs found. Exiting.")
        return

    convert_fn = batch_convert_cli if mode == "cli" else batch_convert_api
    skipped, success, fail = convert_fn(pdf_paths)

    log(f"Conversion complete: {success} ok, {fail} failed, {skipped} skipped")

    # Move .md files to flat txt directory
    if success > 0 or skipped > 0:
        move_md_to_txt()

    # Optional: delete converted source PDFs
    if DELETE_PDF_AFTER_CONVERSION:
        delete_converted_pdfs()

    log("PDF → Markdown step finished.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Batch PDF → Markdown via MinerU")
    parser.add_argument(
        "--mode", choices=["cli", "api"], default="cli",
        help="Conversion mode: 'cli' uses mineru subprocess, 'api' uses Python SDK (default: cli)",
    )
    args = parser.parse_args()
    run_pdf_to_md(mode=args.mode)
