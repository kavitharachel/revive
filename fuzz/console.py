"""
Windows console fix (B2, found 2026-11-22).

On Windows, when output is redirected or the console uses cp1252, printing
'é', '→', '—' or '✓' raised UnicodeEncodeError and stopped scripts such as
scripts/e2e_check.py. Every command-line entry point calls utf8_console()
first. It only changes how text is printed; files are already written as UTF-8.
"""
from __future__ import annotations

import os
import sys


def utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding='utf-8', errors='replace')
        except (AttributeError, ValueError):  # replaced or detached stream
            pass
    # Child Python processes (pytest, server.py) inherit UTF-8 output too.
    os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
