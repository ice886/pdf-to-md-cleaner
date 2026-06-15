# -*- coding: utf-8 -*-
"""Shared utility functions used across the pipeline."""

import os
import time

from config import LOG_FILE


def log(msg: str):
    """Print a timestamped message to stdout and append to the log file."""
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def ensure_dir(path: str):
    """Create directory if it doesn't exist."""
    os.makedirs(path, exist_ok=True)
