#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
逐一处理 PDF → Markdown → 清理文本，追加到 output/final.txt
已处理记录只写 PDF 名（不含路径），存在 output/done.txt 中节省内存。
"""

import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (
    PDF_INPUT_DIR,
    MINERU_OUTPUT_DIR,
    FINAL_OUTPUT,
    MINERU_BACKEND,
    MINERU_PARSE_METHOD,
    MIN_LINE_LENGTH,
    MAX_LINE_LENGTH,
    MAX_ENGLISH_RATIO,
    REMOVE_FIRST_CHARS,
)
from utils import log, ensure_dir

DONE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output", "done.txt")


# ── Done-list helpers ──────────────────────────────────────────────────

def load_done() -> set:
    """Load set of already-processed PDF names (stem only, no extension)."""
    if not os.path.exists(DONE_FILE):
        return set()
    with open(DONE_FILE, "r", encoding="utf-8") as f:
        return {line.strip() for line in f if line.strip()}


def mark_done(name: str):
    """Append a PDF stem name to the done list."""
    ensure_dir(os.path.dirname(DONE_FILE))
    with open(DONE_FILE, "a", encoding="utf-8") as f:
        f.write(name + "\n")


# ── PDF → Markdown (CLI) ───────────────────────────────────────────────

def convert_pdf(pdf_path: str) -> str | None:
    """
    Convert one PDF with mineru CLI.
    Returns path to the .md file on success, None on failure.
    """
    name = os.path.splitext(os.path.basename(pdf_path))[0]
    out_dir = os.path.join(MINERU_OUTPUT_DIR, name)

    # Check if already converted
    if os.path.isdir(out_dir):
        for root, _, files in os.walk(out_dir):
            for f in files:
                if f.endswith(".md"):
                    return os.path.join(root, f)

    cmd = [
        "conda", "run", "-n", "pdfmd", "--no-capture-output",
        "mineru",
        "-p", pdf_path,
        "-o", out_dir,
        "-b", MINERU_BACKEND,
        "-m", MINERU_PARSE_METHOD,
    ]
    log(f"  Converting: {os.path.basename(pdf_path)}")
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if result.returncode != 0:
            log(f"  FAILED (exit {result.returncode}): {result.stderr.strip()[-200:]}")
            return None
    except subprocess.TimeoutExpired:
        log(f"  TIMEOUT")
        return None
    except FileNotFoundError:
        log("  ERROR: mineru not found")
        sys.exit(1)

    # Find produced .md file
    for root, _, files in os.walk(out_dir):
        for f in files:
            if f.endswith(".md"):
                return os.path.join(root, f)
    log(f"  No .md produced")
    return None


# ── Text cleaning (inline, no temp dirs) ──────────────────────────────

LATEX_REPLACEMENTS = [
    (r'\$', ''),
    (r'\\mathrm\{([^}]*)\}', r'\1'),
    (r'\\text\{([^}]*)\}', r'\1'),
    (r'\\mathbf\{([^}]*)\}', r'\1'),
    (r'\\mathit\{([^}]*)\}', r'\1'),
    (r'\{([^}]*)\}', r'\1'),
    (r'\\pm', '±'),
    (r'\\mp', '∓'),
    (r'\\times', '×'),
    (r'\\cdot', '·'),
    (r'\\left\(', '('),
    (r'\\right\)', ')'),
    (r'\\left\[', '['),
    (r'\\right\]', ']'),
    (r'\\rightarrow', '→'),
    (r'\\longrightarrow', '→'),
    (r'\\leftarrow', '←'),
    (r'\\sim', '~'),
    (r'\\approx', '≈'),
    (r'\\geq', '≥'),
    (r'\\leq', '≤'),
    (r'\\neq', '≠'),
    (r'\\sqrt\{([^}]*)\}', r'√(\1)'),
    (r'\\mathrm', ''),
    (r'\\text', ''),
    (r'\\', ''),
]

REF_PATTERN = re.compile(r'^\[?\d+[\].]')


def clean_text(text: str) -> list[str]:
    """
    Clean MD text and return list of filtered lines ready to append to final.txt.
    Runs entirely in memory — no temp files.
    """
    # Stage 1: LaTeX, HTML tags, fullwidth, images, blanks
    for pattern, replacement in LATEX_REPLACEMENTS:
        text = re.sub(pattern, replacement, text)
    text = re.sub(r'<sup>(.*?)</sup>', r'\1', text)
    text = re.sub(r'<sub>(.*?)</sub>', r'\1', text)

    # fullwidth → halfwidth
    result = []
    for char in text:
        code = ord(char)
        if code == 0x3000:
            result.append(' ')
        elif 0xFF01 <= code <= 0xFF5E:
            result.append(chr(code - 0xFEE0))
        else:
            result.append(char)
    text = ''.join(result)

    text = re.sub(r'^!\[.*?\]\(.*?\)\s*$', '', text, flags=re.MULTILINE)
    lines = [l for l in text.splitlines() if l.strip()]

    # Stage 2: space normalization
    normalized = []
    for line in lines:
        line = re.sub(r'(?<=\b\w) (?=\w\b)', '', line)
        line = re.sub(r'\s{3,}', ' ', line)
        normalized.append(line)
    lines = normalized

    # Stage 3: remove references section
    last_ref = -1
    for i, line in enumerate(lines):
        if "参考文献" in line:
            last_ref = i
    if last_ref != -1:
        lines = lines[:last_ref]

    # Aggregate filter
    kept = []
    for line in lines:
        s = line.strip()
        if not s:
            continue
        if "参考文献" in s:
            continue
        if REF_PATTERN.match(s):
            continue
        fc = s[0]
        if fc in REMOVE_FIRST_CHARS:
            continue
        if 'A' <= fc <= 'Z' or 'a' <= fc <= 'z':
            continue
        alpha = sum(1 for c in s if 'A' <= c <= 'Z' or 'a' <= c <= 'z')
        if alpha / len(s) > MAX_ENGLISH_RATIO:
            continue
        # Split long lines
        if len(s) > MAX_LINE_LENGTH:
            sentences = [x.strip() for x in s.split('。') if x.strip()]
            for sent in sentences:
                if len(sent) >= MIN_LINE_LENGTH:
                    kept.append(sent + '。')
        else:
            if len(s) >= MIN_LINE_LENGTH:
                kept.append(s)

    return kept


# ── Main loop ──────────────────────────────────────────────────────────

def main():
    ensure_dir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "output"))
    ensure_dir(os.path.dirname(FINAL_OUTPUT))

    done = load_done()

    pdfs = sorted(
        os.path.join(PDF_INPUT_DIR, f)
        for f in os.listdir(PDF_INPUT_DIR)
        if f.lower().endswith(".pdf")
    )
    log(f"Found {len(pdfs)} PDFs. Already done: {len(done)}")

    for i, pdf_path in enumerate(pdfs, 1):
        name = os.path.splitext(os.path.basename(pdf_path))[0]
        log(f"[{i}/{len(pdfs)}] {name}")

        if name in done:
            log(f"  Skip (already done)")
            continue

        md_path = convert_pdf(pdf_path)
        if md_path is None:
            log(f"  Skipping (conversion failed)")
            continue

        try:
            with open(md_path, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            log(f"  Cannot read md: {e}")
            continue

        lines = clean_text(text)
        if not lines:
            log(f"  No content after cleaning")
            mark_done(name)
            # 删除中间 magic-pdf 目录
            magic_pdf_dir = os.path.join(MINERU_OUTPUT_DIR, name)
            if os.path.isdir(magic_pdf_dir):
                shutil.rmtree(magic_pdf_dir)
                log(f"  Cleaned magic-pdf/{name}")
            continue

        with open(FINAL_OUTPUT, "a", encoding="utf-8") as f:
            for line in lines:
                f.write(line + "\n")

        log(f"  Appended {len(lines)} lines to final.txt")
        mark_done(name)

        # 删除中间 magic-pdf 目录，释放磁盘空间
        magic_pdf_dir = os.path.join(MINERU_OUTPUT_DIR, name)
        if os.path.isdir(magic_pdf_dir):
            shutil.rmtree(magic_pdf_dir)
            log(f"  Cleaned magic-pdf/{name}")

    log("All done.")


if __name__ == "__main__":
    main()
