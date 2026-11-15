"""
Field-by-field comparison of COBOL vs Python report output.

Each output line is parsed into (kind, fields). Differing lines are paired with
difflib and every differing field is classified:

  FINANCIAL  amounts, rates, quantities, control totals (invoice count)
  STATUS     error / warning / overflow lines and the error counter
  TEXT       customer name, description, invoice number
  STRUCTURE  a line exists on one side only, or the line kinds differ

Case verdicts (most severe wins): COBOL_FAIL > PY_CRASH > PY_REJECT >
FINANCIAL > STRUCTURE > STATUS > TEXT > MATCH.

PY_REJECT  Python deliberately refused the input with RecordFormatError
           (unsigned PIC 9 contract, D7/D8). Intended behaviour, not a bug.
PY_CRASH   any OTHER Python exception: a genuine defect to investigate.
"""
from __future__ import annotations

import difflib
import re
from decimal import Decimal, InvalidOperation

SEVERITY = ['MATCH', 'TEXT', 'STATUS', 'STRUCTURE', 'FINANCIAL', 'PY_REJECT', 'PY_CRASH', 'COBOL_FAIL']
REJECT_PREFIX = 'RecordFormatError:'

FIELD_CATEGORY = {
    'line_total': 'FINANCIAL', 'subtotal': 'FINANCIAL', 'discount_amount': 'FINANCIAL',
    'after_discount': 'FINANCIAL', 'tax_amount': 'FINANCIAL', 'total': 'FINANCIAL',
    'grand_total': 'FINANCIAL', 'disc_rate': 'FINANCIAL', 'tax_rate': 'FINANCIAL',
    'invoice_count': 'FINANCIAL', 'qty': 'FINANCIAL',
    'error': 'STATUS', 'overflow': 'STATUS', 'error_count': 'STATUS',
    'customer': 'TEXT', 'desc': 'TEXT', 'inv_num': 'TEXT', 'text': 'TEXT',
}

_P = [
    ('sep', re.compile(r'^-{80}$')),
    ('invoice', re.compile(r'^  Invoice: (?P<inv_num>.*?)  Customer: (?P<customer>.*)$')),
    ('disc_rate', re.compile(r'^  Discount: (?P<disc_rate>.*)%$')),
    ('tax_rate', re.compile(r'^  Tax rate: (?P<tax_rate>.*)%$')),
    ('items_hdr', re.compile(r'^  Items:$')),
    ('warn', re.compile(r"^    WARN: '(?P<desc>.*)' QTY=0, SKIPPED$")),
    ('item', re.compile(r'^    (?P<desc>.*)  qty=(?P<qty>.{4})  total=(?P<line_total>.*)$')),
    ('subtotal', re.compile(r'^  Subtotal:        (?P<subtotal>.*)$')),
    ('discount_amount', re.compile(r'^  Discount amount: (?P<discount_amount>.*)$')),
    ('after_discount', re.compile(r'^  After discount:  (?P<after_discount>.*)$')),
    ('tax_amount', re.compile(r'^  Tax amount:      (?P<tax_amount>.*)$')),
    ('total', re.compile(r'^  TOTAL:           (?P<total>.*)$')),
    ('grand', re.compile(r'^  GRAND TOTAL \((?P<invoice_count>.*) invoices\): (?P<grand_total>.*)$')),
    ('error_count', re.compile(r'^  Errors/warnings: (?P<error_count>.*)$')),
    ('error', re.compile(r'^  ERROR INV#(?P<inv_num>.*?): (?P<error>.*)$')),
    ('overflow', re.compile(r'^  OVERFLOW INV#(?P<inv_num>.*?): (?P<overflow>.*)$')),
]

KIND_CATEGORY = {'warn': 'STATUS', 'error': 'STATUS', 'overflow': 'STATUS', 'error_count': 'STATUS'}


def parse_line(line: str) -> tuple[str, dict]:
    for kind, rx in _P:
        m = rx.match(line)
        if m:
            return kind, m.groupdict()
    return 'other', {'text': line}


def _dec(s: str):
    try:
        return Decimal(s.strip())
    except (InvalidOperation, AttributeError):
        return None


def _pair_diff(c_no, c_line, p_no, p_line) -> dict:
    ck, cf = parse_line(c_line)
    pk, pf = parse_line(p_line)
    entry = {'cobol_line_no': c_no, 'python_line_no': p_no, 'cobol': c_line, 'python': p_line,
             'kind': ck if ck == pk else f'{ck}|{pk}', 'fields': {}}
    if ck != pk:
        entry['category'] = 'STRUCTURE'
        return entry
    cats = []
    for name in sorted(set(cf) | set(pf)):
        cv, pv = cf.get(name), pf.get(name)
        if cv == pv:
            continue
        cat = FIELD_CATEGORY.get(name, 'TEXT')
        f = {'cobol': cv, 'python': pv, 'category': cat}
        dc, dp = _dec(cv or ''), _dec(pv or '')
        if dc is not None and dp is not None:
            f['delta_python_minus_cobol'] = str(dp - dc)
        entry['fields'][name] = f
        cats.append(cat)
    if not cats:  # same kind, same fields, but text differs (spacing inside a fixed part)
        cats.append(KIND_CATEGORY.get(ck, 'TEXT'))
    entry['category'] = max(cats, key=SEVERITY.index)
    return entry


def diff_outputs(cobol: list[str], python: list[str]) -> list[dict]:
    diffs: list[dict] = []
    sm = difflib.SequenceMatcher(None, cobol, python, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == 'equal':
            continue
        n = max(i2 - i1, j2 - j1)
        for k in range(n):
            ci, pj = i1 + k, j1 + k
            c_line = cobol[ci] if ci < i2 else None
            p_line = python[pj] if pj < j2 else None
            if c_line is not None and p_line is not None:
                diffs.append(_pair_diff(ci + 1, c_line, pj + 1, p_line))
            else:
                kind = parse_line(c_line if c_line is not None else p_line)[0]
                diffs.append({'cobol_line_no': ci + 1 if c_line is not None else None,
                              'python_line_no': pj + 1 if p_line is not None else None,
                              'cobol': c_line, 'python': p_line, 'kind': kind, 'fields': {},
                              'category': 'STRUCTURE'})
    return diffs


def classify(cobol_res: dict, python_res: dict) -> dict:
    """Return {'verdict', 'categories', 'diffs'} for one case."""
    if cobol_res.get('error'):
        return {'verdict': 'COBOL_FAIL', 'categories': ['COBOL_FAIL'], 'diffs': [],
                'detail': cobol_res['error']}
    if python_res.get('error'):
        v = 'PY_REJECT' if python_res['error'].startswith(REJECT_PREFIX) else 'PY_CRASH'
        return {'verdict': v, 'categories': [v], 'diffs': [], 'detail': python_res['error']}
    diffs = diff_outputs(cobol_res['lines'], python_res['lines'])
    cats = sorted({d['category'] for d in diffs}, key=SEVERITY.index)
    verdict = cats[-1] if cats else 'MATCH'
    # A financial field difference anywhere makes the case FINANCIAL even if
    # structure also differs, so the stop rule cannot be dodged by line shifts.
    if 'FINANCIAL' in cats:
        verdict = 'FINANCIAL'
    elif cats and any(c == 'STRUCTURE' for c in cats):
        verdict = 'STRUCTURE'
    return {'verdict': verdict, 'categories': cats or ['MATCH'], 'diffs': diffs}


def compare_case(oracle, module, records: list[str]) -> dict:
    from fuzz.oracle import run_python
    c = oracle.run(records)
    p = run_python(module, records)
    res = classify(c, p)
    res['cobol_lines'] = c.get('lines')
    res['python_lines'] = p.get('lines')
    res['cobol_error'] = c.get('error')
    res['python_error'] = p.get('error')
    return res
