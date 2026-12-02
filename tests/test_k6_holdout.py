"""K6 hold-out catalogue: validity, novelty, freeze, and consistency of the recorded run (no engine runs)."""
import glob
import hashlib
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from mutations import catalog, holdout  # noqa: E402
from pairs.js_pricing import mutants as js_mutants  # noqa: E402

PROTOCOL = os.path.join(ROOT, 'docs', 'reviews', 'K6-holdout-protocol.md')
COBOL_SRC = open(os.path.join(ROOT, 'python', 'invoice.py'), encoding='utf-8').read()
JS_SRC = open(os.path.join(ROOT, 'pairs', 'js_pricing', 'python', 'pricing.py'), encoding='utf-8').read()


def test_at_least_ten_holdout_mutants_five_per_pair():
    assert len(holdout.HOLDOUT) >= 5 and len(holdout.HOLDOUT_JS) >= 5
    assert len(holdout.HOLDOUT) + len(holdout.HOLDOUT_JS) >= 10


@pytest.mark.parametrize('m', holdout.HOLDOUT, ids=lambda m: m['id'])
def test_cobol_holdout_patch_applies_once_and_compiles(m):
    out, err = holdout.apply(COBOL_SRC, m)
    assert err is None and out != COBOL_SRC
    compile(out, m['id'], 'exec')


@pytest.mark.parametrize('m', holdout.HOLDOUT_JS, ids=lambda m: m['id'])
def test_js_holdout_patch_applies_once_and_compiles(m):
    out, err = holdout.apply(JS_SRC, m)
    assert err is None and out != JS_SRC
    compile(out, m['id'], 'exec')


def test_holdout_is_new_relative_to_the_dealt_catalogues():
    old_c = {tuple(p) for m in catalog.MUTANTS for p in m['patches']}
    old_j = {tuple(p) for m in js_mutants.MUTANTS for p in m['patches']}
    assert not any(tuple(p) in old_c for m in holdout.HOLDOUT for p in m['patches'])
    assert not any(tuple(p) in old_j for m in holdout.HOLDOUT_JS for p in m['patches'])
    ids = {m['id'] for m in catalog.MUTANTS} | {m['id'] for m in js_mutants.MUTANTS}
    assert not ids & ({m['id'] for m in holdout.HOLDOUT} | {m['id'] for m in holdout.HOLDOUT_JS})
    assert len({m['id'] for m in holdout.HOLDOUT + holdout.HOLDOUT_JS}) == len(holdout.HOLDOUT + holdout.HOLDOUT_JS)


def test_decks_are_unchanged():
    from engine.challenge import card_table
    from engine.pairs import get_pair
    assert len(card_table(get_pair('cobol-python'))) == 27
    assert len(card_table(get_pair('js-python'))) == 16
    assert len(catalog.MUTANTS) == 21 and len(js_mutants.MUTANTS) == 12


def test_catalogue_is_frozen_by_the_protocol_hash():
    assert os.path.exists(PROTOCOL), 'protocol not written'
    text = open(PROTOCOL, encoding='utf-8').read()
    m = re.search(r'SHA-256 of mutations/holdout\.py: `([0-9a-f]{64})`', text)
    assert m, 'protocol must record the catalogue hash'
    now = hashlib.sha256(open(os.path.join(ROOT, 'mutations', 'holdout.py'), 'rb').read()).hexdigest()
    assert m.group(1) == now, 'the hold-out catalogue changed after it was frozen'


def test_no_deal_or_runner_reads_the_holdout_module():
    for rel in ('engine', 'fuzz', 'pairs', 'server.py', 'scripts/challenge_all.py'):
        p = os.path.join(ROOT, rel)
        files = [p] if os.path.isfile(p) else [os.path.join(d, f) for d, _, fs in os.walk(p) for f in fs if f.endswith('.py')]
        for f in files:
            assert 'holdout' not in open(f, encoding='utf-8').read().lower(), f


def _latest(pair):
    files = glob.glob(os.path.join(ROOT, 'evidence', f'k6-holdout-{pair}-2*.json'))
    return json.load(open(max(files, key=lambda p: (len(json.load(open(p, encoding='utf-8'))['rows']), p)), encoding='utf-8')) if files else None


@pytest.mark.parametrize('pair', ['cobol-python', 'js-python'])
def test_recorded_holdout_run_is_complete_and_uses_the_frozen_catalogue(pair):
    d = _latest(pair)
    if d is None:
        pytest.skip('hold-out experiment not run yet')
    assert d['complete'] is True and len(d['rows']) == d['expected_rows']
    assert d['catalogue_sha256'] == hashlib.sha256(open(os.path.join(ROOT, 'mutations', 'holdout.py'), 'rb').read()).hexdigest()
    assert d['refusal_obligation_flag_in_code'] is False
    for r in d['rows']:
        assert r['status'] in ('RUN', 'INVALID')
        if r['status'] == 'RUN':
            assert (r['release_on'] == r['release_off']) or r['release_on'] == 'BLOCK'      # the rule can only add blocks
            assert r['caught_on'] >= r['caught_off']


def test_flag_stays_off_unless_the_holdout_summary_says_enable():
    from engine import court
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'k6-holdout-summary-*.json')))
    if not files:
        pytest.skip('summary not written yet')
    s = json.load(open(files[-1], encoding='utf-8'))
    if court.REFUSAL_OBLIGATION:
        assert s['decision'] == 'ENABLE' and s['complete'] and s['gained_by_rule'] and not s['control_false_alarms'] \
            and s['earlier_k6_false_alarms'] == []
