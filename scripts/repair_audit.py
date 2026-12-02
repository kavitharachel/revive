"""
Independent audit of the recorded repair proposals (evidence/repair-loop-*.json).

For every card with a proposed repair it
  1. rebuilds the candidate: the sealed port source + the one recorded edit (op, line, old, new) and checks that the result
     hashes to the recorded candidate hash (so the recorded proposal is exactly that edit and nothing else);
  2. recomputes whether the candidate is IDENTICAL to the shipped port (import lines ignored) or a NOVEL proposal, and compares
     with the recorded `exact_restore` / `alternative_repair` flags;
  3. re-runs the independent reverifier with a NEW held-out seed (default 13; the recorded runs used 7);
  4. for novel proposals, stores the unified diff against the shipped port.

Cards are numbered; port ids are never written. Writes evidence/repair-audit-<UTC>.json. Standard library only.

  python scripts\\repair_audit.py [--seed 13] [--seconds 30] [--pair cobol-python]
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import glob
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import loop, repair_ops, reverify  # noqa: E402
from engine import source_runner as sr  # noqa: E402
from engine.pairs import get_pair  # noqa: E402
from fuzz.cobol_platform import free_mb  # noqa: E402


def newest(pair_id: str) -> str:
    files = glob.glob(os.path.join(ROOT, 'evidence', f'repair-loop-{pair_id}-2*.json'))
    return max(files, key=lambda p: (len(json.load(open(p, encoding='utf-8'))['results']), p))


def probe_inputs(pair_id: str, pair) -> list[list[str]]:
    """Inputs on which a proposal is compared with the shipped port (no legacy program needed): the pair's seeded search
    schedule plus, for the JavaScript pair, orders with 12 lines (the schedule rarely makes orders that long)."""
    out = [list(recs) for n, (_s, _i, recs, _w) in zip(range(500), pair.schedule(99, **pair.default_plan))]
    if pair_id == 'js-python':
        prices = ['1.00'] * 11 + ['99.00']
        out.append(['O,1,C,0,0'] + [f'L,S,1,{p}' for p in prices])
        out.append(['O,1,C,0,0'] + [f'L,S,1,{p}' for p in reversed(prices)])
        out.append(['O,1,C,0,0', 'O,2,D,0,0'])
        out.append(['O,1,C,0,0', 'L,S,1,5.00', 'O,2,D,0,0'])
    return out


def behaviour_vs_shipped(pair_id, pair, shipped_src: str, cand_src: str) -> dict:
    a, b = sr.load(shipped_src), sr.load(cand_src, 'cand')
    probes = probe_inputs(pair_id, pair)
    diff = []
    for recs in probes:
        ra, rb = sr.run(a, recs), sr.run(b, recs)
        if (ra['lines'], ra['error']) != (rb['lines'], rb['error']):
            diff.append(recs)
    return {'probe_inputs': len(probes), 'inputs_where_output_differs': len(diff),
            'first_differing_input': diff[0] if diff else None}


def audit_pair(pair_id: str, seed: int, seconds: float, min_free: int) -> dict:
    path = newest(pair_id)
    doc = json.load(open(path, encoding='utf-8'))
    pair = get_pair(pair_id)
    canonical = pair.port_source('canonical')
    corrections = loop.correction_inputs(pair_id)
    rows = []
    for no, res in enumerate(doc['results'], 1):
        if res['status'] != 'REPAIRED_AWAITING_HUMAN_APPROVAL':
            continue
        for _ in range(60):        # wait up to 5 minutes for memory, then stop (never run below the limit)
            fm = free_mb()
            if not (fm and 0 < fm < min_free):
                break
            time.sleep(5)
        else:
            raise SystemExit(f'stopped: only {fm} MB free')
        acc = next(c for c in res['candidates'] if c.get('decision') == 'ACCEPTED_FOR_HUMAN_REVIEW')
        src = pair.port_source(res['reveal']['port'])
        rebuilt = next((c for c in repair_ops.candidates(src, [acc['line']])
                        if (c['op'], c['old'], c['new']) == (acc['op'], acc['old'], acc['new'])
                        and sr.sha256_text(c['source']) == acc['source_sha256']), None)
        row = {'card_no': no, 'op': acc['op'], 'line': acc['line'], 'old': acc['old'], 'new': acc['new'],
               'sbfl_rank': acc.get('sbfl_rank'), 'candidate_sha256': acc['source_sha256'],
               'rebuilt_from_sealed_port_plus_one_edit': rebuilt is not None,
               'recorded_exact_restore': bool((res.get('reveal') or {}).get('exact_restore')),
               'recorded_alternative': bool((res.get('reveal') or {}).get('alternative_repair'))}
        if rebuilt is None:
            row['classification'] = 'NOT_REPRODUCIBLE'
            rows.append(row)
            continue
        ident = loop.code_lines_equal(rebuilt['source'], canonical)
        row['identical_to_shipped_port'] = ident
        row['classification'] = 'IDENTICAL_TO_SHIPPED' if ident else 'NOVEL_PROPOSAL'   # refined below
        row['agrees_with_recorded_flag'] = ident == row['recorded_exact_restore'] and (not ident) == row['recorded_alternative']
        if not ident:
            row['behaviour_vs_shipped_port'] = behaviour_vs_shipped(pair_id, pair, canonical, rebuilt['source'])
            row['classification'] = ('EQUIVALENT_VARIANT' if row['behaviour_vs_shipped_port']['inputs_where_output_differs'] == 0
                                     else 'BEHAVIOUR_DIFFERS')
            row['diff_vs_shipped_port'] = ''.join(difflib.unified_diff(
                canonical.splitlines(keepends=True), rebuilt['source'].splitlines(keepends=True),
                'shipped port', 'repair proposal', n=1))
        ver = reverify.reverify(pair_id, rebuilt['source'], seed=seed, time_limit=seconds, corrections=corrections)
        row['reverification_new_seed'] = {'seed': seed, 'status': ver.get('status'),
                                          'clauses': {k: v.get('pass') for k, v in (ver.get('clauses') or {}).items()},
                                          'cases_run': (ver.get('clauses') or {}).get('b_blind_search', {}).get('cases_run'),
                                          'sealed_sha256': ver.get('sealed_sha256')}
        rows.append(row)
        print(f"[{pair_id}] card {no:2} {row['classification']:22} reverify(seed {seed})={ver.get('status')}", flush=True)
    n = lambda k: sum(1 for r in rows if r['classification'] == k)  # noqa: E731
    return {'pair': pair_id, 'recorded_run': os.path.relpath(path, ROOT).replace('\\', '/'), 'proposals': len(rows),
            'identical_to_shipped': n('IDENTICAL_TO_SHIPPED'), 'equivalent_variant': n('EQUIVALENT_VARIANT'),
            'behaviour_differs': n('BEHAVIOUR_DIFFERS'), 'not_reproducible': n('NOT_REPRODUCIBLE'),
            'reverified_on_new_seed': sum(1 for r in rows if (r.get('reverification_new_seed') or {}).get('status') == 'REVERIFIED'),
            'flags_agree': all(r.get('agrees_with_recorded_flag', False) for r in rows), 'rows': rows}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--pair', choices=['cobol-python', 'js-python', 'both'], default='both')
    ap.add_argument('--seed', type=int, default=13)
    ap.add_argument('--seconds', type=float, default=30.0)
    ap.add_argument('--min-free-mb', type=int, default=400)
    a = ap.parse_args(argv)
    pairs = ['cobol-python', 'js-python'] if a.pair == 'both' else [a.pair]
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = {'schema': 'revive.repair-audit/1', 'tool': 'scripts/repair_audit.py', 'observed': True, 'utc': utc,
           'reverify_seed': a.seed, 'reverify_seconds': a.seconds,
           'note': 'A proposal is evidence-backed when it is the recorded single edit applied to the sealed port, it passed the '
                   'independent reverifier on a seed the repairer never saw, and a person approves it. Nothing is released.',
           'pairs': [audit_pair(p, a.seed, a.seconds, a.min_free_mb) for p in pairs]}
    path = os.path.join(ROOT, 'evidence', f'repair-audit-{utc}.json')
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)
    print(json.dumps([{k: v for k, v in p.items() if k != 'rows'} for p in out['pairs']], indent=1))
    print('evidence:', os.path.relpath(path, ROOT).replace('\\', '/'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
