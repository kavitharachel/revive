"""
Deterministic, boundary-biased generator of fixed-width invoice batches.

Record layouts (from invoice.cob, 1-based columns):
  H  inv 2-7 (6)  customer 8-37 (30)  count 38-39 (2)  disc 40-43 (4)  tax 44-47 (4)
  I  desc 2-21 (20)  qty 22-25 (4)  price 26-33 (8, implied 2 decimals)

Every case is reproducible from (seed, index, profile) alone. Each case is one
batch (one COBOL run) holding one or more invoice blocks; every block carries
a strategy tag for coverage reporting.

Profiles
  valid        inputs inside the documented record contract
  adversarial  valid strategies plus malformed / boundary / width-limit inputs

No COMP-3, signed (PIC S) or ON SIZE ERROR strategies exist: invoice.cob has
none of those, so they are reported as not applicable rather than "covered".
"""
from __future__ import annotations

import random
from decimal import Decimal, ROUND_HALF_UP


def _fld(v, width: int) -> str:
    """int -> zero-filled digits (truncated to width like a PIC 9 field would be
    by the generator, never by the program); str -> raw text padded/cut."""
    if isinstance(v, int):
        return str(v).zfill(width)[-width:]
    return str(v).ljust(width)[:width]


def H(inv, cust, count, disc, tax) -> str:
    return ('H' + _fld(inv, 6) + str(cust).ljust(30)[:30] + _fld(count, 2)
            + _fld(disc, 4) + _fld(tax, 4)).ljust(80)


def I(desc, qty, price_cents) -> str:
    return ('I' + str(desc).ljust(20)[:20] + _fld(qty, 4) + _fld(price_cents, 8)).ljust(80)


NAMES = ['Acme Corp', 'Globex Ltd', 'Initech', 'Umbrella Co', 'Stark Ind', 'Wayne Ent', 'Hooli',
         'Vandelay Imp', 'Soylent Corp', 'Tyrell Corp']
ITEMS = ['Widget', 'Gadget', 'Bolt Pack', 'Licence', 'Support Hr', 'Cable 2m', 'Ledger Book', 'Toner']
JUNK = ['12A4', '  -5', ' +12', '1.5 ', 'ABCD', '1 2 ', '----', '0x10', ' 7 ', '-0', '+', '.']


def _q(x: Decimal) -> Decimal:
    return x.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class _Ctx:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.inv = rng.randint(1, 900000)

    def next_inv(self) -> int:
        self.inv += 1
        return self.inv

    def name(self) -> str:
        return self.rng.choice(NAMES)

    def item(self) -> str:
        return self.rng.choice(ITEMS)


# ── strategies: each returns a list of records ───────────────────────────────

def s_valid_random(c: _Ctx):
    r = c.rng
    n = r.randint(1, 5)
    recs = [H(c.next_inv(), c.name(), n, r.randint(0, 9999), r.randint(0, 9999))]
    recs += [I(c.item(), r.randint(1, 50), r.randint(1, 500000)) for _ in range(n)]
    return recs


def s_halfcent_disc(c: _Ctx):
    """subtotal * disc_rate / 100 lands exactly on half a cent."""
    r = c.rng
    for _ in range(200):
        d = r.randint(1, 9999)
        start = r.randint(1, 50000)
        for s in range(start, start + 400):
            if (s * d) % 10000 == 5000:
                return [H(c.next_inv(), c.name(), 1, d, r.randint(0, 9999)), I(c.item(), 1, s)]
    return [H(c.next_inv(), c.name(), 1, 2500, 0), I(c.item(), 1, 2)]


def s_halfcent_tax(c: _Ctx):
    """after_discount * tax_rate / 100 lands exactly on half a cent."""
    r = c.rng
    for _ in range(200):
        d = r.randint(0, 9999)
        s = r.randint(1, 300000)
        sub = Decimal(s) / 100
        ds = _q(sub - _q(sub * Decimal(d) / 10000))
        ds_c = int(ds * 100)
        cands = [t for t in range(1, 10000) if (ds_c * t) % 10000 == 5000]
        if cands:
            return [H(c.next_inv(), c.name(), 1, d, r.choice(cands)), I(c.item(), 1, s)]
    return [H(c.next_inv(), c.name(), 1, 0, 2500), I(c.item(), 1, 2)]


def s_boundary_subtotal(c: _Ctx):
    """Subtotal at, just under and just over the 999999.99 overflow guard."""
    r = c.rng
    v = r.choice([[(1, 99999999)], [(1, 99999998)], [(2, 50000000)], [(1, 99999999), (1, 1)],
                  [(3, 33333333)]])
    recs = [H(c.next_inv(), c.name(), len(v), r.randint(0, 9999), r.randint(0, 9999))]
    recs += [I(c.item(), q, p) for q, p in v]
    return recs


def s_zero_qty(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), c.name(), 2, r.randint(0, 9999), r.randint(0, 9999)),
            I(c.item(), 0, r.randint(1, 99999)), I(c.item(), r.randint(1, 9), r.randint(1, 99999))]


def s_zero_price(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), c.name(), 1, r.randint(0, 9999), r.randint(0, 9999)),
            I(c.item(), r.randint(1, 9999), 0)]


def s_empty_customer_recovery(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), '', 1, 0, 0), I(c.item(), 1, 100),
            H(c.next_inv(), c.name(), 1, r.randint(0, 9999), r.randint(0, 9999)),
            I(c.item(), r.randint(1, 20), r.randint(1, 99999))]


# adversarial-only ------------------------------------------------------------

def s_max_fields(c: _Ctx):
    return [H(999999, 'M' * 30, 99, 9999, 9999), I('Z' * 20, 9999, 99999999)]


def s_wide_line_total(c: _Ctx):
    """Line total >= 10,000,000.00: wider than the 7 integer digits of ZZZZZZ9.99."""
    r = c.rng
    return [H(c.next_inv(), c.name(), 1, 0, 0), I(c.item(), r.randint(101, 9999), r.randint(10000000, 99999999))]


def s_wide_grand_total(c: _Ctx):
    """Several near-limit invoices so the grand total passes 10,000,000.00."""
    r = c.rng
    recs = []
    for _ in range(r.randint(6, 9)):
        recs += [H(c.next_inv(), c.name(), 1, 0, 9999), I(c.item(), 1, 99999999)]
    return recs


def s_leading_space_text(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), '   ' + c.name(), 1, r.randint(0, 9999), 0), I('  ' + c.item(), 1, r.randint(1, 9999))]


def s_junk_numeric(c: _Ctx):
    r = c.rng
    field = r.choice(['inv', 'count', 'disc', 'tax', 'qty', 'price'])
    j = r.choice(JUNK)
    h = dict(inv=c.next_inv(), cust=c.name(), count=1, disc=r.randint(0, 9999), tax=r.randint(0, 9999))
    it = dict(desc=c.item(), qty=r.randint(1, 20), price_cents=r.randint(1, 99999))
    if field in h:
        h[field] = j
    elif field == 'qty':
        it['qty'] = j
    else:
        it['price_cents'] = (j + '00')[:8].rjust(8)
    return [H(**h), I(**it)]


def s_max_values(c: _Ctx):
    """Every numeric field at its PIC maximum, with a correct item count."""
    return [H(999999, 'M' * 30, 1, 9999, 9999), I('Z' * 20, 9999, 99999999)]


def s_count_more(c: _Ctx):
    """Header promises more items than follow; a further invoice comes next."""
    r = c.rng
    return [H(c.next_inv(), c.name(), 3, r.randint(0, 9999), r.randint(0, 9999)), I(c.item(), 1, 1000),
            H(c.next_inv(), c.name(), 2, 0, 0), I(c.item(), 2, 2500), I(c.item(), 1, 700)]


def s_count_less(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), c.name(), 1, r.randint(0, 9999), r.randint(0, 9999)),
            I(c.item(), 1, 1000), I(c.item(), 2, 2000)]


def s_blank_or_unknown(c: _Ctx):
    r = c.rng
    odd = r.choice(['', 'X' + 'junk record'.ljust(79), ' ' * 80, 'i' + 'lower item'.ljust(79)])
    return [H(c.next_inv(), c.name(), 3, r.randint(0, 9999), r.randint(0, 9999)),
            I(c.item(), 1, 1500), odd, I(c.item(), 2, 999)]


def s_zero_count(c: _Ctx):
    return [H(c.next_inv(), c.name(), 0, 1000, 1000), I(c.item(), 1, 5000)]


def s_short_record(c: _Ctx):
    r = c.rng
    return [H(c.next_inv(), c.name(), 1, r.randint(0, 9999), r.randint(0, 9999)).rstrip(),
            I(c.item(), r.randint(1, 9), r.randint(1, 9999)).rstrip()]


def s_truncated_eof(c: _Ctx):
    """Must be the last block: header expects 3 items, only 1 before EOF."""
    return [H(c.next_inv(), c.name(), 3, 500, 500), I(c.item(), 1, 1234)]


VALID = {
    'valid_random': (s_valid_random, 4), 'halfcent_disc': (s_halfcent_disc, 3),
    'halfcent_tax': (s_halfcent_tax, 3), 'boundary_subtotal': (s_boundary_subtotal, 2),
    'zero_qty': (s_zero_qty, 1), 'zero_price': (s_zero_price, 1),
    'empty_customer_recovery': (s_empty_customer_recovery, 1),
}
ADVERSARIAL_ONLY = {
    'max_fields': (s_max_fields, 1), 'wide_line_total': (s_wide_line_total, 1),
    'wide_grand_total': (s_wide_grand_total, 1), 'leading_space_text': (s_leading_space_text, 1),
    'junk_numeric': (s_junk_numeric, 2), 'count_more': (s_count_more, 1),
    'count_less': (s_count_less, 1), 'blank_or_unknown': (s_blank_or_unknown, 1),
    'zero_count': (s_zero_count, 1), 'short_record': (s_short_record, 1),
    'truncated_eof': (s_truncated_eof, 1),
}
# Added after the first seeded runs; kept out of the mixed pool so earlier
# (seed, index) cases regenerate identically. Use with --strategy.
TARGETED_ONLY = {'max_values': (s_max_values, 1)}

NOT_APPLICABLE = {
    'comp3_packed_decimal': 'invoice.cob declares no COMP-3 fields',
    'signed_fields': 'invoice.cob declares no PIC S fields; NUMVAL results are moved to unsigned fields',
    'on_size_error': 'invoice.cob has no ON SIZE ERROR clauses',
}


def strategies(profile: str) -> dict:
    if profile == 'valid':
        return dict(VALID)
    if profile == 'adversarial':
        return {**VALID, **ADVERSARIAL_ONLY}
    raise ValueError(f'unknown profile {profile!r}')


def make_case(seed: int, index: int, profile: str = 'adversarial', strategy: str | None = None) -> dict:
    rng = random.Random(seed * 1_000_003 + index)
    strat = strategies(profile)
    if strategy is not None:
        # Targeted mode: every block uses one strategy, for clean root-cause attribution.
        if profile == 'adversarial':
            strat = {**strat, **TARGETED_ONLY}
        if strategy not in strat:
            raise ValueError(f'strategy {strategy!r} not in profile {profile!r}')
        ctx = _Ctx(rng)
        if strategy == 'truncated_eof':
            return {'seed': seed, 'index': index, 'profile': profile, 'strategy': strategy,
                    'tags': [strategy], 'records': s_truncated_eof(ctx)}
        blocks = rng.randint(1, 3)
        records = []
        for _ in range(blocks):
            records += strat[strategy][0](ctx)
        return {'seed': seed, 'index': index, 'profile': profile, 'strategy': strategy,
                'tags': [strategy] * blocks, 'records': records}
    names = sorted(strat)
    weights = [strat[n][1] for n in names]
    ctx = _Ctx(rng)
    blocks = rng.randint(1, 3)
    tags, records = [], []
    for _ in range(blocks):
        tag = rng.choices(names, weights)[0]
        if tag == 'truncated_eof':  # only valid as the final block
            continue
        tags.append(tag)
        records += strat[tag][0](ctx)
    if not tags:
        tags.append('valid_random')
        records += s_valid_random(ctx)
    if profile == 'adversarial' and rng.random() < 0.08:
        tags.append('truncated_eof')
        records += s_truncated_eof(ctx)
    return {'seed': seed, 'index': index, 'profile': profile, 'tags': tags, 'records': records}
