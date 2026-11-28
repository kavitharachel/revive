"""
Counterfactual audit over the seeded fuzz corpus.

  python scripts\\counterfactual_audit.py --profile valid --count 1000
  python scripts\\counterfactual_audit.py --profile adversarial --count 1000

Spec: .kiro/specs/counterfactual-replay/ requirement 4.

For each seeded case (same generator and seed as fuzz/run_fuzz.py):
  1. run the real COBOL binary once;
  2. run the port in the isolated worker; equal output -> FAITHFUL;
  3. otherwise run counterfactual replay and the forensic verdict.
Every case is accounted for. Writes evidence/counterfactual-<profile>-s<seed>-n<count>[-rN].json.
Sequential, one COBOL process at a time, memory-guarded.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.casefile import forensic_verdict, post_run_rules  # noqa: E402
from fuzz.compare import classify  # noqa: E402
from fuzz.counterfactual import replay_cases  # noqa: E402
from fuzz.explain import analyze  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import INVOICE_COB, INVOICE_EXE, INVOICE_PY, CobolOracle, cobc_version, free_mb, sha256_file  # noqa: E402
from fuzz.shadow_worker import run_variants  # noqa: E402

EV = os.path.join(ROOT, 'evidence')
CHUNK = 50


def _out_path(profile, seed, count, port='canonical'):
    tag = '' if port == 'canonical' else f'-port{port}'
    base = os.path.join(EV, f'counterfactual-{profile}-s{seed}-n{count}{tag}')
    p, n = base + '.json', 2
    while os.path.exists(p):
        p, n = f'{base}-r{n}.json', n + 1
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--count', type=int, default=1000)
    ap.add_argument('--profile', choices=['valid', 'adversarial'], default='adversarial')
    ap.add_argument('--port', default='canonical')
    ap.add_argument('--min-free-mb', type=int, default=700)
    ap.add_argument('--memory-wait', type=int, default=120)
    a = ap.parse_args(argv)

    t0 = time.time()
    stop_reason, min_free, pauses = 'completed', None, []
    cases_out, executed = [], 0
    verdicts = collections.Counter()
    proofs = collections.Counter()
    causal = collections.Counter()
    agree = collections.Counter()
    with CobolOracle() as oracle:
        for start in range(0, a.count, CHUNK):
            free = free_mb()
            min_free = free if min_free is None else min(min_free, free)
            waited = 0
            while free < a.min_free_mb and waited < a.memory_wait:
                time.sleep(5)
                waited += 5
                free = free_mb()
            if waited:
                pauses.append({'before_case': start, 'waited_s': waited, 'free_mb_after': free})
            if free < a.min_free_mb:
                stop_reason = f'memory below {a.min_free_mb} MB before case {start}'
                break
            chunk = [make_case(a.seed, i, a.profile) for i in range(start, min(start + CHUNK, a.count))]
            cobol = [oracle.run(c['records']) for c in chunk]
            port = run_variants([{'id': i, 'switches': [], 'records': c['records']} for i, c in enumerate(chunk)],
                                port=a.port, timeout=180)
            if port.get('worker_error'):
                stop_reason = port['worker_error']
                break
            todo = []
            for i, c in enumerate(chunk):
                pr = port['results'][i]
                cmp = classify(cobol[i], pr)
                executed += 1
                if cmp['verdict'] == 'MATCH':
                    verdicts['FAITHFUL'] += 1
                    proofs['NONE_NEEDED'] += 1
                    continue
                rules = [h['rule'] for h in analyze(c['records'])]
                todo.append((c, cobol[i], pr, cmp, rules))
            if todo:
                ps = replay_cases([{'records': c['records'], 'cobol': cb, 'rules': r} for c, cb, _, _, r in todo],
                                  port=a.port, timeout=180)
                for (c, cb, pr, cmp, rules), p in zip(todo, ps):
                    full = [h['rule'] for h in post_run_rules(c['records'], pr.get('lines'), cb)]
                    v, reason = forensic_verdict(cmp['verdict'], pr.get('error'), p, full)
                    verdicts[v] += 1
                    proofs[p['proof']] += 1
                    cr = p.get('causal_rules') or []
                    if p['proof'] == 'PROVEN':
                        seen = set(full) & set(cr)
                        cr = sorted(seen) if seen else cr
                        causal['+'.join(cr)] += 1
                        agree['detector_named_cause' if set(cr) <= set(full)
                              else 'cause_missed_by_detector'] += 1
                        if set(full) - set(cr) - {'D1', 'D9', 'D3'}:
                            agree['detector_named_extra_rules'] += 1
                    cases_out.append({'index': c['index'], 'tags': c['tags'], 'comparison': cmp['verdict'],
                                      'detected_rules': full, 'proof': p['proof'], 'causal_rules': cr,
                                      'causal_switches': p.get('causal_switches', []),
                                      'partial_prefix_agrees': p.get('partial_prefix_agrees'),
                                      'verdict': v, 'reason': reason,
                                      'port_error': (pr.get('error') or None) and pr['error'][:160]})
            print(f'{min(start + CHUNK, a.count)}/{a.count}  ' + '  '.join(f'{k} {n}' for k, n in sorted(verdicts.items())),
                  flush=True)

    total = sum(verdicts.values())
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rep = {
        'tool': 'scripts/counterfactual_audit.py', 'observed': True, 'utc': utc,
        'spec': '.kiro/specs/counterfactual-replay/',
        'seed': a.seed, 'profile': a.profile, 'requested': a.count, 'executed': executed, 'port': a.port,
        'stop_reason': stop_reason, 'duration_seconds': round(time.time() - t0, 1),
        'min_free_mb_seen': min_free, 'memory_pauses': pauses,
        'hashes_sha256': {'cobol/invoice.cob': sha256_file(INVOICE_COB), 'cobol/invoice.exe': sha256_file(INVOICE_EXE),
                          'python/invoice.py': sha256_file(INVOICE_PY),
                          'fuzz/legacy_switches.py': sha256_file(os.path.join(ROOT, 'fuzz', 'legacy_switches.py'))},
        'cobc': cobc_version(),
        'forensic_verdicts': dict(verdicts),
        'proof_counts': dict(proofs),
        'causal_rule_counts': dict(causal),
        'detector_agreement': dict(agree),
        'accounting': {'executed': executed, 'classified': total, 'balanced': total == executed,
                       'port_defects': verdicts.get('PORT_DEFECT', 0), 'unresolved': verdicts.get('UNRESOLVED', 0)},
        'cases': cases_out,
        'reproduce': (f'python scripts\\counterfactual_audit.py --profile {a.profile} --count {a.count} --seed {a.seed}'
                      + ('' if a.port == 'canonical' else f' --port {a.port}')),
    }
    out = _out_path(a.profile, a.seed, a.count, a.port)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(rep, f, indent=2)
    print(json.dumps({k: rep[k] for k in ('forensic_verdicts', 'proof_counts', 'causal_rule_counts',
                                          'detector_agreement', 'accounting', 'stop_reason', 'duration_seconds',
                                          'min_free_mb_seen')}, indent=1))
    print('evidence:', os.path.relpath(out, ROOT))
    return 0 if stop_reason == 'completed' else 3


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
