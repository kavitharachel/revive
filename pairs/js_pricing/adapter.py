"""
JavaScript -> Python migration pair: pairs/js_pricing/legacy/pricing.js (run for real under
Node.js) -> pairs/js_pricing/python/pricing.py.

Everything here is specific to this pair (record format, report parser, rule detector, input
generators, how mined thresholds map to input fields). Discovery, minimisation, counterfactual
replay, verdict and the blind challenge are the shared engine.
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import types
from decimal import Decimal, ROUND_HALF_UP

from engine.casefile import build_case_file as _build_case_file
from engine.challenge import FIX_PREFIX, fix_base as _fix_base
from engine.compare import classify as _classify
from engine.ledger import load as _load_ledger
from engine.mining import field_sweep, mine_comparisons, simplify_delimited_numbers
from engine.pairs import Pair
from engine.switchset import SwitchSet
from pairs.js_pricing.mutants import MUTANTS, apply
from pairs.js_pricing.switches import SWITCHES

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
HERE = os.path.join('pairs', 'js_pricing')
LEGACY = os.path.join(HERE, 'legacy', 'pricing.js')
PORT = os.path.join(HERE, 'python', 'pricing.py')
SCENARIOS = ('basic', 'edge', 'mixed')

RULES = {
    'J1': 'Floating-point money changes a printed amount', 'J2': 'Lexicographic TOP LINE differs',
    'J3': 'Malformed or missing numeric field', 'J4': 'Subtotal at the free-shipping threshold',
    'J5': 'Coupon above the 30 % cap', 'J6': 'Order without lines', 'J7': 'Line before any order',
}
_INT = re.compile(r'[0-9]{1,6}')
_MONEY = re.compile(r'[0-9]{1,7}(\.[0-9]{1,2})?')
_RATE = re.compile(r'[0-9]{1,2}(\.[0-9]{1,3})?')
CENT = Decimal('0.01')

# ── report parsing ─────────────────────────────────────────────────────────────
_P = [
    ('order', re.compile(r'^ORDER (?P<order_id>\S*) ?(?P<customer>.*)$')),
    ('line', re.compile(r'^  (?P<sku>.*) x(?P<qty>\S+) @ (?P<price>\S+) = (?P<line_total>\S+)$')),
    ('subtotal', re.compile(r'^  SUBTOTAL (?P<subtotal>.*)$')),
    ('discount', re.compile(r'^  DISCOUNT (?P<discount>.*)$')),
    ('shipping', re.compile(r'^  SHIPPING (?P<shipping>.*)$')),
    ('tax', re.compile(r'^  TAX (?P<tax>.*)$')),
    ('total', re.compile(r'^  TOTAL (?P<total>.*)$')),
    ('top', re.compile(r'^  TOP LINE (?P<top_line>.*)$')),
    ('empty', re.compile(r'^  NO ITEMS$')),
    ('summary', re.compile(r'^SUMMARY ORDERS (?P<order_count>\S+) GRAND (?P<grand_total>.*)$')),
]
FIELD_CATEGORY = {k: 'FINANCIAL' for k in ('qty', 'price', 'line_total', 'subtotal', 'discount', 'shipping', 'tax',
                                           'total', 'top_line', 'order_count', 'grand_total')}
FIELD_CATEGORY.update({'order_id': 'TEXT', 'customer': 'TEXT', 'sku': 'TEXT'})


def parse_line(line):
    if line is None:
        return 'none', {}
    for kind, rx in _P:
        m = rx.match(line)
        if m:
            return kind, m.groupdict()
    return 'text', {'text': line}


# ── rule detector (prioritisation and switch planning only; never a verdict) ──────────────────────
def _js_round2(x):
    v = x * 100
    r = math.floor(v)
    if v - r >= 0.5:
        r += 1
    return r / 100


def _dec_round2(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def _orders(records):
    """-> (orders, rules): orders as dicts with valid numeric fields only."""
    rules, orders, cur = set(), [], None
    for rec in records:
        f = rec.split(',')
        if f[0] == 'O':
            if len(f) < 5 or not _INT.fullmatch(f[3]) or not _RATE.fullmatch(f[4]):
                rules.add('J3')
                cur = {'bad': True, 'lines': []}
            else:
                cur = {'bad': False, 'coupon': int(f[3]), 'tax': f[4], 'lines': []}
            orders.append(cur)
        elif f[0] == 'L':
            if cur is None:
                rules.add('J7')
                continue
            if len(f) < 4 or not _INT.fullmatch(f[2]) or not _MONEY.fullmatch(f[3]):
                rules.add('J3')
                cur['bad'] = True
            else:
                cur['lines'].append((int(f[2]), f[3]))
    return orders, rules


def detect(records):
    orders, rules = _orders(records)
    gd, gf, any_valid = Decimal(0), 0, False
    for o in orders:
        if not o['lines'] and not o['bad']:
            rules.add('J6')
            continue
        if o['bad']:
            continue
        if o['coupon'] > 30:
            rules.add('J5')
        c = min(o['coupon'], 30)
        ld = [_dec_round2(q * Decimal(p)) for q, p in o['lines']]
        lf = [_js_round2(q * float(p)) for q, p in o['lines']]
        sd, sf = sum(ld, Decimal(0)), 0
        for x in lf:
            sf = sf + x
        dd, df = _dec_round2(sd * c / 100), _js_round2(sf * c / 100)
        shd, shf = (Decimal(0) if sd >= 50 else Decimal('4.99')), (0 if sf >= 50 else 4.99)
        td, tf = sd - dd + shd, sf - df + shf
        xd, xf = _dec_round2(td * Decimal(o['tax']) / 100), _js_round2(tf * float(o['tax']) / 100)
        totd, totf = _dec_round2(td + xd), _js_round2(tf + xf)
        pairs = list(zip(ld, lf)) + [(sd, sf), (dd, df), (shd, shf), (xd, xf), (totd, totf)]
        if any(f'{a:.2f}' != f'{b:.2f}' for a, b in pairs):
            rules.add('J1')
        if Decimal('49.99') <= sd <= Decimal('50.01') or (sd >= 50) != (sf >= 50):
            rules.add('J4')
        if len(ld) >= 2 and sorted(f'{x:.2f}' for x in ld)[-1] != f'{max(ld):.2f}':
            rules.add('J2')
        gd, gf, any_valid = gd + totd, gf + totf, True
    if any_valid and f'{gd:.2f}' != f'{gf:.2f}':
        rules.add('J1')
    return sorted(rules)


# ── input generators ───────────────────────────────────────────────────────────
NAMES = ['Acme', 'Globex', 'Initech', 'Umbrella', 'Hooli', 'Stark', 'Wayne', 'Tyrell']
SKUS = ['WIDGET', 'GADGET', 'CABLE', 'TONER', 'BOLTS', 'LICENCE', 'SUPPORT', 'BOOK']
RATES = ['0', '5', '7.5', '8.25', '10', '19.6', '20', '13']


def _price(rng):
    c = rng.choice([rng.randint(1, 999), rng.randint(100, 9999), rng.randint(1000, 99999), rng.randint(1, 250000)])
    return f'{c // 100}.{c % 100:02d}' if rng.random() < 0.85 else str(c // 100 or 1)


def _order(rng, oid, n_lines=None):
    recs = [f'O,{oid},{rng.choice(NAMES)},{rng.choice([0, 0, 5, 10, 15, 20, 25, 30, rng.randint(0, 40)])},'
            f'{rng.choice(RATES)}']
    for _ in range(n_lines if n_lines is not None else rng.randint(1, 5)):
        recs.append(f'L,{rng.choice(SKUS)},{rng.choice([1, 1, 2, 3, rng.randint(1, 20), rng.randint(1, 200)])},'
                    f'{_price(rng)}')
    return recs


def random_case(seed, i):
    rng = random.Random(seed * 1_000_003 + i)
    recs = []
    for k in range(rng.randint(1, 3)):
        recs += _order(rng, 1000 + i * 10 + k)
    return recs


def structural_case(seed, i):
    rng = random.Random(seed * 7_000_003 + i)
    kind = rng.choice(['orphan', 'empty', 'missing', 'extra', 'unknown', 'blank', 'many', 'lower', 'junk'])
    base = _order(rng, 5000 + i)
    if kind == 'orphan':
        recs = ['L,STRAY,1,1.00'] + base
    elif kind == 'empty':
        recs = [f'O,{6000 + i},EMPTY,0,0'] + base + [f'O,{7000 + i},EMPTY,10,5']
    elif kind == 'missing':
        r = rng.choice(range(len(base)))
        recs = list(base)
        recs[r] = ','.join(recs[r].split(',')[:-1])
    elif kind == 'extra':
        recs = [r + ',EXTRA' for r in base]
    elif kind == 'unknown':
        recs = base[:1] + ['X,COMMENT,1,2'] + base[1:]
    elif kind == 'blank':
        recs = base[:1] + [''] + base[1:]
    elif kind == 'many':
        recs = _order(rng, 8000 + i, n_lines=rng.randint(6, 12))
    elif kind == 'lower':
        recs = [r.lower() if r.startswith('L') and rng.random() < 0.5 else r for r in base]
    else:
        recs = list(base)
        r = rng.randrange(len(recs))
        f = recs[r].split(',')
        j = rng.randrange(2, len(f))
        f[j] = rng.choice(['12abc', ' 7', '-3', '1e2', 'abc', '5.555'])
        recs[r] = ','.join(f)
    return recs, kind


def _lines_for(cents):
    """One line whose total is exactly `cents`."""
    return [f'L,ITEM,1,{cents // 100}.{cents % 100:02d}']


def boundary_cases(source):
    out = []
    for t in mine_comparisons(source):
        v = t['value']
        if 'subtotal' in t['expr']:
            for delta in (Decimal('-0.01'), Decimal('0'), Decimal('0.01'), Decimal('1')):
                cents = int((v + delta) * 100)
                out.append({'records': ['O,9100,BOUNDARY,0,0'] + _lines_for(cents),
                            'why': f"subtotal {(v + delta):.2f} near `{t['expr']}` (pricing.js:{t['line']})"})
                out.append({'records': ['O,9101,BOUNDARY,0,0', 'L,A,1,0.01'] + _lines_for(cents - 1),
                            'why': f"two lines summing to {(v + delta):.2f} near `{t['expr']}` (pricing.js:{t['line']})"})
        elif 'coupon' in t['expr']:
            for delta in (-1, 0, 1, 5):
                out.append({'records': [f'O,9200,BOUNDARY,{int(v) + delta},0', 'L,ITEM,1,100.00'],
                            'why': f"coupon {int(v) + delta} near `{t['expr']}` (pricing.js:{t['line']})"})
    return out


def tie_cases(seed, n):
    """Inputs whose discount or tax is exactly half a cent before rounding (both cent parities)."""
    rng = random.Random(seed)
    out = []
    for _ in range(n * 4):
        if len(out) >= n:
            break
        which = rng.choice(['discount', 'tax'])
        rate = rng.randint(1, 30)
        start = rng.randint(1000, 400000)
        for s in range(start, start + 400):
            if (s * rate) % 100 == 50:
                parity = (s * rate // 100) % 2
                if which == 'discount':
                    rec = [f'O,9300,TIE,{rate},0'] + _lines_for(s)
                elif s >= 5000:
                    rec = [f'O,9301,TIE,0,{rate}'] + _lines_for(s)
                else:
                    continue
                out.append({'records': rec, 'why': f'{which} {s / 100:.2f} x {rate}% = exact half cent '
                                                   f'({"odd" if parity else "even"} cent)'})
                break
    return out


SWEEP_BASE = ['O,9001,SWEEP,10,5', 'L,ITEM,2,12.34']
SWEEP_POSITIONS = [(0, 3, 'coupon'), (0, 4, 'tax rate'), (1, 2, 'quantity'), (1, 3, 'unit price')]


def simplify_text(records, failing, budget):
    recs = list(records)
    for i, r in enumerate(recs):
        f = r.split(',')
        if f[0] in ('O', 'L') and len(f) > 2 and budget.ok():
            g = list(f)
            g[2 if f[0] == 'O' else 1] = 'C' if f[0] == 'O' else 'S'
            trial = recs[:i] + [','.join(g)] + recs[i + 1:]
            if trial != recs:
                budget.used += 1
                if failing(trial):
                    recs = trial
    return recs


# ── the pair ───────────────────────────────────────────────────────────────────
class JsPricingPair(Pair):
    id = 'js-python'
    title = 'JavaScript order pricing -> Python'
    source_lang, target_lang = 'JavaScript', 'Python'
    source_file, port_file = LEGACY.replace(os.sep, '/'), PORT.replace(os.sep, '/')
    default_plan = {'n_random': 40, 'n_boundary': 20, 'n_ties': 24, 'n_sweep': 72, 'n_struct': 40}

    def __init__(self):
        self.switches = SwitchSet(SWITCHES)
        self._ledger = None
        self.mutants = [{**m, 'equivalent': bool(m.get('equivalent'))} for m in MUTANTS]
        self.simplifiers = [simplify_text, simplify_delimited_numbers]

    def ledger(self):
        if self._ledger is None:
            self._ledger = _load_ledger(os.path.join(ROOT, HERE, 'ledger.json'), RULES, SWITCHES)
        return self._ledger

    def origin_source(self):
        with open(os.path.join(ROOT, PORT), encoding='utf-8') as f:
            return f.read()

    def valid_port(self, port):
        if port == 'canonical':
            return True
        if isinstance(port, str) and port.startswith(FIX_PREFIX):
            return port[len(FIX_PREFIX):] in self.switches.order
        return any(m['id'] == port for m in MUTANTS)

    def fix_base(self, port):
        return _fix_base(self.switches, self.ledger(), port)

    def port_source(self, port):
        src = self.origin_source()
        if port == 'canonical':
            return src
        if isinstance(port, str) and port.startswith(FIX_PREFIX):
            out, err = self.switches.build_shadow(src, self.fix_base(port))
        else:
            m = next((m for m in MUTANTS if m['id'] == port), None)
            if m is None:
                raise ValueError(f'unknown port {port!r}')
            out, err = apply(src, m)
        if out is None:
            raise ValueError(f'port {port} invalid: {err}')
        return out

    def oracle(self):
        from engine.node_oracle import NodeOracle
        return NodeOracle(os.path.join(ROOT, LEGACY), 'priceOrders')

    def runtime_version(self):
        from engine.node_oracle import node_version
        return 'Node.js ' + node_version()

    def run_port(self, port):
        mod = types.ModuleType('js_pricing_port')
        mod.__file__ = os.path.join(ROOT, PORT)
        exec(compile(self.port_source(port), mod.__file__, 'exec'), mod.__dict__)

        def run(records):
            try:
                return {'lines': list(mod.process(list(records))), 'error': None}
            except Exception as e:  # noqa: BLE001
                return {'lines': None, 'error': f'{type(e).__name__}: {e}'}
        return run

    def schedule(self, seed, n_random=40, n_boundary=20, n_ties=24, n_sweep=72, n_struct=40):
        for s in SCENARIOS:
            yield 'golden', s, self.golden_input(s), f'golden scenario {s}'
        for i in range(n_random):
            yield 'random', i, random_case(seed, i), 'seeded valid orders'
        with open(os.path.join(ROOT, LEGACY), encoding='utf-8') as f:
            src = f.read()
        for i, c in enumerate(boundary_cases(src)[:n_boundary]):
            yield 'boundary', i, c['records'], c['why']
        for i, c in enumerate(tie_cases(seed, n_ties)):
            yield 'tie', i, c['records'], c['why']
        for i, c in enumerate(field_sweep(SWEEP_BASE, SWEEP_POSITIONS)[:n_sweep]):
            yield 'field', i, c['records'], c['why']
        for i in range(n_struct):
            recs, kind = structural_case(seed, i)
            yield 'structure', i, recs, f'structural batch ({kind})'

    def golden_input(self, s):
        with open(os.path.join(ROOT, HERE, 'testdata', f'input_{s}.csv'), encoding='utf-8') as f:
            return [ln.rstrip('\r\n') for ln in f]

    def golden(self, s):
        with open(os.path.join(ROOT, HERE, 'golden', f'output_{s}.json'), encoding='utf-8') as f:
            return json.load(f)['lines']

    def rules_of(self, records, port_lines):
        return detect(records)

    def classify(self, src, port):
        return _classify(src, port, parse_line, FIELD_CATEGORY)

    def build_case_file(self, records, port, label=None):
        return _build_case_file(self, records, port, label)


PAIR = JsPricingPair()
