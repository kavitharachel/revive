"""
Boundary mining and rounding-tie search (spec: .kiro/specs/blind-defect-challenge/ req 2.3, 2.4).

Nothing here knows any defect. Thresholds are READ FROM THE LEGACY PROGRAM
(cobol/invoice.cob): the capacity of every PIC 9(n)V99 amount, the capacity of the numeric
edit masks used to print amounts, and the numeric literals in IF conditions. Cases are then
built so that a line total, an invoice subtotal or the grand total sits exactly at, just
below and just above each threshold.

Rounding ties are SOLVED, not sampled: the discount (or tax) amount is S * r / 10000 cents
for a subtotal of S cents and a rate of r basis points. It is exactly half a cent when
S * r = 5000 (mod 10000). With g = gcd(r, 10000) that has a solution iff g divides 5000,
and then S = (5000/g) * inverse(r/g) (mod 10000/g). Both parities of the cent digit are
produced (HALF_UP and HALF_EVEN disagree only when it is even).
"""
from __future__ import annotations

import math
import os
import random
import re
from decimal import Decimal

from fuzz.generator import H, I

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INVOICE_COB = os.path.join(ROOT, 'cobol', 'invoice.cob')

QTY_MAX = 9999            # record layout: qty 4 digits
PRICE_MAX = 99_999_999    # price 8 digits, in cents
ITEMS_MAX = 99            # item count 2 digits
RATE_MAX = 9999           # rate 4 digits (basis points: 1000 = 10.00 %)


# ── mining ───────────────────────────────────────────────────────────────────
_PIC_AMT = re.compile(r'^\s*\d+\s+(WS-[\w-]+)\s+PIC\s+9\((\d+)\)V99', re.I | re.M)
_PIC_EDIT = re.compile(r'^\s*\d+\s+(WS-[\w-]+)\s+PIC\s+(Z+9)\.99', re.I | re.M)
_IF_LIT = re.compile(r'\bIF\s+(WS-[\w-]+)\s*(>=|<=|>|<|=)\s*(\d+(?:\.\d+)?)', re.I)


def mine_thresholds(path: str = INVOICE_COB) -> list[dict]:
    """[{'source', 'name', 'value': Decimal, 'line'}] for every amount threshold in the program."""
    with open(path, encoding='ascii', errors='replace') as f:
        text = f.read()
    lineno = lambda pos: text.count('\n', 0, pos) + 1  # noqa: E731
    out = []
    for m in _PIC_AMT.finditer(text):
        n = int(m.group(2))
        out.append({'source': 'PIC capacity', 'name': m.group(1), 'line': lineno(m.start()),
                    'value': Decimal(10) ** n - Decimal('0.01')})
    for m in _PIC_EDIT.finditer(text):
        n = len(m.group(2))
        out.append({'source': 'edit mask capacity', 'name': m.group(1), 'line': lineno(m.start()),
                    'value': Decimal(10) ** n - Decimal('0.01')})
    for m in _IF_LIT.finditer(text):
        v = Decimal(m.group(3))
        if '.' in m.group(3):  # an amount literal (rates and counts are integers in this program)
            out.append({'source': f'IF {m.group(2)} literal', 'name': m.group(1), 'line': lineno(m.start()),
                        'value': v})
    merged: dict[Decimal, dict] = {}
    for t in out:   # one threshold per value, naming every place in the program that defines it
        m = merged.setdefault(t['value'], {'value': t['value'], 'sources': []})
        m['sources'].append(f"{t['source']} {t['name']} (invoice.cob:{t['line']})")
    return sorted(merged.values(), key=lambda t: t['value'])


def _amt(cents: int) -> str:
    return f'{Decimal(cents) / 100:,.2f}'


# ── building amounts from records ────────────────────────────────────────────
def lines_for(cents: int) -> list[tuple[int, int]] | None:
    """(qty, price_cents) pairs whose line totals sum to exactly `cents` (<= ITEMS_MAX lines)."""
    if cents <= 0:
        return None
    if cents <= PRICE_MAX:
        return [(1, cents)]
    lo = -(-cents // PRICE_MAX)
    for q in range(lo, min(QTY_MAX, lo + 5000) + 1):   # one line, qty x price
        if cents % q == 0 and cents // q <= PRICE_MAX:
            return [(q, cents // q)]
    big = PRICE_MAX * QTY_MAX                            # several lines
    out, rest = [], cents
    while rest > 0 and len(out) < ITEMS_MAX:
        part = min(rest, big)
        one = lines_for(part) if part != rest or part <= PRICE_MAX else None
        if one is None or len(one) != 1:
            q = max(1, -(-part // PRICE_MAX))
            p = part // q
            one = [(q, p)]
            part = q * p
        out += one
        rest -= part
    return out if rest == 0 else None


def _invoice(inv: int, pairs, disc=0, tax=0, tag='B') -> list[str]:
    return [H(inv, f'BOUNDARY {tag}', len(pairs), disc, tax)] + [I(f'ITEM {k + 1}', q, p) for k, (q, p) in enumerate(pairs)]


def boundary_cases(max_cases: int = 40) -> list[dict]:
    """Single- and multi-invoice batches around every mined threshold."""
    cases = []
    for t in mine_thresholds():
        T = int(t['value'] * 100)
        for delta in (-1, 0, 1, 100):
            target = T + delta
            why = f"{' / '.join(t['sources'])} = {t['value']:,}; target {_amt(target)}"
            pairs = lines_for(target)
            if pairs and len(pairs) <= ITEMS_MAX:   # as one invoice subtotal (and one line if it fits)
                cases.append({'records': _invoice(1, pairs, tag='SUBTOTAL'), 'why': why + ' as invoice subtotal'})
            per = 99_999_999                         # as a grand total over invoices of <= 999,999.99
            n = -(-target // per)
            if 1 < n <= 40:
                recs, rest, inv = [], target, 1
                while rest > 0:
                    part = min(rest, per)
                    recs += _invoice(inv, lines_for(part), tag='GRAND')
                    rest -= part
                    inv += 1
                cases.append({'records': recs, 'why': why + f' as grand total over {inv - 1} invoices'})
    seen, out = set(), []
    for c in cases:
        k = tuple(c['records'])
        if k not in seen:
            seen.add(k)
            out.append(c)
    return out[:max_cases]


# ── rounding ties ────────────────────────────────────────────────────────────
def tie_subtotal(rate: int, near: int, parity: int) -> int | None:
    """Smallest S >= near with S*rate = 5000 (mod 10000) and floor(S*rate/10000) % 2 == parity."""
    g = math.gcd(rate, 10000)
    if rate <= 0 or 5000 % g:
        return None
    m = 10000 // g
    s0 = ((5000 // g) * pow(rate // g, -1, m)) % m if m > 1 else 0
    s = s0 + ((near - s0 + m - 1) // m) * m if near > s0 else s0
    for _ in range(4):
        if s > 0 and (s * rate // 10000) % 2 == parity:
            return s
        s += m
    return None


def tie_cases(seed: int = 2026, max_cases: int = 40) -> list[dict]:
    """Discount ties, tax ties (no discount) and double ties, both parities."""
    rng = random.Random(seed)
    rates = [r for r in range(1, RATE_MAX + 1) if 5000 % math.gcd(r, 10000) == 0]
    cases = []
    for k in range(max_cases):
        rate = rng.choice(rates)
        parity = k % 2
        near = rng.choice([1, 100, 10_000, 1_000_000, 50_000_000])
        S = tie_subtotal(rate, near, parity)
        if S is None:
            continue
        pairs = lines_for(S)
        if not pairs:
            continue
        kind = ('discount', 'tax', 'both')[k % 3]
        if kind == 'discount':
            disc, tax, why = rate, 0, f'discount {Decimal(rate) / 100}% of {_amt(S)} is an exact half cent'
        elif kind == 'tax':
            disc, tax, why = 0, rate, f'tax {Decimal(rate) / 100}% of {_amt(S)} is an exact half cent'
        else:  # discount tie, then search a tax rate that also ties on the rounded after-discount amount
            d_amt = (S * rate * 2 + 10000) // 20000          # HALF_UP of the tie
            after = S - d_amt
            t = next((r for r in rates if (after * r) % 10000 == 5000), None)
            if t is None:
                continue
            disc, tax = rate, t
            why = (f'discount {Decimal(rate) / 100}% of {_amt(S)} and tax {Decimal(t) / 100}% of '
                   f'{_amt(after)} are both exact half cents')
        why += f' (cent digit {"even" if parity == 0 else "odd"}: HALF_UP and HALF_EVEN '
        why += 'differ)' if parity == 0 else 'agree)'
        cases.append({'records': _invoice(1, pairs, disc, tax, tag='TIE'), 'why': why})
    return cases
