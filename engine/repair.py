"""
Automatic repair proposals for a port the Court ruled REGRESSION (spec: copilot-court-repair R3).

The Repairer receives a PATH to the port source (a temporary copy) and the counterexample inputs, and
nothing else: no card id, no mutant id, no expected answer, no canonical port. It

  1. localises the fault with Ochiai SBFL (failing = counterexamples, passing = inputs on which the
     port already equals the real legacy output: golden scenarios and seeded valid inputs);
  2. generates single-edit candidates on the most suspicious lines (engine/repair_ops.py);
  3. screens each candidate: compiles; every counterexample is no longer a regression under the
     unchanged forensic engine (byte-exact counterfactual replay); all golden scenarios pass; every
     passing input still passes.

It writes nothing into the repository. Candidates are proposals: they still need independent
reverification (engine/reverify.py) and a human decision.
"""
from __future__ import annotations

import ast
import difflib
import time

from engine import repair_ops
from engine import sbfl
from engine import source_runner as sr

OK_VERDICTS = ('FAITHFUL', 'APPROVED_DIVERGENCE')


def _passing_inputs(pair, mod, oracle, seed: int, n_random: int) -> tuple[list, list, dict]:
    """(passing inputs with their legacy results, golden list, golden pass map of the sealed port)."""
    golden = sr.golden_inputs(pair, seed)
    passing, gpass = [], {}
    for idx, recs in golden:
        ok = sr.run(mod, recs)['lines'] == pair.golden(idx)
        gpass[idx] = ok
        if ok:
            passing.append((recs, {'lines': pair.golden(idx), 'error': None}))
    k = 0
    for strategy, _idx, recs, _why in pair.schedule(seed, **pair.default_plan):
        if strategy != 'random' or k >= n_random:
            continue
        k += 1
        legacy = oracle.run(recs)
        if legacy.get('lines') is not None and sr.run(mod, recs)['lines'] == legacy['lines']:
            passing.append((recs, legacy))
    return passing, golden, gpass


def with_predicates(source: str, lines: list[int]) -> list[int]:
    """Control-dependence expansion: after each suspicious line, the test lines of the if/while/for
    statements that decide whether it runs (a wrong predicate is often scored lower than the block it
    guards, because passing runs evaluate the predicate too)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return lines
    guards: dict[int, list[int]] = {}
    for n in ast.walk(tree):
        if isinstance(n, (ast.If, ast.While, ast.For)):
            head = n.test.lineno if isinstance(n, (ast.If, ast.While)) else n.iter.lineno
            for child in n.body + n.orelse:
                for ln in range(child.lineno, (child.end_lineno or child.lineno) + 1):
                    guards.setdefault(ln, []).append(head)
    out: list[int] = []
    for ln in lines:
        for x in [ln] + sorted(guards.get(ln, []), reverse=True):
            if x not in out:
                out.append(x)
    return out


def repair(pair, port_path: str, counterexamples: list[list[str]], *, seed: int = 2026, top_k: int = 60,
           budget: int = 2000, max_screened: int = 3, n_random: int = 15, time_limit: float = 300.0) -> dict:
    t0 = time.time()
    with open(port_path, encoding='utf-8') as f:
        original = f.read()
    mod = sr.load(original)
    stats = {'tried': 0, 'compile': 0, 'no_effect': 0, 'counterexample': 0, 'golden': 0, 'passing': 0,
             'screened': 0}
    with pair.oracle() as oracle:
        cx = [(list(r), oracle.run(list(r))) for r in counterexamples]
        passing, golden, gpass = _passing_inputs(pair, mod, oracle, seed, n_random)
    before = [sr.run(mod, r)['lines'] for r, _ in cx]
    ranked = sbfl.ochiai(original, [r for r, _ in cx], [r for r, _ in passing])
    lines = with_predicates(original, [d['line'] for d in ranked if d['score'] > 0][:top_k])
    rank_of = {d['line']: (i + 1, d['score']) for i, d in enumerate(ranked)}
    found, stop = [], 'candidates exhausted'
    for cand in repair_ops.candidates(original, lines):
        if stats['tried'] >= budget:
            stop = 'budget'
            break
        if time.time() - t0 > time_limit:
            stop = 'time limit'
            break
        stats['tried'] += 1
        try:
            cmod = sr.load(cand['source'])
        except Exception:  # noqa: BLE001
            stats['compile'] += 1
            continue
        if [sr.run(cmod, r)['lines'] for r, _ in cx] == before:
            stats['no_effect'] += 1
            continue
        vr = sr.variants_runner(pair, cand['source'])
        if any(sr.judge(pair, cand['source'], r, leg, vr)['verdict'] not in OK_VERDICTS for r, leg in cx):
            stats['counterexample'] += 1
            continue
        if any(sr.run(cmod, recs)['lines'] != pair.golden(idx) for idx, recs in golden):
            stats['golden'] += 1
            continue
        if any(sr.run(cmod, r)['lines'] != leg['lines'] and
               sr.judge(pair, cand['source'], r, leg, vr)['verdict'] not in OK_VERDICTS for r, leg in passing):
            stats['passing'] += 1
            continue
        stats['screened'] += 1
        rank, score = rank_of.get(cand['line'], (None, None))
        diff = ''.join(difflib.unified_diff(original.splitlines(keepends=True), cand['source'].splitlines(keepends=True),
                                            'port (sealed, as tested)', 'port (repair candidate)', n=1))
        found.append({'op': cand['op'], 'line': cand['line'], 'old': cand['old'], 'new': cand['new'],
                      'sbfl_rank': rank, 'sbfl_score': score, 'diff': diff,
                      'source_sha256': sr.sha256_text(cand['source']), 'source': cand['source']})
        if len(found) >= max_screened:
            stop = 'enough screened candidates'
            break
    return {'status': 'CANDIDATES' if found else 'NO_REPAIR_FOUND', 'candidates': found, 'stats': stats,
            'stop_reason': stop, 'seconds': round(time.time() - t0, 1),
            'original_sha256': sr.sha256_text(original), 'golden_before': gpass,
            'passing_inputs': len(passing), 'counterexamples': len(cx),
            'sbfl_top': [{k: d[k] for k in ('line', 'score', 'failed', 'passed', 'text')} for d in ranked[:8]]}
