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
import time

from fuzz.boundary import boundary_cases, tie_cases
from fuzz.compare import classify
from fuzz.explain import explain
from fuzz.generator import JUNK, H, I, make_case
from fuzz.ledger import load as load_ledger
from fuzz.oracle import CobolOracle
from fuzz.shrink import Budget, ddmin, simplify_fields

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCENARIOS = ('basic', 'edge', 'invalid', 'rounding')
MAX_FORWARD = 3


def correction_rules() -> frozenset:
    """Rules for which the ledger declares a CORRECTION (any decision except PRESERVE_LEGACY).
    Only these can ever excuse a difference; a PRESERVE_LEGACY rule (D1, D9) never can."""
    return frozenset(r for r, e in load_ledger()['by_rule'].items() if e['decision'] != 'PRESERVE_LEGACY')


def refuse_rules() -> frozenset:
    """Rules whose declared port behaviour is to REFUSE the record (observable from outside)."""
    return frozenset(r for r, e in load_ledger()['by_rule'].items() if e['decision'] == 'REFUSE_INPUT')


REJECT_PREFIX = 'RecordFormatError:'


def covered(rules, corr=None, port_error=None, refuse=None) -> bool:
    """True if the input triggers a declared correction that the port visibly honours, so the
    difference MIGHT be approved. A port that meets a REFUSE_INPUT rule (D7/D8) but does not refuse
    the record breaks its own declaration: that difference is NOT covered."""
    corr = corr if corr is not None else correction_rules()
    refuse = refuse if refuse is not None else refuse_rules()
    rules = set(rules)
    if rules & refuse and not (port_error or '').startswith(REJECT_PREFIX):
        return False
    return bool(rules & corr)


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
    """Black-box search. `run_port` is the ONLY information about the port (see module doc)."""
    t0 = time.perf_counter()
    emit = on_event or (lambda e: None)
    plan = plan or {}
    found: list[dict] = []
    golden: dict[str, bool] = {}
    counts: dict[str, int] = {}
    stop_reason = 'schedule complete'
    corr, refuse = correction_rules(), refuse_rules()
    with CobolOracle() as oracle:
        def differs(recs):
            c = oracle.run(recs)
            p = run_port(recs)
            return classify(c, p), c, p

        step = None
        for strategy, idx, recs, why in schedule(seed, **plan):
            if should_stop and should_stop():
                stop_reason = 'stopped by request'
                break
            if time.perf_counter() - t0 > time_limit:
                stop_reason = f'time limit {time_limit:.0f} s'
                break
            if strategy != step:
                step = strategy
                emit({'type': 'step', 'step': strategy, 'cobol_runs': oracle.runs})
            counts[strategy] = counts.get(strategy, 0) + 1
            res, c, p = differs(recs)
            if strategy == 'golden':
                with open(os.path.join(ROOT, 'golden', f'output_{idx}.txt'), encoding='ascii') as f:
                    golden[idx] = p.get('lines') == [ln.rstrip('\r\n') for ln in f]
                emit({'type': 'golden', 'scenario': idx, 'pass': golden[idx]})
            if counts[strategy] % 10 == 0:
                emit({'type': 'progress', 'step': strategy, 'cases': sum(counts.values()), 'cobol_runs': oracle.runs,
                      'discrepancies': len(found)})
            if res['verdict'] == 'MATCH':
                continue
            rules = rules_of(recs, p.get('lines'))
            d = {'strategy': strategy, 'index': idx, 'why': why, 'records': recs, 'rules': rules,
                 'verdict': res['verdict'], 'categories': res['categories'],
                 'case_number': sum(counts.values()), 'port_error': p.get('error')}
            found.append(d)
            emit({'type': 'discrepancy', 'strategy': strategy, 'case_number': d['case_number'], 'why': why,
                  'compare_verdict': res['verdict'], 'ledger_rules': rules, 'records': len(recs),
                  'covered_by_declared_correction': covered(rules, corr, p.get('error'), refuse)})
            d['covered'] = covered(rules, corr, p.get('error'), refuse)
            if not d['covered']:   # no declared correction could explain it: minimise this one and stop
                stop_reason = 'found a discrepancy that no declared correction covers'
                break

        cases_run = sum(counts.values())
        forward = pick(found, corr)
        for d in forward:
            if should_stop and should_stop():
                break
            orig_rules = set(d['rules'])

            def failing(rs, _orig=orig_rules, _uncovered=not d['covered']):
                # Keep a smaller input only if it still differs, triggers no rule the original did
                # not, and - when the original was NOT covered by any declared correction - is still
                # not covered. (Measured 2026-11-28: without the last condition M21 shrank from an
                # uncovered input to a covered D8-only one, and was then approved.)
                r, _c, p = differs(rs)
                if r['verdict'] == 'MATCH':
                    return False
                rl = set(rules_of(rs, p.get('lines')))
                if not rl <= _orig:
                    return False
                return not (_uncovered and covered(rl, corr, p.get('error'), refuse))

            before = oracle.runs
            emit({'type': 'shrink_start', 'strategy': d['strategy'], 'records': len(d['records'])})
            b = Budget(shrink_budget)
            m = ddmin(list(d['records']), failing, b)
            m = simplify_fields(m, failing, b)
            m = simplify_numbers(m, failing, b)
            if not failing(m):   # never forward an input that no longer fails
                m = d['records']
            d['minimal'] = m
            d['shrink'] = {'from_records': len(d['records']), 'to_records': len(m), 'oracle_runs': oracle.runs - before}
            d['minimal_rules'] = rules_of(m, run_port(m).get('lines'))
            emit({'type': 'shrink_done', **d['shrink']})
        total_runs = oracle.runs
    return {'golden': golden, 'golden_all_pass': bool(golden) and all(golden.values()),
            'cases_run': cases_run, 'by_strategy': counts, 'cobol_runs': total_runs,
            'discrepancies_found': len(found), 'forwarded': forward, 'stop_reason': stop_reason,
            'seconds': round(time.perf_counter() - t0, 2)}


def pick(found: list[dict], corr=None) -> list[dict]:
    """At most MAX_FORWARD distinct discrepancies, the ones no declared correction can explain
    first, then one per distinct set of ledger rules (earliest found)."""
    corr = corr if corr is not None else correction_rules()
    out, seen = [], set()
    for d in sorted(found, key=lambda d: (d['covered'], d['case_number'])):
        sig = tuple(d['rules']) if d['covered'] else ('UNDECLARED', tuple(d['rules']), d['verdict'])
        if sig in seen:
            continue
        seen.add(sig)
        out.append(d)
        if len(out) == MAX_FORWARD:
            break
    return out
