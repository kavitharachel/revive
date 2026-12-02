"""The five Copilot tools. Every result comes from a real evidence file or a real verification run.

Safety rules (spec: migration-court R1, R9):
  * no tool takes a path, code, a patch or a shell command; every argument is allow-listed;
  * results are an envelope: numbers/enums under "summary", raw text under "untrusted_data";
  * sealed-card identity (port id, title, kind, expected outcome) is never returned by any tool.
"""
from __future__ import annotations

import datetime as dt
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVIDENCE = os.path.join(ROOT, 'evidence')
DECK_SEED = 1202
MIN_FREE_MB = 350
RUN_TIMEOUT_S = 900
CARD_RE = re.compile(r'^(card-)?[0-9]{2}$')
SEALED_KEYS = ('port', 'title', 'kind', 'expected', 'outcome', 'reveal', 'equivalent')

_RUN_LOCK = threading.Lock()
_DECKS: dict = {}


class ToolError(Exception):
    """Invalid arguments: reported as a JSON-RPC error."""


class ToolFailure(Exception):
    """Valid request that could not run (e.g. low memory): reported as a tool result with isError."""


# ── helpers ──────────────────────────────────────────────────────────────────
def _rel(path: str) -> str:
    return os.path.relpath(path, ROOT).replace('\\', '/')


def _utc() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _registered_pairs() -> list[str]:
    from engine.pairs import pair_ids
    return pair_ids()


def _check_pair(pair) -> str:
    if not isinstance(pair, str) or pair not in _registered_pairs():
        raise ToolError('pair must be one of: ' + ', '.join(_registered_pairs()))
    return pair


def _deck(pair: str) -> dict:
    if pair not in _DECKS:
        from engine.challenge import deal
        from engine.pairs import get_pair
        _DECKS[pair] = deal(get_pair(pair), DECK_SEED)
    return _DECKS[pair]


def _card(pair: str, card_id) -> tuple[str, dict]:
    if not isinstance(card_id, str) or not CARD_RE.match(card_id):
        raise ToolError('card_id must look like "15" or "card-15"')
    cid = card_id if card_id.startswith('card-') else 'card-' + card_id
    deck = _deck(pair)
    if cid not in deck:
        raise ToolError('card_id is not in the deck')
    return cid, deck[cid]


def _seed(seed) -> int:
    if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2147483647:
        raise ToolError('seed must be an integer from 0 to 2147483647')
    return seed


def code_fingerprint() -> str:
    """sha256 over the code that produces a verdict (engine, pairs, legacy source, port, scripts)."""
    pats = ['engine/*.py', 'pairs/**/*.py', 'pairs/**/*.js', 'python/invoice.py', 'cobol/invoice.cob',
            'fuzz/*.py', 'scripts/challenge_all.py']
    files = sorted({p for pat in pats for p in glob.glob(os.path.join(ROOT, pat), recursive=True)
                    if '__pycache__' not in p})
    h = hashlib.sha256()
    for p in files:
        with open(p, 'rb') as f:
            h.update(_rel(p).encode() + b'\0' + hashlib.sha256(f.read()).digest())
    return h.hexdigest()


def _index() -> dict[str, str]:
    """run_id (file stem) -> absolute path, built ONLY from the two evidence families."""
    out = {}
    for pat in ('challenge-results-*.json', os.path.join('casefiles', '*.json')):
        for p in sorted(glob.glob(os.path.join(EVIDENCE, pat))):
            out[os.path.splitext(os.path.basename(p))[0]] = p
    return out


def _load(run_id) -> tuple[str, str, dict]:
    if not isinstance(run_id, str) or not re.match(r'^[A-Za-z0-9._-]{1,120}$', run_id):
        raise ToolError('run_id has an invalid form')
    idx = _index()
    if run_id not in idx:
        raise ToolError('run_id is not in the evidence index')
    path = idx[run_id]
    with open(path, encoding='utf-8') as f:
        return run_id, path, json.load(f)


def _strip_sealed(d):
    """Remove sealed identity from a run row / evidence document.

    Only row-level keys are removed. Case contents are kept as they are: a money row has its own
    "port" field (the port's amount), which is evidence, not identity."""
    if not isinstance(d, dict):
        return d
    out = {k: v for k, v in d.items() if k not in SEALED_KEYS}
    if isinstance(out.get('cards'), list):
        out['cards'] = [_strip_sealed(c) for c in out['cards']]
    return out


def _envelope(run_id, path, doc, summary, untrusted=None) -> dict:
    return {'run_id': run_id, 'evidence_path': _rel(path),
            'code_fingerprint': doc.get('code_fingerprint') or doc.get('fingerprint_sha256'),
            'generated_at': doc.get('generated_at') or doc.get('utc') or doc.get('finished_utc'),
            'summary': summary, 'untrusted_data': untrusted if untrusted is not None else {}}


def _case_summary(c: dict) -> dict:
    return {'verdict': c.get('verdict'), 'strategy': c.get('strategy'), 'found_at_case': c.get('found_at_case'),
            'ledger_rules_input': c.get('ledger_rules_input'), 'money': c.get('money')}


def _doc_summary(doc: dict) -> dict:
    if isinstance(doc.get('cases'), list) and 'verdict' in doc and 'cards' not in doc:
        cases = doc['cases']
        return {'verdict': doc.get('verdict'), 'golden_all_pass': doc.get('golden_all_pass'),
                'cases_run': doc.get('cases_run'), 'discrepancies_found': doc.get('discrepancies_found'),
                'stop_reason': doc.get('stop_reason'), 'case_count': len(cases),
                'case_verdicts': [c.get('verdict') for c in cases]}
    if 'cards' in doc:
        return {'seed': doc.get('seed'), 'pair': doc.get('pair'), 'complete': doc.get('complete'),
                'cards_recorded': doc.get('cards_recorded'), 'tally': doc.get('tally')}
    return {'verdict': doc.get('verdict'), 'verdict_reason': doc.get('verdict_reason')}


# ── the five tools ───────────────────────────────────────────────────────────
def list_pairs() -> dict:
    from engine.pairs import get_pair
    pairs = []
    for pid in _registered_pairs():
        p = get_pair(pid)
        pairs.append({'id': pid, 'source_lang': p.source_lang, 'target_lang': p.target_lang})
    return {'run_id': None, 'evidence_path': None, 'code_fingerprint': code_fingerprint(), 'generated_at': _utc(),
            'summary': {'pairs': pairs}, 'untrusted_data': {}}


def list_cards(pair) -> dict:
    pair = _check_pair(pair)
    ids = sorted(_deck(pair))
    return {'run_id': None, 'evidence_path': None, 'code_fingerprint': code_fingerprint(), 'generated_at': _utc(),
            'summary': {'pair': pair, 'deck_seed': DECK_SEED, 'card_ids': ids, 'count': len(ids)},
            'untrusted_data': {}}


def get_evidence(run_id) -> dict:
    run_id, path, doc = _load(run_id)
    doc = _strip_sealed(doc)
    untrusted = {'cases': [{'minimal_records': c.get('minimal_records'), 'verdict_reason': c.get('verdict_reason')}
                           for c in doc.get('cases', [])[:20]]} if isinstance(doc.get('cases'), list) else {}
    return _envelope(run_id, path, doc, _doc_summary(doc), untrusted)


def get_case(run_id, case_no) -> dict:
    if isinstance(case_no, bool) or not isinstance(case_no, int) or not 1 <= case_no <= 10000:
        raise ToolError('case_no must be an integer from 1 to 10000')
    run_id, path, doc = _load(run_id)
    cases = doc.get('cases')
    if not isinstance(cases, list):
        raise ToolError('this evidence file has no case list')
    if 'cards' in doc:
        raise ToolError('aggregate evidence file: use the run_id returned by run_card')
    if case_no > len(cases):
        raise ToolError(f'case_no out of range (this run has {len(cases)} cases)')
    c = _strip_sealed(cases[case_no - 1])
    summary = _case_summary(c)
    summary['case_no'] = case_no
    return _envelope(run_id, path, doc, summary,
                     {'minimal_records': c.get('minimal_records'), 'verdict_reason': c.get('verdict_reason'),
                      'shrink': c.get('shrink')})


def run_card(pair, card_id, seed) -> dict:
    pair = _check_pair(pair)
    cid, card = _card(pair, card_id)
    seed = _seed(seed)
    from fuzz.cobol_platform import free_mb
    port = card['port']
    with _RUN_LOCK:
        fm = free_mb()
        if fm and 0 < fm < MIN_FREE_MB:
            raise ToolFailure(f'refused: only {fm} MB free memory (< {MIN_FREE_MB} MB)')
        stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        run_id = f'challenge-results-mcp-{stamp}-{cid}-s{seed}-{pair}'
        os.makedirs(EVIDENCE, exist_ok=True)
        tmp = os.path.join(EVIDENCE, run_id + '.tmp')
        cmd = [sys.executable, '-E', '-s', os.path.join(ROOT, 'scripts', 'challenge_all.py'),
               '--card', port, '--out', tmp, '--seed', str(seed), '--pair', pair]
        try:
            p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=RUN_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise ToolFailure(f'verification run exceeded {RUN_TIMEOUT_S} s and was stopped')
        if p.returncode != 0 or not os.path.exists(tmp):
            raise ToolFailure(f'verification run failed (exit {p.returncode}): ' + (p.stderr or '')[-400:])
        with open(tmp, encoding='utf-8') as f:
            row = json.load(f)
        os.remove(tmp)
        doc = {'tool': 'revive_mcp.run_card', 'observed': True, 'generated_at': _utc(), 'pair': pair,
               'card_id': cid, 'seed': seed, 'deck_seed': DECK_SEED, 'code_fingerprint': code_fingerprint(),
               'command': 'python scripts/challenge_all.py --card <sealed build> --seed %d --pair %s' % (seed, pair),
               # sealed identity is kept in the file for the human reviewer; no tool ever returns it
               'reveal': {k: row.get(k) for k in ('port', 'title', 'kind', 'expected', 'outcome', 'equivalent')}}
        doc.update({k: v for k, v in row.items() if k not in ('port', 'title', 'kind', 'expected', 'outcome', 'equivalent')})
        path = os.path.join(EVIDENCE, run_id + '.json')
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(doc, f, indent=2)
        os.replace(path + '.tmp', path)
    clean = _strip_sealed(doc)
    return _envelope(run_id, path, doc, _doc_summary(clean),
                     {'cases': [{'minimal_records': c.get('minimal_records'),
                                 'verdict_reason': c.get('verdict_reason')} for c in clean.get('cases', [])[:20]]})


TOOLS = {
    'list_pairs': {'fn': list_pairs, 'props': {}, 'required': [],
                   'description': 'List the registered migration pairs.'},
    'list_cards': {'fn': list_cards, 'props': {'pair': {'type': 'string'}}, 'required': ['pair'],
                   'description': 'List the sealed card ids of the deck (ids only, no identity).'},
    'get_evidence': {'fn': get_evidence, 'props': {'run_id': {'type': 'string'}}, 'required': ['run_id'],
                     'description': 'Read one stored evidence file by run_id (an id from the evidence index).'},
    'run_card': {'fn': run_card, 'props': {'pair': {'type': 'string'}, 'card_id': {'type': 'string'},
                                           'seed': {'type': 'integer'}},
                 'required': ['pair', 'card_id', 'seed'],
                 'description': 'Verify ONE sealed card by really running the legacy program and the port. '
                                'Writes a new evidence file and returns its run_id. Needs about 350 MB free memory.'},
    'get_case': {'fn': get_case, 'props': {'run_id': {'type': 'string'}, 'case_no': {'type': 'integer'}},
                 'required': ['run_id', 'case_no'],
                 'description': 'Read one discrepancy case (verdict, money deltas, minimal records) from a run.'},
}


def call(name: str, arguments) -> dict:
    if name not in TOOLS:
        raise ToolError('unknown tool')
    if not isinstance(arguments, dict):
        raise ToolError('arguments must be an object')
    spec = TOOLS[name]
    extra = set(arguments) - set(spec['props'])
    if extra:
        raise ToolError('unexpected arguments: ' + ', '.join(sorted(map(str, extra))))
    missing = [k for k in spec['required'] if k not in arguments]
    if missing:
        raise ToolError('missing arguments: ' + ', '.join(missing))
    return spec['fn'](**arguments)
