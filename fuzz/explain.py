"""
Séance Trace explanations.

Given input records (and optionally a COBOL/Python comparison result), report
which rules from the discrepancy register the input triggers, with the exact
invoice.cob lines involved. The rules come from evidence/discrepancy-register.md
and docs/CHANGES-phaseA.md; nothing here is guessed per request.

Attribution is by INPUT ANALYSIS: we detect the input shapes that are known to
cause each discrepancy. We do not claim a line-level mapping of every output
difference to a source line. If the outputs differ and no rule fires, the
result says so: that is a NEW, unexplained discrepancy.
"""
from __future__ import annotations

RULES = {
    'D1': dict(title='Non-item record inside an item block',
               cls='Python defect', status='FIXED in Phase A (Python now matches COBOL)',
               cobol='invoice.cob:137-146 (loop reads WS-ITEM-COUNT records; line 143 `IF WS-RTYPE = "I"`)',
               why='COBOL uses up one item slot for any record and keeps reading. The old port stopped the invoice.',
               action='Preserve legacy behaviour (done).'),
    'D2': dict(title='Next invoice header inside a declared item block',
               cls='COBOL limitation', status='INTENTIONAL Python correctness improvement: Python resyncs, '
                                               'COBOL merges (docs/D2-DECISION.md)',
               cobol='invoice.cob:137-146 (header read as an item slot and ignored)',
               why='COBOL swallows the next header and bills its items to the previous customer.',
               action='Do not copy. Python ends the block at the header. Needs a business decision.'),
    'D3': dict(title='End of file before the declared items',
               cls='COBOL limitation', status='OPEN: COBOL crashes, no oracle',
               cobol='invoice.cob:139-141 then 149 (9000-READ after EOF -> status 46)',
               why='COBOL reads again after end of file and libcob stops the run.',
               action='Keep Python (finishes the report). Fix COBOL if it is ever maintained.'),
    'D4': dict(title='Line total of 100,000,000.00 or more',
               cls='COBOL limitation', status='OPEN: COBOL silently loses high digits',
               cobol='invoice.cob:63 `WS-LINE-TOTAL PIC 9(8)V99`, 237-238 COMPUTE without ON SIZE ERROR',
               why='The amount is cut to 8 integer digits. 100,000,010.00 is billed as 10.00.',
               action='Never copy. Python flags OVERFLOW.'),
    'D4b': dict(title='Line total of 10,000,000.00 to 99,999,999.99',
                cls='COBOL limitation', status='OPEN: display only',
                cobol='invoice.cob:79 `WS-OUT-AMT PIC ZZZZZZ9.99` (7 integer digits)',
                why='The printed amount drops its first digit. The invoice overflows anyway.',
                action='Keep Python (prints the full value).'),
    'D5': dict(title='Invoice subtotal above 999,999.99 (overflow)',
               cls='COBOL limitation', status='OPEN: COBOL prints a stale footer',
               cobol='invoice.cob:147-148 (4100 runs after 4000 exits), 253-264',
               why='After OVERFLOW, COBOL still prints a footer with the previous invoice\'s discount and tax.',
               action='Keep Python (no footer). Grand totals agree.'),
    'D6': dict(title='Grand total of 10,000,000.00 or more',
               cls='COBOL limitation', status='OPEN: report understates the total',
               cobol='invoice.cob:69 `9(10)V99` printed via 79 `ZZZZZZ9.99` (line 317)',
               why='The leading digit is lost when printing. 11,999,399.88 shows as 1,999,399.88.',
               action='Keep Python (prints the true value).'),
    'D7': dict(title='Letters or inner spaces in a numeric field',
               cls='Input-domain mismatch', status='HANDLED in Phase A: Python refuses the record',
               cobol='invoice.cob:158-161, 221-222 `FUNCTION NUMVAL` (lenient)',
               why='COBOL guesses a number ("1 2" -> 12). Guessing money is unsafe.',
               action='Python raises RecordFormatError naming the record and field.'),
    'D8': dict(title='Sign in a numeric field',
               cls='Input-domain mismatch', status='HANDLED in Phase A: Python refuses the record',
               cobol='invoice.cob:59 `WS-PRICE-INT PIC 9(8)` (unsigned; NUMVAL sign dropped)',
               why='COBOL drops the minus sign and bills a positive amount. The old port billed a negative amount.',
               action='Python raises RecordFormatError.'),
    'D9': dict(title='Leading spaces in customer or description',
               cls='Python defect', status='FIXED in Phase A (Python now trims like COBOL)',
               cobol='invoice.cob:196, 229, 244 `FUNCTION TRIM`',
               why='COBOL trims both sides. The old port trimmed only the right side.',
               action='Preserve legacy behaviour (done).'),
}

_DIGITS = set('0123456789')


def _numeric_issue(raw: str) -> str | None:
    t = raw.strip()
    if not t or set(t) <= _DIGITS:
        return None
    return 'D8' if ('-' in t or '+' in t) else 'D7'


def _int(raw: str) -> int | None:
    t = raw.strip()
    return int(t) if t and set(t) <= _DIGITS else (0 if not t else None)


def analyze(records: list[str]) -> list[dict]:
    """Return the rules this input triggers: [{rule, records:[1-based], detail}]."""
    hits: dict[str, dict] = {}

    def hit(rule, recno, detail):
        h = hits.setdefault(rule, {'rule': rule, 'records': [], 'detail': detail})
        if recno not in h['records']:
            h['records'].append(recno)

    i, n = 0, len(records)
    while i < n:
        rec = records[i]
        if not rec.startswith('H'):
            i += 1
            continue
        hno = i + 1
        fields = {'inv_num': rec[1:7], 'item_count': rec[37:39], 'disc_rate': rec[39:43], 'tax_rate': rec[43:47]}
        for f, raw in fields.items():
            iss = _numeric_issue(raw)
            if iss:
                hit(iss, hno, f'header field {f}={raw!r}')
        cust = rec[7:37]
        if cust.strip() and cust[:1] == ' ':
            hit('D9', hno, 'customer has leading spaces')
        count = _int(rec[37:39]) or 0
        j, sub = i + 1, 0
        for _ in range(count):
            if j >= n:
                hit('D3', hno, f'header declares {count} items; file ends first')
                break
            r = records[j]
            if r.startswith('H'):
                hit('D2', j + 1, f'header at record {j + 1} falls inside the item block of record {hno}')
                break
            if not r.startswith('I'):
                hit('D1', j + 1, 'non-item record inside an item block')
                j += 1
                continue
            desc, rq, rp = r[1:21], r[21:25], r[25:33]
            for f, raw in (('qty', rq), ('price', rp)):
                iss = _numeric_issue(raw)
                if iss:
                    hit(iss, j + 1, f'item field {f}={raw!r}')
            if desc.strip() and desc[:1] == ' ':
                hit('D9', j + 1, 'description has leading spaces')
            q, p = _int(rq), _int(rp)
            if q and p is not None:
                lt = q * p  # cents
                if lt >= 10_000_000_000:
                    hit('D4', j + 1, f'line total {lt / 100:,.2f} needs more than 8 integer digits')
                stored = lt % 10_000_000_000  # what PIC 9(8)V99 keeps
                if stored >= 1_000_000_000:
                    hit('D4b', j + 1, f'stored line total {stored / 100:,.2f} needs 8 integer digits to print')
                sub += lt
            j += 1
        if sub > 99_999_999:
            hit('D5', hno, f'subtotal {sub / 100:,.2f} > 999,999.99')
        i = j
    return list(hits.values())


def _python_grand_total(lines: list[str] | None):
    for ln in lines or []:
        if ln.startswith('  GRAND TOTAL'):
            try:
                return float(ln.rsplit(':', 1)[1])
            except ValueError:
                return None
    return None


def explain(records: list[str], result: dict | None = None) -> dict:
    """Combine input analysis with an observed comparison result."""
    hits = analyze(records)
    if result is not None:
        g = _python_grand_total(result.get('python_lines'))
        if g is not None and g >= 10_000_000:
            hits.append({'rule': 'D6', 'records': [], 'detail': f'Python grand total {g:,.2f}'})
    out = []
    for h in hits:
        r = RULES[h['rule']]
        out.append({**h, **r})
    verdict = (result or {}).get('verdict')
    return {
        'rules': out,
        'unexplained': bool(verdict and verdict != 'MATCH' and not out),
        'method': 'input-shape analysis against the discrepancy register; no per-line source mapping is claimed',
    }


def inspect_records(records: list[str]) -> list[dict]:
    """Column view of each record (positions are 1-based, as in invoice.cob)."""
    rows = []
    for k, r in enumerate(records, 1):
        t = r[:1]
        if t == 'H':
            f = [('inv_num', 2, 7), ('customer', 8, 37), ('item_count', 38, 39),
                 ('disc_rate', 40, 43), ('tax_rate', 44, 47)]
        elif t == 'I':
            f = [('desc', 2, 21), ('qty', 22, 25), ('price', 26, 33)]
        else:
            f = []
        rows.append({'n': k, 'type': t if t in ('H', 'I') else ('blank' if not r.strip() else 'other'),
                     'length': len(r),
                     'fields': [{'name': name, 'cols': f'{a}-{b}', 'raw': r[a - 1:b],
                                 'issue': _numeric_issue(r[a - 1:b]) if name not in ('customer', 'desc') else None}
                                for name, a, b in f]})
    return rows
