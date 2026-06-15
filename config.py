# -*- coding: utf-8 -*-
"""
Central configuration for the PDF→MD→Clean pipeline.
Override any setting via environment variables or by editing this file directly.
"""

import os

# ── Paths ──────────────────────────────────────────────────────────────
# All paths are relative to the project root. Change BASE_DIR if needed.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Input: PDF files directory
PDF_INPUT_DIR = os.path.join(BASE_DIR, "pdf_input")

# MinerU output directory (where magic-pdf writes per-PDF sub-folders)
MINERU_OUTPUT_DIR = os.path.join(BASE_DIR, "output", "magic-pdf")

# Intermediate & final text output directories
TXT_OUTPUT_DIR = os.path.join(BASE_DIR, "output", "txt")          # raw .md → .txt (from MinerU output)
CLEAN_STAGE1_DIR = os.path.join(BASE_DIR, "output", "stage1")     # LaTeX removal + fullwidth→halfwidth + image removal
CLEAN_STAGE2_DIR = os.path.join(BASE_DIR, "output", "stage2")     # space normalization
CLEAN_STAGE3_DIR = os.path.join(BASE_DIR, "output", "stage3")     # references removal
MERGED_FILE = os.path.join(BASE_DIR, "output", "all.txt")         # merged single file
FINAL_OUTPUT = os.path.join(BASE_DIR, "output", "final.txt")      # final cleaned output

# ── MinerU settings ──────────────────────────────────────────────────
# Backend: "pipeline" (general), "hybrid-auto-engine" (high accuracy, local),
#          "vlm-auto-engine" (VLM, local), "hybrid-http-client" / "vlm-http-client" (remote)
MINERU_BACKEND = "pipeline"

# Parse method: "auto" (default), "txt" (text extraction), "ocr" (OCR)
MINERU_PARSE_METHOD = "auto"

# Path to magic-pdf.json configuration file
MAGIC_PDF_CONFIG = os.path.join(BASE_DIR, "magic-pdf.json")

# ── Text cleaning thresholds ──────────────────────────────────────────
# Lines shorter than this (chars) are removed
MIN_LINE_LENGTH = 20

# Lines exceeding this length are split at Chinese periods
MAX_LINE_LENGTH = 200

# Lines with English-letter ratio above this are removed (0.0–1.0)
MAX_ENGLISH_RATIO = 0.2

# Characters that trigger line removal when they appear as the first char
REMOVE_FIRST_CHARS = {"图", "表", "#"}

# ── Misc ──────────────────────────────────────────────────────────────
# Log file path
LOG_FILE = os.path.join(BASE_DIR, "pipeline.log")

# Delete original PDF after successful conversion? (default: False)
DELETE_PDF_AFTER_CONVERSION = False
