"""
Language-independent search helpers.

mine_comparisons(source)  thresholds from comparisons in C-like / BASIC-like legacy source:
                          `x >= 50`, `x > LIMIT` (LIMIT resolved from `var|const|let|Const LIMIT = n`).
                          Returns [{'value', 'op', 'expr', 'line'}]; the pair decides which input
                          field each compared expression maps to.
field_sweep(...)          one delimited numeric field at a time replaced by each malformed token.
simplify_delimited_numbers(...)  try simpler numbers field by field, keep only if still failing.
"""
from __future__ import annotations

import re
from decimal import Decimal

# Generic malformed-number tokens (signs, spaces, letters, separators, exponents, hex, non-ASCII
# digits, empty). Fixed before any run of a non-COBOL pair; never derived from a mutant.
MALFORMED_NUMBERS = ['12A4', ' -5', '+12', '1.5', 'ABCD', '1 2', '--', '0x10', ' 7 ', '-0', '+', '.',
                     '1_0', '1e3', '', 'NaN', '١٢', '1.234']

_CONST = re.compile(r'^\s*(?:var|let|const|Const|Dim|final\s+\w+|static\s+final\s+\w+)?\s*([A-Za-z_]\w*)\s*(?:As\s+\w+\s*)?=\s*(-?\d+(?:\.\d+)?)\s*;?\s*$')
_CMP = re.compile(r'([A-Za-z_][\w.\[\]"\']*)\s*(>=|<=|>|<)\s*([A-Za-z_]\w*|-?\d+(?:\.\d+)?)')


def mine_comparisons(source: str) -> list[dict]:
    consts = {}
    for ln in source.splitlines():
        m = _CONST.match(ln)
        if m:
            consts[m.group(1)] = Decimal(m.group(2))
    out = []
    for i, ln in enumerate(source.splitlines(), start=1):
        code = ln.split('//')[0]
        for m in _CMP.finditer(code):
            lhs, op, rhs = m.groups()
            val = consts.get(rhs) if not re.match(r'-?\d', rhs) else Decimal(rhs)
            if val is None or lhs in ('i', 'j', 'k'):
                continue
            out.append({'value': val, 'op': op, 'expr': f'{lhs} {op} {rhs}', 'line': i})
    return out


def field_sweep(base_records: list[str], positions: list[tuple[int, int, str]], sep: str = ',',
                tokens=MALFORMED_NUMBERS) -> list[dict]:
    """positions: (record index, field index, field name) of numeric fields in base_records."""
    out, seen = [], set()
    for ri, fi, name in positions:
        for tok in tokens:
            recs = list(base_records)
            f = recs[ri].split(sep)
            f[fi] = tok
            recs[ri] = sep.join(f)
            if tuple(recs) in seen or recs == base_records:
                continue
            seen.add(tuple(recs))
            out.append({'records': recs, 'why': f'{name} = {tok!r} (malformed numeric field)'})
    return out


def _simpler(text: str) -> list[str]:
    try:
        d = Decimal(text)
    except Exception:
        return []
    cands = ['0', '1']
    if d == d.to_integral_value() and abs(d) >= 10:
        s = str(int(d))
        cands += [s[0] + '0' * (len(s) - 1)]
    elif d != d.to_integral_value():
        cands += [str(d.to_integral_value()), f'{d:.1f}']
    return [c for c in dict.fromkeys(cands) if c != text]


def simplify_delimited_numbers(records: list[str], failing, budget, sep: str = ',', skip_first: int = 1) -> list[str]:
    recs = list(records)
    for i in range(len(recs)):
        f = recs[i].split(sep)
        for j in range(skip_first, len(f)):
            for c in _simpler(f[j]):
                if not budget.ok():
                    return recs
                g = recs[i].split(sep)
                g[j] = c
                trial = recs[:i] + [sep.join(g)] + recs[i + 1:]
                budget.used += 1
                if failing(trial):
                    recs = trial
                    break
    return recs
