"""
Blind discovery, language-independent (moved from fuzz/discover.py; logic unchanged).

discover(run_port, pair, ...) searches for inputs on which the port under test and the REAL legacy
program disagree, then minimises them.

BLINDNESS. About the port, this receives only `run_port(records) -> {'lines', 'error'}`. It never
sees the port's source, id, card, mutant, patch, a defect-specific trigger or a saved
counterexample. From the pair it uses only generic services: the legacy oracle, the search
schedule (golden scenarios, generators, thresholds mined from the legacy source), the rule
detector and the declared-fixes ledger (to PRIORITISE inputs no declared correction could explain;
never to decide a verdict). Verdicts are decided by the pair's case-file engine, not here.
"""
from __future__ import annotations

import time

from fuzz.shrink import Budget, ddmin   # generic delta debugging (no record layout)

MAX_FORWARD = 3
REJECT_PREFIX = 'RecordFormatError:'


def correction_rules(ledger) -> frozenset:
    """Rules with a declared CORRECTION (any decision except PRESERVE_LEGACY)."""
    return frozenset(r for r, e in ledger['by_rule'].items() if e['decision'] != 'PRESERVE_LEGACY')


def refuse_rules(ledger) -> frozenset:
    return frozenset(r for r, e in ledger['by_rule'].items() if e['decision'] == 'REFUSE_INPUT')


def covered(rules, corr, port_error=None, refuse=frozenset()) -> bool:
    """True if the input triggers a declared correction that the port visibly honours. A port that
    meets a REFUSE_INPUT rule but does not refuse the record breaks its own declaration."""
    rules = set(rules)
    if rules & refuse and not (port_error or '').startswith(REJECT_PREFIX):
        return False
    return bool(rules & corr)


def pick(found: list[dict]) -> list[dict]:
    """At most MAX_FORWARD distinct discrepancies: uncovered first, then one per rule set."""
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


def discover(run_port, pair, *, seed: int = 2026, on_event=None, should_stop=None, shrink_budget: int = 80,
             time_limit: float = 120.0, plan: dict | None = None) -> dict:
    t0 = time.perf_counter()
    emit = on_event or (lambda e: None)
    plan = plan or {}
    found: list[dict] = []
    golden: dict[str, bool] = {}
    counts: dict[str, int] = {}
    stop_reason = 'schedule complete'
    led = pair.ledger()
    corr, refuse = correction_rules(led), refuse_rules(led)
    with pair.oracle() as oracle:
        def differs(recs):
            c = oracle.run(recs)
            p = run_port(recs)
            return pair.classify(c, p), c, p

        step = None
        for strategy, idx, recs, why in pair.schedule(seed, **plan):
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
                golden[idx] = p.get('lines') == pair.golden(idx)
                emit({'type': 'golden', 'scenario': idx, 'pass': golden[idx]})
            if counts[strategy] % 10 == 0:
                emit({'type': 'progress', 'step': strategy, 'cases': sum(counts.values()), 'cobol_runs': oracle.runs,
                      'discrepancies': len(found)})
            if res['verdict'] == 'MATCH':
                continue
            rules = pair.rules_of(recs, p.get('lines'))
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
        forward = pick(found)
        for d in forward:
            if should_stop and should_stop():
                break
            orig_rules = set(d['rules'])

            def failing(rs, _orig=orig_rules, _uncovered=not d['covered']):
                # Keep a smaller input only if it still differs, triggers no rule the original did
                # not, and - when the original was NOT covered - is still not covered.
                r, _c, p = differs(rs)
                if r['verdict'] == 'MATCH':
                    return False
                rl = set(pair.rules_of(rs, p.get('lines')))
                if not rl <= _orig:
                    return False
                return not (_uncovered and covered(rl, corr, p.get('error'), refuse))

            before = oracle.runs
            emit({'type': 'shrink_start', 'strategy': d['strategy'], 'records': len(d['records'])})
            b = Budget(shrink_budget)
            m = ddmin(list(d['records']), failing, b)
            for simplify in pair.simplifiers:
                m = simplify(m, failing, b)
            if not failing(m):   # never forward an input that no longer fails
                m = d['records']
            d['minimal'] = m
            d['shrink'] = {'from_records': len(d['records']), 'to_records': len(m), 'oracle_runs': oracle.runs - before}
            d['minimal_rules'] = pair.rules_of(m, run_port(m).get('lines'))
            emit({'type': 'shrink_done', **d['shrink']})
        total_runs = oracle.runs
    return {'golden': golden, 'golden_all_pass': bool(golden) and all(golden.values()),
            'cases_run': cases_run, 'by_strategy': counts, 'cobol_runs': total_runs,
            'discrepancies_found': len(found), 'forwarded': forward, 'stop_reason': stop_reason,
            'seconds': round(time.perf_counter() - t0, 2)}
