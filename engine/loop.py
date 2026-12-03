"""
Court -> Repair -> independent Reverify -> counterexample check -> human decision
(spec: copilot-court-repair R4.3).

This module is the orchestrator and, like engine/challenge.py, it knows which port a card holds. It
keeps that knowledge from the Repairer (which gets a temporary file path and counterexample inputs)
and from the Reverifier (which gets the candidate source, a held-out seed and the declared-correction
inputs). Identity is compared only after the reverification result is sealed (the "reveal").

Nothing is ever released: the best outcome is REPAIRED_AWAITING_HUMAN_APPROVAL. A candidate that
fails any clause is discarded (rolled back) and the sealed port stays as it was. The repository is
never written; the temporary copy is deleted.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time

from engine import court
from engine import repair as repairer
from engine import reverify as reverifier
from engine import source_runner as sr

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
SCHEMA = 'revive.repair-loop/1'
RECORDED = {'cobol-python': 'evidence/challenge-results-20261129T014856Z.json',
            'js-python': 'evidence/challenge-results-js-python-20261128T133102Z.json'}


def recorded(pair_id: str) -> dict:
    with open(os.path.join(ROOT, RECORDED[pair_id]), encoding='utf-8') as f:
        return json.load(f)


def correction_inputs(pair_id: str, limit: int = 6) -> list[list[str]]:
    """Inputs on which the SHIPPED release was ruled APPROVED_DIVERGENCE in the recorded run: the cases
    that exercise its declared corrections. A repair must keep these approved."""
    out = []
    for card in recorded(pair_id)['cards']:
        if card['port'] == 'canonical':
            out += [c['minimal_records'] for c in card['cases'] if c['verdict'] == 'APPROVED_DIVERGENCE']
    uniq = list({json.dumps(r): r for r in out}.values())
    return uniq[:limit]


AUDIT_SIZES = (11, 12, 15)   # line counts past the 10-line cap seen in JS repair card 7 (2026-12-02 audit)


def audit_inputs(inputs: list[list[str]], sizes=AUDIT_SIZES) -> list[list[str]]:
    """Long variants of known inputs: the first record (header) followed by the input's line records
    (same record type as the second record) repeated up to n lines. Used only to compare a candidate
    with the shipped release AFTER sealing; never given to the Repairer or the Reverifier."""
    out = []
    for recs in inputs:
        if len(recs) < 2:
            continue
        kind = str(recs[1])[:1]
        body = [r for r in recs[1:] if str(r)[:1] == kind]
        for n in sizes:
            out.append([recs[0]] + [body[i % len(body)] for i in range(n)])
    return list({json.dumps(r): r for r in out}.values())


def behaviour_audit(pair, candidate_source: str, inputs: list[list[str]]) -> dict:
    """Run the candidate and the SHIPPED release on the same inputs and count output differences."""
    cand = sr.load(candidate_source)
    ship = sr.load(pair.port_source('canonical'))
    diffs = []
    for recs in inputs:
        if sr.run(cand, recs) != sr.run(ship, recs):
            diffs.append({'records': recs, 'line_records': len(recs) - 1})
    return {'inputs': len(inputs), 'differences': len(diffs), 'first_difference': diffs[0] if diffs else None,
            'compared_with': 'shipped release (canonical), after sealing'}


def release_gate(r: dict) -> dict:
    """Safety class of a loop result. Nothing is ever releasable or auto-approvable here: the best
    outcome is a proposal a person reviews. Applies to new results and to recorded evidence (read-only)."""
    rv = r.get('reveal') or {}
    au = r.get('behaviour_audit')
    if r.get('status') == 'UNSAFE_PROPOSAL' or (au and au.get('differences')):
        safety = 'UNSAFE_PROPOSAL'
    elif r.get('status') != 'REPAIRED_AWAITING_HUMAN_APPROVAL':
        safety = 'NO_PROPOSAL'
    elif rv.get('exact_restore'):
        safety = 'RESTORES_KNOWN_BEHAVIOUR'
    elif au:
        safety = 'PROBE_EQUIVALENT'
    else:
        safety = 'UNAUDITED_ALTERNATIVE'
    notes = {'UNSAFE_PROPOSAL': 'behaves differently from the shipped release on audit inputs; must not be applied',
             'UNAUDITED_ALTERNATIVE': 'different code from the shipped release and no behaviour audit recorded; treat as unsafe',
             'PROBE_EQUIVALENT': 'same output as the shipped release on the audit inputs only; not a proof of equivalence',
             'RESTORES_KNOWN_BEHAVIOUR': 'identical to the shipped release apart from import lines (restores known behaviour, not a new repair)',
             'NO_PROPOSAL': 'no repair proposed'}
    return {'safety': safety, 'releasable': False, 'auto_approvable': False, 'human_review_required': True,
            'note': notes[safety]}


def public_result(r: dict, card_no: int | None = None) -> dict:
    """A loop result without the port identity (cards are numbered), for the UI."""
    out = {k: v for k, v in r.items() if k not in ('card_port', 'reveal')}
    rv = r.get('reveal') or {}
    out['reveal'] = {k: v for k, v in rv.items() if k != 'port'}
    out['release_gate'] = release_gate(r)
    if card_no is not None:
        out['card_no'] = card_no
    return out


def recorded_repairs() -> list[dict]:
    """Newest evidence/repair-loop-<pair>-<UTC>.json per pair (most cards wins), ports hidden."""
    import glob
    best: dict = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'evidence', 'repair-loop-*.json'))):
        try:
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if d.get('schema') != 'revive.repair-loop-run/1':
            continue
        key = (len(d.get('results') or []), bool(d.get('complete')), os.path.basename(p))
        if d.get('pair') not in best or key >= best[d['pair']][0]:
            best[d['pair']] = (key, p, d)
    out = []
    for pid in sorted(best):
        _, p, d = best[pid]
        out.append({'run_id': os.path.splitext(os.path.basename(p))[0], 'pair': pid,
                    'evidence_path': os.path.relpath(p, ROOT).replace('\\', '/'), 'utc': d.get('utc'),
                    'complete': d.get('complete'), 'cards_expected': d.get('cards_expected'),
                    'reverify_seed': d.get('reverify_seed'), 'reverify_seconds': d.get('reverify_seconds'),
                    'tally': d.get('tally'), 'rule': d.get('rule'),
                    'results': [public_result(r, i + 1) for i, r in enumerate(d.get('results') or [])]})
    return out


def code_lines_equal(a: str, b: str) -> bool:
    """Equal apart from import lines (catalogue builds may import extra names they do not use)."""
    strip = lambda s: [ln for ln in s.splitlines() if not ln.lstrip().startswith(('import ', 'from '))]  # noqa: E731
    return strip(a) == strip(b)


def run_card(pair, port_id: str, cases: list[dict], *, reverify_seed: int = 7, reverify_seconds: float = 60.0,
             max_reverify: int = 3, repair_kwargs: dict | None = None, on_event=None) -> dict:
    emit = on_event or (lambda e: None)
    t0 = time.time()
    rulings = [court.try_case(c, pair.id) for c in cases]
    cx = [c['minimal_records'] for c, r in zip(cases, rulings) if r['ruling'] == 'REGRESSION']
    out = {'schema': SCHEMA, 'pair': pair.id, 'court': {'rulings': [r['ruling'] for r in rulings],
                                                         'release_ruling': court.release_ruling([r['ruling'] for r in rulings]),
                                                         'counterexamples': cx},
           'human_approval_required': True}
    if not cx:
        out.update(status='NOT_A_REGRESSION', seconds=round(time.time() - t0, 1))
        return out
    tmp = tempfile.mkdtemp(prefix='revive-repair-')
    try:
        path = os.path.join(tmp, 'port_under_repair.py')
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(pair.port_source(port_id))
        emit({'type': 'repair_start', 'counterexamples': len(cx)})
        rep = repairer.repair(pair, path, cx, **(repair_kwargs or {}))
        emit({'type': 'repair_done', 'status': rep['status'], 'screened': rep['stats']['screened']})
        tried = []
        accepted = None
        for cand in rep['candidates'][:max_reverify]:
            emit({'type': 'reverify_start', 'candidate': cand['source_sha256'][:12]})
            ver = reverifier.reverify(pair.id, cand['source'], seed=reverify_seed, time_limit=reverify_seconds,
                                      corrections=correction_inputs(pair.id))
            entry = {k: v for k, v in cand.items() if k != 'source'}
            entry['reverification'] = ver
            if ver.get('status') == 'REVERIFIED':
                # clause (c), only after the reverification result is sealed
                with pair.oracle() as o:
                    vr = sr.variants_runner(pair, cand['source'])
                    cv = [sr.judge(pair, cand['source'], r, o.run(r), vr)['verdict'] for r in cx]
                entry['c_counterexample_after_seal'] = {'pass': all(v in repairer.OK_VERDICTS for v in cv),
                                                        'verdicts': cv}
                if entry['c_counterexample_after_seal']['pass']:
                    entry['decision'] = 'ACCEPTED_FOR_HUMAN_REVIEW'
                    accepted = (entry, cand['source'])
                else:
                    entry['decision'] = 'ROLLED_BACK'
            else:
                entry['decision'] = 'ROLLED_BACK' if ver.get('status') == 'REJECTED' else 'HELD'
            emit({'type': 'reverify_done', 'status': ver.get('status'), 'decision': entry['decision']})
            tried.append(entry)
            if accepted:
                break
        rep_public = {k: v for k, v in rep.items() if k != 'candidates'}
        rep_public['candidates_screened'] = len(rep['candidates'])
        out['repair'] = rep_public
        out['candidates'] = tried
        if accepted:
            out['status'] = 'REPAIRED_AWAITING_HUMAN_APPROVAL'
        elif any(t['decision'] == 'HELD' for t in tried):
            out['status'] = 'HELD_FOR_REVIEW'
        elif tried:
            out['status'] = 'REJECTED'
        else:
            out['status'] = 'NO_REPAIR_FOUND'
        # reveal: compared only now, after every result above is sealed
        canonical = pair.port_source('canonical')
        exact = bool(accepted) and code_lines_equal(accepted[1], canonical)
        out['reveal'] = {'port': port_id, 'exact_restore': exact, 'alternative_repair': bool(accepted) and not exact,
                         'note': 'compared with the shipped release after sealing; import lines are ignored'}
        if accepted and not exact:
            # an alternative repair can pass reverification and still be wrong (JS card 7 capped orders
            # at ten lines): compare its behaviour with the shipped release on long inputs
            base = cx + correction_inputs(pair.id) + [recs for _, recs in sr.golden_inputs(pair)]
            out['behaviour_audit'] = behaviour_audit(pair, accepted[1], audit_inputs(base))
            if out['behaviour_audit']['differences']:
                out['status'] = 'UNSAFE_PROPOSAL'
        out['release_gate'] = release_gate(out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out['seconds'] = round(time.time() - t0, 1)
    return out
