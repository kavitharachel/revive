"""
Spectrum-based fault localisation (Ochiai) for a candidate port, standard library only.

Line coverage is collected with sys.settrace for frames of the candidate source only. A test is
"failing" when it is a counterexample the Court ruled REGRESSION; "passing" inputs are inputs on which
the port's output equals the real legacy output (golden scenarios and seeded valid inputs).

  ochiai(line) = failed(line) / sqrt(total_failed * (failed(line) + passed(line)))
"""
from __future__ import annotations

import math
import sys

from engine import source_runner as sr


def coverage(mod, records) -> set[int]:
    hit: set[int] = set()

    def local(frame, event, arg):
        if event == 'line':
            hit.add(frame.f_lineno)
        return local

    def glob(frame, event, arg):
        return local if frame.f_code.co_filename == sr.CANDIDATE_FILE else None

    old = sys.gettrace()
    sys.settrace(glob)
    try:
        mod.process(list(records))
    except Exception:  # noqa: BLE001 - a crashing run still has a spectrum
        pass
    finally:
        sys.settrace(old)
    return hit


def ochiai(source: str, failing: list[list[str]], passing: list[list[str]]) -> list[dict]:
    """Lines ranked by suspiciousness (highest first; ties keep source order)."""
    mod = sr.load(source)
    f_cov = [coverage(mod, r) for r in failing]
    p_cov = [coverage(mod, r) for r in passing]
    total_f = len(f_cov)
    lines = sorted(set().union(*f_cov)) if f_cov else []
    src_lines = source.splitlines()
    out = []
    for ln in lines:
        ef = sum(ln in c for c in f_cov)
        ep = sum(ln in c for c in p_cov)
        score = ef / math.sqrt(total_f * (ef + ep)) if total_f and (ef + ep) else 0.0
        out.append({'line': ln, 'score': round(score, 6), 'failed': ef, 'passed': ep,
                    'text': src_lines[ln - 1].strip() if 0 < ln <= len(src_lines) else ''})
    out.sort(key=lambda d: (-d['score'], d['line']))
    return out
