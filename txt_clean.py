# -*- coding: utf-8 -*-
"""
Text cleaning pipeline for PDF-converted Markdown / plain-text files.

Stages
------
1. LaTeX fragment removal → fullwidth→halfwidth → image-tag removal → blank-line removal
2. Space normalization: remove single spaces between letters, collapse 3+ spaces
3. References removal: delete the last "参考文献" line and everything after it
4. Merge: combine all .txt files in a directory into one
5. Line-level filtering:
   - Drop lines shorter than MIN_LINE_LENGTH
   - Drop lines starting with 图/表/#/English letters
   - Drop lines whose English-letter ratio exceeds MAX_ENGLISH_RATIO
6. Split long lines (>MAX_LINE_LENGTH) at Chinese periods (。)
7. Re-filter short lines after splitting
"""

import os
import re
from typing import List

from config import (
    CLEAN_STAGE1_DIR,
    CLEAN_STAGE2_DIR,
    CLEAN_STAGE3_DIR,
    MERGED_FILE,
    FINAL_OUTPUT,
    TXT_OUTPUT_DIR,
    MIN_LINE_LENGTH,
    MAX_LINE_LENGTH,
    MAX_ENGLISH_RATIO,
    REMOVE_FIRST_CHARS,
)
from utils import log, ensure_dir


# ═══════════════════════════════════════════════════════════════════════
#  Per-file cleaning helpers
# ═══════════════════════════════════════════════════════════════════════

# ── Rule definitions (centralized, easy to extend) ────────────────────

LATEX_REPLACEMENTS = [
    (r'\$', ''),                              # remove all $
    (r'\\mathrm\{([^}]*)\}', r'\1'),           # \mathrm{...} → ...
    (r'\\text\{([^}]*)\}', r'\1'),             # \text{...} → ...
    (r'\\mathbf\{([^}]*)\}', r'\1'),           # \mathbf{...} → ...
    (r'\\mathit\{([^}]*)\}', r'\1'),           # \mathit{...} → ...
    (r'\{([^}]*)\}', r'\1'),                   # {content} → content
    (r'\\pm', '±'),                             # \pm → ±
    (r'\\mp', '∓'),                             # \mp → ∓
    (r'\\times', '×'),                          # \times → ×
    (r'\\cdot', '·'),                           # \cdot → ·
    (r'\\left\(', '('),                         # \left( → (
    (r'\\right\)', ')'),                        # \right) → )
    (r'\\left\[', '['),                         # \left[ → [
    (r'\\right\]', ']'),                        # \right] → ]
    (r'\\rightarrow', '→'),                     # \rightarrow → →
    (r'\\longrightarrow', '→'),                 # longrightarrow → →
    (r'\\leftarrow', '←'),                      # \leftarrow → ←
    (r'\\sim', '~'),                            # \sim → ~
    (r'\\approx', '≈'),                         # \approx → ≈
    (r'\\geq', '≥'),                            # \geq → ≥
    (r'\\leq', '≤'),                            # \leq → ≤
    (r'\\neq', '≠'),                            # \neq → ≠
    (r'\\sqrt\{([^}]*)\}', r'√(\1)'),           # \sqrt{x} → √(x)
    (r'\\mathrm', ''),                          # bare \mathrm
    (r'\\text', ''),                            # bare \text
    (r'\\', ''),                                 # remove remaining backslashes
]


def convert_latex_to_plain(text: str) -> str:
    """Remove/replace LaTeX math fragments. Applies rules in order."""
    for pattern, replacement in LATEX_REPLACEMENTS:
        text = re.sub(pattern, replacement, text)
    return text


def fullwidth_to_halfwidth(text: str) -> str:
    """Convert fullwidth characters (CJK) to halfwidth ASCII equivalents."""
    result = []
    for char in text:
        code = ord(char)
        if code == 0x3000:          # fullwidth space
            result.append(chr(0x0020))
        elif 0xFF01 <= code <= 0xFF5E:
            result.append(chr(code - 0xFEE0))
        else:
            result.append(char)
    return ''.join(result)


def remove_html_tags(text: str) -> str:
    """Remove <sup>...</sup> and <sub>...</sub> tags, keeping their content."""
    text = re.sub(r'<sup>(.*?)</sup>', r'\1', text)
    text = re.sub(r'<sub>(.*?)</sub>', r'\1', text)
    return text


def remove_image_lines(text: str) -> str:
    """Remove lines that are Markdown image references like ![](images/...)."""
    # Match lines consisting solely of (or dominated by) an image tag
    return re.sub(r'^!\[.*?\]\(.*?\)\s*$', '', text, flags=re.MULTILINE)


def remove_blank_lines(text: str) -> str:
    """Remove empty / whitespace-only lines."""
    return '\n'.join(line for line in text.splitlines() if line.strip())


# ── Stage 1 ───────────────────────────────────────────────────────────

def clean_stage1(input_dir: str, output_dir: str):
    """
    Per-file: LaTeX → plain, fullwidth→halfwidth, remove image tags, remove blanks.
    """
    ensure_dir(output_dir)
    log(f"Stage 1: LaTeX removal + fullwidth→halfwidth + image removal")
    log(f"  Input:  {input_dir}")
    log(f"  Output: {output_dir}")

    for fname in os.listdir(input_dir):
        if not fname.endswith(".txt"):
            continue
        in_path = os.path.join(input_dir, fname)
        out_path = os.path.join(output_dir, f"processed_{fname}")

        with open(in_path, "r", encoding="utf-8") as f:
            text = f.read()

        text = convert_latex_to_plain(text)
        text = remove_html_tags(text)
        text = fullwidth_to_halfwidth(text)
        text = remove_image_lines(text)
        text = remove_blank_lines(text)

        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)

    log(f"  Stage 1 done.")


def clean_linewise(input_file, output_file, line_fn, description: str = ""):
    """Apply a line-wise transform to a single file."""
    with open(input_file, "r", encoding="utf-8") as fin, \
         open(output_file, "w", encoding="utf-8") as fout:
        for line in fin:
            result = line_fn(line.rstrip('\n'))
            if result is not None:
                fout.write(result + '\n')


# ── Stage 2 ───────────────────────────────────────────────────────────

def _normalize_spaces(line: str) -> str:
    """Remove single spaces between word-char letters, collapse 3+ spaces."""
    # Delete single spaces between letters that are part of the same "word"
    # (uses \b word boundaries to target inter-letter spaces)
    line = re.sub(r'(?<=\b\w) (?=\w\b)', '', line)
    # Collapse 3 or more consecutive spaces to a single space
    line = re.sub(r'\s{3,}', ' ', line)
    return line


def clean_stage2(input_dir: str, output_dir: str):
    """Per-file: normalize inter-letter spaces, collapse runs of spaces."""
    ensure_dir(output_dir)
    log(f"Stage 2: Space normalization")
    log(f"  Input:  {input_dir}")
    log(f"  Output: {output_dir}")

    for fname in os.listdir(input_dir):
        if not fname.endswith(".txt"):
            continue
        in_path = os.path.join(input_dir, fname)
        out_path = os.path.join(output_dir, fname)  # keep same name

        with open(in_path, "r", encoding="utf-8") as fin, \
             open(out_path, "w", encoding="utf-8") as fout:
            for line in fin:
                cleaned = _normalize_spaces(line.rstrip('\n'))
                fout.write(cleaned + '\n')

    log(f"  Stage 2 done.")


# ── Stage 3 ───────────────────────────────────────────────────────────

def clean_stage3(input_dir: str, output_dir: str):
    """
    Per-file: find the LAST occurrence of "参考文献" and delete that line
    plus everything after it. This preserves body text while removing references.
    """
    ensure_dir(output_dir)
    log(f"Stage 3: References removal (last '参考文献')")
    log(f"  Input:  {input_dir}")
    log(f"  Output: {output_dir}")

    for fname in os.listdir(input_dir):
        if not fname.endswith(".txt"):
            continue
        in_path = os.path.join(input_dir, fname)
        out_path = os.path.join(output_dir, fname)

        with open(in_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        last_ref_idx = -1
        for i, line in enumerate(lines):
            if "参考文献" in line:
                last_ref_idx = i

        keep = lines[:last_ref_idx] if last_ref_idx != -1 else lines

        with open(out_path, "w", encoding="utf-8") as f:
            f.writelines(keep)

    log(f"  Stage 3 done.")


# ═══════════════════════════════════════════════════════════════════════
#  Aggregate (merge + line-level filter)
# ═══════════════════════════════════════════════════════════════════════

def merge_txt_files(input_dir: str, output_file: str):
    """Concatenate all .txt files in input_dir into a single output_file."""
    ensure_dir(os.path.dirname(output_file))
    log(f"Merge: combining .txt files from {input_dir} → {output_file}")

    txt_files = sorted(f for f in os.listdir(input_dir) if f.endswith(".txt"))
    with open(output_file, "w", encoding="utf-8") as out:
        for fname in txt_files:
            fpath = os.path.join(input_dir, fname)
            with open(fpath, "r", encoding="utf-8") as inf:
                out.write(inf.read())
                out.write('\n')

    log(f"  Merged {len(txt_files)} files.")


def filter_short_lines(input_file: str, output_file: str, min_len: int = None):
    """Keep only lines with >= min_len characters after stripping."""
    min_len = min_len if min_len is not None else MIN_LINE_LENGTH
    log(f"Filter short lines (<{min_len} chars): {input_file} → {output_file}")
    _filter_file(input_file, output_file,
                 lambda line: len(line.strip()) >= min_len)


def filter_first_char(input_file: str, output_file: str):
    """
    Remove lines whose first character is:
      - 图, 表, # (configured in REMOVE_FIRST_CHARS)
      - An English letter (A-Z, a-z)
    Also removes:
      - Lines starting with [数字] (reference citations)
      - Lines containing "参考文献"
    """
    chars = REMOVE_FIRST_CHARS
    ref_pattern = re.compile(r'^\[?\d+[\].]')
    log(f"Filter first-char + references: {input_file} → {output_file}")

    def keep(line):
        if not line:
            return False
        if "参考文献" in line:
            return False
        if ref_pattern.match(line):
            return False
        fc = line[0]
        if fc in chars:
            return False
        if 'A' <= fc <= 'Z' or 'a' <= fc <= 'z':
            return False
        return True

    _filter_file(input_file, output_file, keep)


def filter_english_ratio(input_file: str, output_file: str, max_ratio: float = None):
    """
    Remove lines where the proportion of English letters exceeds max_ratio.
    """
    max_ratio = max_ratio if max_ratio is not None else MAX_ENGLISH_RATIO
    log(f"Filter English ratio (> {max_ratio:.0%}): {input_file} → {output_file}")

    def keep(line):
        if not line:
            return False
        alpha = sum(1 for c in line if 'A' <= c <= 'Z' or 'a' <= c <= 'z')
        if len(line) == 0:
            return False
        if alpha / len(line) > max_ratio:
            return False
        return True

    _filter_file(input_file, output_file, keep)


def split_long_lines(input_file: str, output_file: str, max_len: int = None):
    """
    Split lines longer than max_len at Chinese period (。) into multiple lines.
    Each sub-sentence gets a trailing 。added.
    """
    max_len = max_len if max_len is not None else MAX_LINE_LENGTH
    log(f"Split long lines (>{max_len}) at 。: {input_file} → {output_file}")

    with open(input_file, "r", encoding="utf-8") as fin, \
         open(output_file, "w", encoding="utf-8") as fout:
        for line in fin:
            stripped = line.strip()
            if len(stripped) > max_len:
                sentences = [s.strip() for s in stripped.split('。') if s.strip()]
                for sent in sentences:
                    fout.write(sent + '。\n')
            else:
                fout.write(line if line.endswith('\n') else line + '\n')

    log(f"  Done.")


# ═══════════════════════════════════════════════════════════════════════
#  Utility
# ═══════════════════════════════════════════════════════════════════════

def _filter_file(input_path: str, output_path: str, keep_fn):
    """Generic line filter: writes lines where keep_fn(line) returns True."""
    kept = 0
    total = 0
    with open(input_path, "r", encoding="utf-8") as fin, \
         open(output_path, "w", encoding="utf-8") as fout:
        for line in fin:
            total += 1
            s = line.rstrip('\n')
            if keep_fn(s):
                fout.write(s + '\n')
                kept += 1
    log(f"  Kept {kept}/{total} lines.")


# ═══════════════════════════════════════════════════════════════════════
#  Full cleaning pipeline
# ═══════════════════════════════════════════════════════════════════════

def run_clean(input_dir: str = None, skip_merge: bool = False):
    """
    Run the full text-cleaning pipeline.

    Parameters
    ----------
    input_dir : str or None
        Directory containing .txt files (converted from PDF). If None,
        uses config.TXT_OUTPUT_DIR.
    skip_merge : bool
        If True, skip the final merge + line-filter steps. Useful when
        you only want per-file cleaning.
    """
    import shutil

    txt_dir = input_dir or TXT_OUTPUT_DIR
    if not os.path.isdir(txt_dir):
        log(f"ERROR: txt directory not found: {txt_dir}")
        return

    log("=" * 60)
    log("STEP: Text cleaning")
    log(f"Source: {txt_dir}")
    log("=" * 60)

    # Stage 1
    clean_stage1(txt_dir, CLEAN_STAGE1_DIR)

    # Stage 2
    clean_stage2(CLEAN_STAGE1_DIR, CLEAN_STAGE2_DIR)

    # Stage 3
    clean_stage3(CLEAN_STAGE2_DIR, CLEAN_STAGE3_DIR)

    if skip_merge:
        log("Text cleaning (per-file) finished. Output at: " + CLEAN_STAGE3_DIR)
        return

    # ── Aggregate ──
    merge_txt_files(CLEAN_STAGE3_DIR, MERGED_FILE)

    # ── Line-level filtering ──
    tmp1 = MERGED_FILE.replace(".txt", "_1.txt")
    tmp2 = MERGED_FILE.replace(".txt", "_2.txt")
    tmp3 = MERGED_FILE.replace(".txt", "_3.txt")
    tmp4 = MERGED_FILE.replace(".txt", "_4.txt")

    filter_short_lines(MERGED_FILE, tmp1)
    filter_first_char(tmp1, tmp2)
    filter_english_ratio(tmp2, tmp3)
    split_long_lines(tmp3, tmp4)

    # Final short-line pass after splitting
    filter_short_lines(tmp4, FINAL_OUTPUT)

    # Clean up intermediate merged files
    for tmp in [tmp1, tmp2, tmp3, tmp4]:
        if os.path.exists(tmp):
            os.remove(tmp)

    # Clean up all intermediate directories and files, keep only final.txt
    for d in [CLEAN_STAGE1_DIR, CLEAN_STAGE2_DIR, CLEAN_STAGE3_DIR]:
        if os.path.isdir(d):
            shutil.rmtree(d)
    if os.path.exists(MERGED_FILE):
        os.remove(MERGED_FILE)

    log("=" * 60)
    log(f"Text cleaning complete. Final output: {FINAL_OUTPUT}")
    log("=" * 60)


# ── Also expose individual functions for script-level reuse ───────────

def clean_single_file(input_file: str, output_file: str):
    """
    Run all per-file cleaning stages on a single file.
    Useful for one-off cleaning.
    """
    log(f"Cleaning single file: {input_file} → {output_file}")

    with open(input_file, "r", encoding="utf-8") as f:
        text = f.read()

    text = convert_latex_to_plain(text)
    text = remove_html_tags(text)
    text = fullwidth_to_halfwidth(text)
    text = remove_image_lines(text)
    text = remove_blank_lines(text)

    lines = [_normalize_spaces(l) for l in text.splitlines()]

    # Remove references
    last_ref = -1
    for i, line in enumerate(lines):
        if "参考文献" in line:
            last_ref = i
    if last_ref != -1:
        lines = lines[:last_ref]

    os.makedirs(os.path.dirname(output_file) or ".", exist_ok=True)
    with open(output_file, "w", encoding="utf-8") as f:
        f.write('\n'.join(lines) + '\n')

    log("  Done.")


if __name__ == "__main__":
    run_clean()
