"""
Pick the evidence file to display, by content, never by file mtime.

Defect B1 (found 2026-11-22): a fresh `git clone` gives every file the same
mtime, so "newest by mtime" picked the stale Phase-2 mutation file (82.4 %)
instead of the Phase-A run (100 %). Ranking now uses only facts stored in the
file and its name, so a clone, a copy or a `touch` cannot change the choice.

Rank, highest first:
  1. the invoice.py SHA-256 recorded in the file equals the current invoice.py;
  2. the revision suffix of the name (-rN; no suffix counts as 1);
  3. the file name (deterministic; UTC-stamped names sort by time).
"""
from __future__ import annotations

import hashlib
import json
import os
import re

_REV = re.compile(r'-r(\d+)\.json$')


def load_json(path: str) -> dict | None:
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def file_sha256(path: str) -> str | None:
    try:
        with open(path, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def recorded_py_sha(d: dict) -> str | None:
    """invoice.py hash recorded inside an evidence file (mutation or fuzz layout)."""
    sha = d.get('invoice_py_sha256') or (d.get('hashes_sha256') or {}).get('python/invoice.py')
    return sha.lower() if isinstance(sha, str) else None


def rank(path: str, d: dict, current_py_sha: str | None) -> tuple:
    m = _REV.search(os.path.basename(path))
    rev = int(m.group(1)) if m else 1
    matches = bool(current_py_sha) and recorded_py_sha(d) == current_py_sha.lower()
    return (matches, rev, os.path.basename(path))


def select(paths, current_py_sha: str | None, require=None) -> tuple[str | None, dict | None]:
    """Return (path, data) of the best file, or (None, None).

    `require(data) -> bool` filters first (e.g. only completed runs).
    Unreadable files are skipped.
    """
    best = None
    for p in paths:
        d = load_json(p)
        if d is None or (require is not None and not require(d)):
            continue
        key = rank(p, d, current_py_sha)
        if best is None or key > best[0]:
            best = (key, p, d)
    return (best[1], best[2]) if best else (None, None)
