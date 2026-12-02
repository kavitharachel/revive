"""K6 refusal-obligation experiment: classification, summary and decision rule (no engine runs)."""
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import k6_refusal_experiment as k6  # noqa: E402
from engine import court  # noqa: E402

REG = {'kind': 'regression', 'equivalent': False}
EQV = {'kind': 'regression', 'equivalent': True}
APP = {'kind': 'approved', 'equivalent': False}


def test_classification_follows_the_protocol():
    assert k6.classify(REG, 'APPROVED_DIVERGENCE', 'BLOCK', 'APPROVE') == 'newly_caught'
    assert k6.classify(EQV, 'APPROVED_DIVERGENCE', 'BLOCK', 'APPROVE') == 'false_alarm'
    assert k6.classify(APP, 'APPROVED_DIVERGENCE', 'BLOCK', 'CLEAR') == 'false_alarm'
    assert k6.classify(REG, 'PORT_DEFECT', 'BLOCK', 'BLOCK') == 'unchanged'      # already caught
    assert k6.classify(APP, 'APPROVED_DIVERGENCE', 'APPROVE', 'APPROVE') == 'unchanged'


def test_summary_lists_each_flip_with_its_seed():
    rows = [{'port': 'A', 'seed': 1, 'class': 'newly_caught'}, {'port': 'B', 'seed': 2, 'class': 'false_alarm'},
            {'port': 'C', 'seed': 1, 'class': 'unchanged'}]
    s = k6.summarize(rows)
    assert s == {'cards_seeds': 3, 'newly_caught': ['A@seed1'], 'false_alarms': ['B@seed2'], 'unchanged': 1}


def test_the_flag_in_code_stays_a_human_decision():
    text = open(os.path.join(ROOT, 'scripts', 'k6_refusal_experiment.py'), encoding='utf-8').read()
    assert 'REFUSAL_OBLIGATION =' not in text and 'open(os.path.join(ROOT, \'engine\'' not in text


def _newest(pair):
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', f'refusal-obligation-{pair}-2*.json')))
    return json.load(open(max(files, key=lambda p: (len(json.load(open(p, encoding='utf-8'))['rows']), p)), encoding='utf-8')) if files else None


@pytest.mark.parametrize('pair', ['cobol-python', 'js-python'])
def test_recorded_experiment_is_complete_and_internally_consistent(pair):
    d = _newest(pair)
    if d is None:
        pytest.skip('experiment not run yet')
    assert d['complete'] is True and len(d['rows']) == d['cards_expected']
    assert d['seeds'] == [2026, 7, 11] and d['observed'] is True       # 11 added by the protocol addendum
    assert d['refusal_obligation_flag_in_code'] is False or d['refusal_obligation_flag_in_code'] is True
    s = k6.summarize(d['rows'])
    assert d['summary'] == s
    for r in d['rows']:
        assert len(r['rulings_off']) == len(r['rulings_on']) == r['cases']
        # the obligation can only turn a ruling into REGRESSION, never the other way
        for off, on in zip(r['rulings_off'], r['rulings_on']):
            assert on == off or on == 'REGRESSION'
        assert r['release_on'] in ('BLOCK', 'HOLD', 'APPROVE', 'CLEAR')
        assert (r['release_on'] == r['release_off']) or r['release_on'] == 'BLOCK'
        assert r['class'] == k6.classify({'kind': r['kind'], 'equivalent': r['equivalent']}, r['engine_verdict'],
                                         r['release_on'], r['release_off'])


def test_court_flag_is_only_on_when_the_summary_says_enable():
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'refusal-obligation-summary-*.json')))
    if not files:
        pytest.skip('summary not written yet')
    s = json.load(open(files[-1], encoding='utf-8'))
    assert s['decision'] in ('ENABLE', 'KEEP_DISABLED')
    if s['false_alarms'] or not s['complete']:
        assert s['decision'] == 'KEEP_DISABLED'
    if court.REFUSAL_OBLIGATION:
        assert s['decision'] == 'ENABLE'
