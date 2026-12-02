"""
Run a candidate port SOURCE (text produced locally by the repair engine, never by a request) and judge
one input with the unchanged shared engine: counterfactual replay (engine/replay.py) + verdict
(engine/verdict.py). Used by the Repairer for screening and, inside its own isolated process, by the
independent Reverifier. Neither of them imports the other.

Every call into candidate code runs under a line budget so a candidate with an endless loop fails
with BudgetExceeded instead of hanging. Standard library only.
"""
from __future__ import annotations

import hashlib
import sys
import types

from engine import replay
from engine.verdict import forensic_verdict, rule_sets

CANDIDATE_FILE = '<candidate>'
LINE_BUDGET = 2_000_000


class BudgetExceeded(RuntimeError):
    pass


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode('utf-8')).hexdigest()


def load(source: str, name: str = 'candidate'):
    """Compile and execute module-level code of a candidate. Raises on syntax / import errors."""
    mod = types.ModuleType(name)
    mod.__file__ = CANDIDATE_FILE
    code = compile(source, CANDIDATE_FILE, 'exec')
    bounded(lambda: exec(code, mod.__dict__))
    if not callable(getattr(mod, 'process', None)):
        raise TypeError('candidate has no process(records) function')
    return mod


def bounded(fn, budget: int = LINE_BUDGET):
    """Call fn() counting executed lines of candidate code; raise BudgetExceeded past `budget`."""
    left = [budget]

    def local(frame, event, arg):
        if event == 'line':
            left[0] -= 1
            if left[0] < 0:
                raise BudgetExceeded(f'more than {budget} candidate lines executed')
        return local

    def glob(frame, event, arg):
        return local if frame.f_code.co_filename == CANDIDATE_FILE else None

    old = sys.gettrace()
    sys.settrace(glob)
    try:
        return fn()
    finally:
        sys.settrace(old)


def run(mod, records) -> dict:
    try:
        return {'lines': list(bounded(lambda: mod.process(list(records)))), 'error': None}
    except Exception as e:  # noqa: BLE001 - a crash of the port is a result, not a failure of the engine
        return {'lines': None, 'error': f'{type(e).__name__}: {e}'}


def runner(pair, source: str):
    """A records -> {'lines','error'} callable for a candidate (what discovery receives)."""
    mod = load(source)
    return lambda records: run(mod, records)


def variants_runner(pair, source: str):
    """In-process equivalent of engine.shadow_worker.run_variants for a candidate source."""
    ss = pair.switches
    mods: dict = {}

    def run_variants(jobs, port='candidate', timeout=None):  # noqa: ARG001 - same signature as the worker
        shadows, results = {}, []
        for job in jobs:
            sw = ss.canonical(job.get('switches') or [])
            k = ss.key(sw)
            if k not in mods:
                src, err = ss.build_shadow(source, sw)
                mod = None
                if src is not None:
                    try:
                        mod = load(src, 'shadow_' + k.replace('+', '_'))
                    except Exception as e:  # noqa: BLE001
                        mod, err = None, f'compile: {type(e).__name__}: {e}'
                mods[k] = (mod, err, sha256_text(src) if src else None, list(sw))
            mod, err, h, swl = mods[k]
            shadows[k] = {'switches': swl, 'sha256': h, 'error': err}
            if mod is None:
                results.append({'id': job['id'], 'key': k, 'lines': None, 'error': f'SHADOW_INVALID: {err}'})
                continue
            r = run(mod, job['records'])
            results.append({'id': job['id'], 'key': k, **r})
        return {'port': port, 'port_sha256': sha256_text(source), 'shadows': shadows, 'results': results}
    return run_variants


def judge(pair, source: str, records: list[str], legacy: dict, vrunner=None) -> dict:
    """Forensic verdict of a candidate on one input, given the REAL legacy result for that input."""
    detected = pair.rules_of(records, None)
    vr = vrunner or variants_runner(pair, source)
    proof = replay.replay_cases(pair.switches, vr, [{'records': records, 'cobol': legacy, 'rules': detected}],
                                port='candidate')[0]
    port_lines = proof.pop('port_lines', None)
    port_res = {'lines': port_lines, 'error': proof.get('port_error')}
    for r in pair.rules_of(records, port_lines):
        if r not in detected:
            detected.append(r)
    cmp = pair.classify(legacy, port_res)
    verdict, reason = forensic_verdict(cmp['verdict'], port_res['error'], proof, detected,
                                       **rule_sets(pair.ledger()), legacy=pair.source_lang)
    return {'verdict': verdict, 'reason': reason, 'proof': proof.get('proof'),
            'causal_switches': proof.get('causal_switches') or [], 'detected_rules': detected,
            'port_lines': port_lines, 'port_error': port_res['error'], 'compare': cmp['verdict']}


def golden_inputs(pair, seed: int = 2026) -> list[tuple[str, list[str]]]:
    return [(idx, recs) for strategy, idx, recs, _ in pair.schedule(seed, **pair.default_plan) if strategy == 'golden']
