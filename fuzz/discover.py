"""
Blind discovery (spec: .kiro/specs/blind-defect-challenge/ requirements 2 and 3).

discover(run_port, ...) searches for transactions on which the port under test and the real
COBOL binary disagree, then minimises them.

BLINDNESS. The only thing this module receives about the port is `run_port(records) ->
{'lines': [...] | None, 'error': str | None}`. It never sees the port's source, name, card,
mutant id, patch, a defect-specific trigger or any saved counterexample (a test checks the
imports and the signature). Everything it knows comes from:
  * the golden scenarios (cobol/testdata, golden/),
  * the generic input generator (fuzz/generator.py),
  * thresholds mined from the legacy program itself (fuzz/boundary.py),
  * the declared-fixes ledger, via the rule detector fuzz/explain.py (to PRIORITISE inputs
    that no declared correction could explain; never to decide a verdict).

Verdicts are not decided here: discrepancies are handed to fuzz/casefile.py by the caller.
"""
from __future__ import annotations

import os

from engine import discover as _engine
from fuzz.boundary import boundary_cases, tie_cases
from fuzz.explain import explain
from fuzz.generator import JUNK, H, I, make_case
from fuzz.ledger import load as load_ledger
from fuzz.shrink import Budget

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCENARIOS = ('basic', 'edge', 'invalid', 'rounding')
MAX_FORWARD = _engine.MAX_FORWARD


def correction_rules() -> frozenset:
    """Rules for which the ledger declares a CORRECTION (any decision except PRESERVE_LEGACY)."""
    return _engine.correction_rules(load_ledger())


def refuse_rules() -> frozenset:
    """Rules whose declared port behaviour is to REFUSE the record (observable from outside)."""
    return _engine.refuse_rules(load_ledger())


REJECT_PREFIX = _engine.REJECT_PREFIX


def covered(rules, corr=None, port_error=None, refuse=None) -> bool:
    """Shared engine rule (engine/discover.py covered), bound to the COBOL ledger."""
    corr = corr if corr is not None else correction_rules()
    refuse = refuse if refuse is not None else refuse_rules()
    return _engine.covered(rules, corr, port_error, refuse)


def _read(path: str) -> list[str]:
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


FIELDS = (('invoice number', 'H', 6), ('item count', 'H', 2), ('discount rate', 'H', 4), ('tax rate', 'H', 4),
          ('quantity', 'I', 4), ('unit price', 'I', 8))


def field_sweep(n_max: int = 72):
    """Deterministic input-validation sweep: one small valid invoice, with ONE numeric field at a
    time replaced by each malformed token of the generic generator (fuzz/generator.py JUNK: signs,
    spaces, letters, decimal points). Not derived from any defect; every port gets the same inputs."""
    out, seen = [], set()
    for name, rec, w in FIELDS:
        for tok in JUNK:
            t = tok.strip()
            if not t or len(t) > w:
                continue
            v = t.rjust(w)
            h = dict(inv=100001, cust='FIELD SWEEP', count=1, disc=1000, tax=500)
            it = dict(desc='ITEM', qty=2, price_cents=12345)
            key = {'invoice number': 'inv', 'item count': 'count', 'discount rate': 'disc', 'tax rate': 'tax',
                   'quantity': 'qty', 'unit price': 'price_cents'}[name]
            (h if rec == 'H' else it)[key] = v
            recs = [H(**h), I(**it)]
            if tuple(recs) in seen:
                continue
            seen.add(tuple(recs))
            out.append({'records': recs, 'why': f'{name} = {v!r} (malformed numeric field)'})
    return out[:n_max]


def schedule(seed: int, n_random: int = 40, n_boundary: int = 40, n_ties: int = 40, n_struct: int = 60,
             n_sweep: int = 72):
    """The search plan, in order. Yields (strategy, index, records, why)."""
    for s in SCENARIOS:
        yield 'golden', s, _read(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')), f'golden scenario {s}'
    for i in range(n_random):
        c = make_case(seed, i, 'valid')
        yield 'random', i, c['records'], 'seeded valid batch (' + ', '.join(c.get('tags') or []) + ')'
    for i, c in enumerate(boundary_cases(n_boundary)):
        yield 'boundary', i, c['records'], c['why']
    for i, c in enumerate(tie_cases(seed, n_ties)):
        yield 'tie', i, c['records'], c['why']
    for i, c in enumerate(field_sweep(n_sweep)):
        yield 'field', i, c['records'], c['why']
    for i in range(n_struct):
        c = make_case(seed, 1000 + i, 'adversarial')
        yield 'structure', i, c['records'], 'adversarial batch (' + ', '.join(c.get('tags') or []) + ')'


def rules_of(records: list[str], port_lines) -> list[str]:
    return sorted({r['rule'] for r in explain(records, {'python_lines': port_lines})['rules']})


# ── numeric-field minimisation (after ddmin over records) ────────────────────
def _round_down(n: int) -> list[int]:
    s = str(n)
    return sorted({1, int(s[0] + '0' * (len(s) - 1)), int(s[:2] + '0' * max(0, len(s) - 2))} - {n, 0})


def simplify_numbers(records: list[str], failing, budget: Budget) -> list[str]:
    """Try simpler numbers field by field (qty, price, discount, tax); keep a change only if the
    failure is preserved. Record counts are never touched (they define the structure)."""
    recs = list(records)
    fields = []  # (record index, start, width)
    for i, r in enumerate(recs):
        if r[:1] == 'H' and len(r) >= 47:
            fields += [(i, 39, 4), (i, 43, 4)]
        elif r[:1] == 'I' and len(r) >= 33:
            fields += [(i, 21, 4), (i, 25, 8)]
    for i, a, w in fields:
        raw = recs[i][a:a + w]
        if not raw.isdigit():
            continue
        n = int(raw)
        cands = ([0] if a in (39, 43) and n else []) + _round_down(n)
        for v in cands:
            if not budget.ok():
                return recs
            trial = list(recs)
            trial[i] = recs[i][:a] + str(v).zfill(w) + recs[i][a + w:]
            budget.used += 1
            if failing(trial):
                recs = trial
                break
    return recs


def discover(run_port, *, seed: int = 2026, on_event=None, should_stop=None, shrink_budget: int = 80,
             time_limit: float = 120.0, plan: dict | None = None) -> dict:
    """Black-box search: the shared engine (engine/discover.py) with the COBOL -> Python pair.
    `run_port` is the ONLY information about the port (see module doc)."""
    from engine.pairs import get_pair
    return _engine.discover(run_port, get_pair('cobol-python'), seed=seed, on_event=on_event,
                            should_stop=should_stop, shrink_budget=shrink_budget, time_limit=time_limit, plan=plan)


def pick(found: list[dict], corr=None) -> list[dict]:
    return _engine.pick(found)
