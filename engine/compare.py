"""
Generic output comparison for line-oriented reports (any pair that does not need its own).

The pair supplies parse_line(line) -> (kind, {field: value}) and FIELD_CATEGORY for its fields.
Verdicts: SOURCE_FAIL > PY_CRASH > PY_REJECT > FINANCIAL > STRUCTURE > TEXT > MATCH.
"""
from __future__ import annotations

import difflib
from decimal import Decimal, InvalidOperation

REJECT_PREFIX = 'RecordFormatError:'
SEVERITY = ['MATCH', 'TEXT', 'STATUS', 'STRUCTURE', 'FINANCIAL', 'PY_REJECT', 'PY_CRASH', 'SOURCE_FAIL']


def _pair(ci, c, pj, p, parse_line, cats):
    ck, cf = parse_line(c)
    pk, pf = parse_line(p)
    d = {'cobol_line_no': ci, 'python_line_no': pj, 'cobol': c, 'python': p, 'kind': ck, 'fields': {}}
    if ck != pk:
        d['category'] = 'STRUCTURE'
        return d
    for name in sorted(set(cf) | set(pf)):
        if cf.get(name) != pf.get(name):
            d['fields'][name] = {'cobol': cf.get(name), 'python': pf.get(name), 'category': cats.get(name, 'TEXT')}
    found = {f['category'] for f in d['fields'].values()} or {'TEXT'}
    d['category'] = max(found, key=SEVERITY.index)
    return d


def diff_outputs(src: list[str], port: list[str], parse_line, cats) -> list[dict]:
    diffs: list[dict] = []
    sm = difflib.SequenceMatcher(None, src, port, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            continue
        for k in range(max(i2 - i1, j2 - j1)):
            ci, pj = i1 + k, j1 + k
            c = src[ci] if ci < i2 else None
            p = port[pj] if pj < j2 else None
            if c is not None and p is not None:
                diffs.append(_pair(ci + 1, c, pj + 1, p, parse_line, cats))
            else:
                diffs.append({'cobol_line_no': ci + 1 if c is not None else None,
                              'python_line_no': pj + 1 if p is not None else None,
                              'cobol': c, 'python': p, 'kind': parse_line(c if c is not None else p)[0],
                              'fields': {}, 'category': 'STRUCTURE'})
    return diffs


def classify(src_res: dict, port_res: dict, parse_line, cats) -> dict:
    if src_res.get('error'):
        return {'verdict': 'SOURCE_FAIL', 'categories': ['SOURCE_FAIL'], 'diffs': [], 'detail': src_res['error']}
    if port_res.get('error'):
        v = 'PY_REJECT' if port_res['error'].startswith(REJECT_PREFIX) else 'PY_CRASH'
        return {'verdict': v, 'categories': [v], 'diffs': [], 'detail': port_res['error']}
    diffs = diff_outputs(src_res['lines'], port_res['lines'], parse_line, cats)
    cs = sorted({d['category'] for d in diffs}, key=SEVERITY.index)
    verdict = 'FINANCIAL' if 'FINANCIAL' in cs else ('STRUCTURE' if 'STRUCTURE' in cs else (cs[-1] if cs else 'MATCH'))
    return {'verdict': verdict, 'categories': cs or ['MATCH'], 'diffs': diffs}


def _dec(s):
    try:
        return Decimal(str(s).strip())
    except (InvalidOperation, ValueError):
        return None


def money_fields(diffs) -> list[dict]:
    """Amounts as printed by both programs (never estimated)."""
    out = []
    for d in diffs:
        for name, f in (d.get('fields') or {}).items():
            if f.get('category') != 'FINANCIAL':
                continue
            c, p = _dec(f.get('cobol')), _dec(f.get('python'))
            out.append({'legacy_line': d.get('cobol_line_no'), 'port_line': d.get('python_line_no'), 'field': name,
                        'cobol': f.get('cobol'), 'legacy': f.get('cobol'), 'port': f.get('python'),
                        'delta_port_minus_cobol': str(p - c) if c is not None and p is not None else None})
    return out
