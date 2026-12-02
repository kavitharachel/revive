"""
Independent reverification of a repair candidate (spec: copilot-court-repair R4.1-4.2).

Runs in a SEPARATE `python -I` process with a reduced environment. The job contains the candidate
source, the pair id, a HELD-OUT search seed and the inputs that exercise the declared corrections of
the shipped release. It does NOT contain the counterexample, the SBFL ranking, the repair operator,
the card or the mutant: this module imports nothing from engine/repair.py, engine/sbfl.py,
engine/repair_ops.py, mutations/ or the card table (tests/test_repair.py checks the imports).

Clauses (all must hold for REVERIFIED):
  (a) every golden scenario reproduces the legacy golden output exactly;
  (b) a fresh blind search (engine/discover.py, held-out seed) finds no case the forensic engine
      rules PORT_DEFECT; an UNRESOLVED case makes the result HELD, never a pass;
  (d) every declared-correction input is still ruled APPROVED_DIVERGENCE (a repair must not undo a
      declared correction by copying the legacy defect back);
  (e) the candidate compiles and exposes process(records).
Clause (c), the original counterexample, is checked by engine/loop.py only AFTER this result is sealed.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCHEMA = 'revive.reverify/1'


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def _work(job: dict) -> dict:
    from engine import source_runner as sr
    from engine.discover import discover
    from engine.pairs import get_pair
    t0 = time.time()
    pair = get_pair(job['pair'])
    source = job['source']
    clauses = {}
    try:
        mod = sr.load(source)
        clauses['e_interface'] = {'pass': True}
    except Exception as e:  # noqa: BLE001
        clauses['e_interface'] = {'pass': False, 'detail': f'{type(e).__name__}: {e}'[:300]}
        return _result(job, clauses, 'REJECTED', t0)
    gold = {idx: sr.run(mod, recs)['lines'] == pair.golden(idx) for idx, recs in sr.golden_inputs(pair, job['seed'])}
    clauses['a_golden'] = {'pass': bool(gold) and all(gold.values()), 'scenarios': gold}
    run_port = lambda records: sr.run(mod, records)  # noqa: E731
    disc = discover(run_port, pair, seed=job['seed'], time_limit=float(job['time_limit']), plan=pair.default_plan)
    verdicts = []
    with pair.oracle() as oracle:
        vr = sr.variants_runner(pair, source)
        for d in disc['forwarded']:
            j = sr.judge(pair, source, d['minimal'], oracle.run(d['minimal']), vr)
            verdicts.append({'verdict': j['verdict'], 'minimal_records': d['minimal'], 'strategy': d['strategy']})
        corr = []
        for recs in job.get('corrections') or []:
            j = sr.judge(pair, source, recs, oracle.run(recs), vr)
            corr.append({'verdict': j['verdict'], 'proof': j['proof'], 'causal_switches': j['causal_switches']})
    found = [v['verdict'] for v in verdicts]
    clauses['b_blind_search'] = {'pass': 'PORT_DEFECT' not in found and 'UNRESOLVED' not in found,
                                 'seed': job['seed'], 'cases_run': disc['cases_run'],
                                 'legacy_runs': disc['cobol_runs'], 'discrepancies_found': disc['discrepancies_found'],
                                 'verdicts': verdicts, 'stop_reason': disc['stop_reason']}
    clauses['d_corrections_preserved'] = {'pass': all(c['verdict'] == 'APPROVED_DIVERGENCE' for c in corr),
                                          'inputs': len(corr), 'verdicts': corr}
    if not all(c['pass'] for c in clauses.values()):
        status = 'HELD' if (clauses['a_golden']['pass'] and clauses['d_corrections_preserved']['pass']
                            and 'PORT_DEFECT' not in found) else 'REJECTED'
    else:
        status = 'REVERIFIED'
    return _result(job, clauses, status, t0)


def _result(job, clauses, status, t0) -> dict:
    from engine.source_runner import sha256_text
    body = {'schema': SCHEMA, 'pair': job['pair'], 'candidate_sha256': sha256_text(job['source']),
            'seed': job['seed'], 'status': status, 'clauses': clauses,
            'independence': 'separate python -I process; no counterexample, suspects, operator, card or mutant given'}
    body['sealed_sha256'] = _sha(body)
    body['seconds'] = round(time.time() - t0, 1)
    return body


def reverify(pair_id: str, source: str, *, seed: int = 7, time_limit: float = 60.0,
             corrections: list[list[str]] | None = None, timeout: float | None = None) -> dict:
    """Parent side. Never raises on worker failure: a failed worker is a REJECTED result."""
    job = {'pair': pair_id, 'source': source, 'seed': int(seed), 'time_limit': float(time_limit),
           'corrections': corrections or []}
    env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'PATH', 'TEMP', 'TMP')}
    env.update(PYTHONIOENCODING='utf-8', PYTHONDONTWRITEBYTECODE='1')
    try:
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'engine', 'reverify.py')],
                           input=json.dumps(job), capture_output=True, text=True, encoding='utf-8', cwd=ROOT,
                           env=env, timeout=timeout or (time_limit * 4 + 180))
        if r.returncode != 0:
            raise RuntimeError(f'worker exit {r.returncode}: {r.stderr.strip()[-400:]}')
        return json.loads(r.stdout)
    except (subprocess.TimeoutExpired, RuntimeError, ValueError) as e:
        return {'schema': SCHEMA, 'pair': pair_id, 'status': 'REJECTED', 'seed': seed,
                'clauses': {'worker': {'pass': False, 'detail': f'{type(e).__name__}: {str(e)[:300]}'}}}


def main() -> int:
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    job = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    out = _work(job)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
