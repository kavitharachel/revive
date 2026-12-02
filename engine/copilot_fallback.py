"""
Deterministic Copilot over stored evidence (spec: migration-court R1.7-1.8). NO AI MODEL IS USED.

Five fixed questions, answered only from one evidence file chosen from the evidence index
(evidence/challenge-results-*.json single-card runs and evidence/casefiles/*.json). Every answer
carries the run id and file it came from; text that came from inputs or program output is returned
under `untrusted_data`, never inside `answer`. Anything the file does not cover is "not verified".
Standard library only.
"""
from __future__ import annotations

import glob
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EVIDENCE = os.path.join(ROOT, 'evidence')
LABEL = 'Deterministic answer - no AI model used'
QUESTIONS = {
    'Q1': 'Why was this release blocked?',
    'Q2': 'Which differences are approved corrections and why?',
    'Q3': 'What is the business impact of this case?',
    'Q4': 'What is still unresolved?',
    'Q5': 'How do I reproduce this?',
}
RUN_RE = re.compile(r'^[A-Za-z0-9._-]{1,120}$')
NOT_VERIFIED = 'not verified: this evidence file does not cover that question.'


class BadRequest(ValueError):
    pass


def index() -> dict[str, str]:
    out = {}
    for pat in ('challenge-results-*.json', os.path.join('casefiles', '*.json')):
        for p in sorted(glob.glob(os.path.join(EVIDENCE, pat))):
            out[os.path.splitext(os.path.basename(p))[0]] = p
    return out


def runs() -> list[dict]:
    """Run ids that can be asked about (single-run or case-file evidence, not the 27/16-card aggregates)."""
    res = []
    for rid, p in index().items():
        try:
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if _cases(d, rid):
            res.append({'run_id': rid, 'cases': len(_cases(d, rid)), 'evidence_path': _rel(p)})
    return res


def _rel(p: str) -> str:
    return os.path.relpath(p, ROOT).replace('\\', '/')


def _money(fields) -> list[dict]:
    return [{'field': x.get('field'), 'legacy': x.get('cobol', x.get('legacy')), 'port': x.get('port'),
             'port_minus_legacy': x.get('delta_port_minus_cobol', x.get('delta_port_minus_legacy'))}
            for x in (fields or [])][:8]


def _cases(doc: dict, rid: str = '') -> list[dict]:
    """Normalised cases of a single-run file or a case file. Aggregate files give []."""
    if 'cards' in doc:
        return []
    if isinstance(doc.get('cases'), list):
        return [{'verdict': c.get('verdict'), 'reason': c.get('verdict_reason'), 'money': _money(c.get('money')),
                 'rules': c.get('ledger_rules_input') or [], 'records': c.get('minimal_records') or [],
                 'approvals': [], 'proof': None} for c in doc['cases']]
    if isinstance(doc.get('input'), dict) and 'verdict' in doc:
        fin = doc.get('financial_impact') or {}
        return [{'verdict': doc.get('verdict'), 'reason': doc.get('verdict_reason'),
                 'money': _money(fin.get('fields')) if fin.get('observed') else [],
                 'rules': [r.get('rule') for r in doc.get('detected_rules', [])],
                 'records': doc['input'].get('records') or [], 'approvals': doc.get('approvals') or [],
                 'proof': (doc.get('counterfactual') or {}).get('proof')}]
    return []


def _load(run_id) -> tuple[str, dict]:
    if not isinstance(run_id, str) or not RUN_RE.match(run_id):
        raise BadRequest('run_id has an invalid form')
    idx = index()
    if run_id not in idx:
        raise BadRequest('run_id is not in the evidence index')
    with open(idx[run_id], encoding='utf-8') as f:
        return idx[run_id], json.load(f)


INTENTS = [   # (question id, keywords) - fixed keyword rules, checked in order; no model, no learning
    ('Q5', ('reproduce', 'rerun', 're-run', 'command', 'replay', 'again', 'how do i run', 'steps')),
    ('Q4', ('unresolved', 'held', 'hold', 'pending', 'unknown', 'uncertain', 'open', 'review')),
    ('Q3', ('money', 'impact', 'amount', 'cost', 'total', 'financial', 'dollar', 'business', 'loss', 'price')),
    ('Q2', ('approved', 'approve', 'correction', 'declared', 'allowed', 'accepted', 'why is it ok', 'divergence')),
    ('Q1', ('block', 'blocked', 'fail', 'defect', 'regression', 'wrong', 'broken', 'bug', 'why', 'safe', 'release')),
]


def match_question(text) -> str | None:
    """Map a typed question to one of Q1-Q5 with fixed keyword rules (deterministic, no AI)."""
    if not isinstance(text, str):
        return None
    t = ' ' + ' '.join(text.lower().split())[:300] + ' '
    if t.strip() in {q.lower() for q in QUESTIONS}:
        return t.strip().upper()
    for qid, words in INTENTS:
        if any(w in t for w in words):
            return qid
    return None


def answer(qid, run_id) -> dict:
    if qid not in QUESTIONS:
        raise BadRequest('question must be one of: ' + ', '.join(QUESTIONS))
    path, doc = _load(run_id)
    return answer_doc(qid, doc, run_id, _rel(path))


def answer_doc(qid, doc: dict, run_id: str, evidence_path: str) -> dict:
    """Answer one fixed question from one already-loaded evidence document."""
    if qid not in QUESTIONS:
        raise BadRequest('question must be one of: ' + ', '.join(QUESTIONS))
    cases = _cases(doc, run_id)
    env = {'label': LABEL, 'ai_model_used': False, 'question_id': qid, 'question': QUESTIONS[qid],
           'run_id': run_id, 'evidence_path': evidence_path, 'based_on_cases': len(cases),
           'untrusted_data': {}}
    if not cases:
        env['answer'] = NOT_VERIFIED + ' (aggregate or empty evidence file)'
        return env
    wording = f'Based on {len(cases)} stored case(s) of {run_id}; no difference found on other inputs is not claimed.'
    if qid == 'Q1':
        bad = [i + 1 for i, c in enumerate(cases) if c['verdict'] == 'PORT_DEFECT']
        if bad:
            c = cases[bad[0] - 1]
            env['answer'] = (f'Blocked: case(s) {bad} ruled PORT_DEFECT (REGRESSION): the port and the legacy program '
                             'differ and no declared behaviour reproduces the legacy output. ' + wording)
            env['untrusted_data'] = {'verdict_reason': c['reason'], 'minimal_records': c['records']}
        else:
            env['answer'] = ('Not blocked by this evidence: no case is ruled PORT_DEFECT. Verdicts: '
                             + ', '.join(sorted({str(c['verdict']) for c in cases})) + '. ' + wording)
    elif qid == 'Q2':
        appr = [i + 1 for i, c in enumerate(cases) if c['verdict'] == 'APPROVED_DIVERGENCE']
        if not appr:
            env['answer'] = 'No case is ruled APPROVED_DIVERGENCE in this evidence. ' + wording
        else:
            rules = sorted({r for i in appr for r in cases[i - 1]['rules']})
            env['answer'] = (f'Case(s) {appr} are approved corrections. Declared rules present in those inputs: '
                             f'{", ".join(rules) or "none recorded"}. An approval needs the difference to be reproduced '
                             'byte for byte by re-creating the legacy behaviour (counterfactual replay) or a declared '
                             'refusal/no-oracle rule. ' + wording)
            env['untrusted_data'] = {'approvals': [{'rule': a.get('rule'), 'title': a.get('title'),
                                                    'decision': a.get('decision')}
                                                   for i in appr for a in cases[i - 1]['approvals']]}
    elif qid == 'Q3':
        rows = [(i + 1, m) for i, c in enumerate(cases) for m in c['money']]
        if not rows:
            env['answer'] = 'not verified: no money field was compared (one side produced no complete output).'
        else:
            env['answer'] = ('Money differences read from the two real outputs of the stored case(s); this is '
                             'not an estimate for any population. ' + wording)
            env['money'] = [{'case_no': n, **m} for n, m in rows]
    elif qid == 'Q4':
        un = [i + 1 for i, c in enumerate(cases) if c['verdict'] == 'UNRESOLVED']
        env['answer'] = (f'Case(s) {un} are UNRESOLVED and held for human review, not counted as a pass. ' + wording
                         if un else 'No case in this evidence is UNRESOLVED. ' + wording)
        if un:
            env['untrusted_data'] = {'verdict_reason': cases[un[0] - 1]['reason']}
    else:
        cmd = doc.get('command') or doc.get('reproduce')
        if cmd:
            env['answer'] = 'Command recorded in the evidence file: ' + str(cmd)
        elif doc.get('input'):
            env['answer'] = ('This is a case file: rebuild it by running the stored input through the pair\'s case-file '
                             'engine (POST /api/casefile or engine.casefile.build_case_file).')
        else:
            env['answer'] = NOT_VERIFIED
    return env
