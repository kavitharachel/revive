"""Read-only assurance extensions (2026-12-03):
1. verification.golden / golden_all_pass / legacy_runs / by_strategy / minimisation are copied from the stored run;
2. frozen_experiment_report.results() reads the frozen K6 hold-out evidence and recomputes every count and rate from its rows.
Expected values are read from the evidence files themselves or built in a temporary folder, never typed in.
Nothing here writes into evidence/ (checked by hashing).
"""
import glob
import hashlib
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from engine import assurance  # noqa: E402
import frozen_experiment_report  # noqa: E402  (project-level; the engine must not import or mention the hold-out)

NATIVE = 'challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python'
NATIVE_PATH = os.path.join(ROOT, 'evidence', NATIVE + '.json')


def _sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


# ── 1. golden, minimisation and oracle counts from the stored card 15 run ─────
@pytest.mark.skipif(not os.path.isfile(NATIVE_PATH), reason='native card 15 evidence not in this clone')
def test_card15_report_copies_golden_minimisation_and_oracle_runs_from_the_file():
    with open(NATIVE_PATH, encoding='utf-8') as f:
        doc = json.load(f)
    before = _sha(NATIVE_PATH)
    v = assurance.build(NATIVE)['verification']
    assert v['golden'] == doc['golden']
    assert v['golden_all_pass'] == doc['golden_all_pass']
    assert v['legacy_runs'] == doc['cobol_runs']
    assert v['by_strategy'] == doc['by_strategy']
    want = [{'ref': f'case {j}', **{k: c['shrink'][k] for k in ('from_records', 'to_records', 'oracle_runs')}}
            for j, c in enumerate(doc['cases'], 1) if c.get('shrink')]
    assert v['minimisation'] == want and want
    assert _sha(NATIVE_PATH) == before


@pytest.mark.skipif(not os.path.isfile(NATIVE_PATH), reason='native card 15 evidence not in this clone')
def test_card15_report_still_hides_the_sealed_identity():
    with open(NATIVE_PATH, encoding='utf-8') as f:
        doc = json.load(f)
    text = json.dumps(assurance.build(NATIVE))
    assert doc['reveal']['title'] not in text
    assert '"reveal"' not in text


def test_report_hash_is_stable_with_the_new_fields():
    if not os.path.isfile(NATIVE_PATH):
        pytest.skip('native card 15 evidence not in this clone')
    assert assurance.build(NATIVE)['report_sha256'] == assurance.build(NATIVE)['report_sha256']


def test_aggregate_run_has_no_minimisation_rows():
    path = os.path.join(ROOT, 'evidence', 'challenge-results-20261129T014856Z.json')
    if not os.path.isfile(path):
        pytest.skip('aggregate run not in this clone')
    v = assurance.build('challenge-results-20261129T014856Z')['verification']
    assert v['minimisation'] == []


# ── 2. K6 hold-out results ────────────────────────────────────────────────────
def _row(i, kind, seed, off, on, golden=True, status='RUN'):
    return {'id': i, 'kind': kind, 'seed': seed, 'status': status, 'caught_off': off, 'caught_on': on,
            'release_off': 'BLOCK' if off else 'CLEAR', 'release_on': 'BLOCK' if on else 'CLEAR', 'golden_all_pass': golden}


@pytest.fixture()
def fake_repo(tmp_path):
    ev = tmp_path / 'evidence'
    ev.mkdir()
    (tmp_path / 'mutations').mkdir()
    cat = b'HOLDOUT = []\n'
    (tmp_path / 'mutations' / 'holdout.py').write_bytes(cat)
    sha = hashlib.sha256(cat).hexdigest()
    a = {'complete': True, 'seeds': [1, 2], 'time_limit_seconds': 5, 'catalogue_sha256': sha,
         'rows': [_row('canonical', 'control', 1, False, False), _row('canonical', 'control', 2, False, True),
                  _row('HC1', 'holdout', 1, True, True), _row('HC1', 'holdout', 2, False, True, golden=False),
                  _row('HC2', 'holdout', 1, True, True), _row('HC3', 'invalid', 1, False, False, status='INVALID')]}
    b = {'complete': False, 'seeds': [1], 'time_limit_seconds': 5, 'catalogue_sha256': sha,
         'rows': [_row('HJ1', 'holdout', 1, False, False)]}
    (ev / 'k6-holdout-cobol-python-20260101T000000Z.json').write_text(json.dumps(a), encoding='utf-8')
    (ev / 'k6-holdout-js-python-20260101T000000Z.json').write_text(json.dumps(b), encoding='utf-8')
    summ = {'complete': False, 'catalogue_sha256': sha, 'decision': 'KEEP_DISABLED', 'reason': 'experiment incomplete',
            'rule': 'r', 'files': {'cobol-python': 'evidence/k6-holdout-cobol-python-20260101T000000Z.json',
                                   'js-python': 'evidence/k6-holdout-js-python-20260101T000000Z.json'}}
    (ev / 'k6-holdout-summary-20260101T000001Z.json').write_text(json.dumps(summ), encoding='utf-8')
    return tmp_path


def test_holdout_counts_and_rates_are_recomputed_from_rows(fake_repo):
    h = frozen_experiment_report.results(str(fake_repo / 'evidence'))
    assert h['status'] == 'recorded' and h['kind'] == 'HELD_OUT'
    cp = next(p for p in h['pairs'] if p['pair'] == 'cobol-python')
    assert (cp['runs'], cp['mutants'], cp['invalid_runs']) == (3, 2, 1)
    assert (cp['caught_without_rule'], cp['caught_with_rule']) == (2, 3)
    assert cp['detection_rate_percent_without_rule'] == '66.7' and cp['detection_rate_percent_with_rule'] == '100.0'
    assert cp['golden_tests_would_ship'] == 2
    assert (cp['control_runs'], cp['control_false_alarms_with_rule'], cp['control_false_alarms_without_rule']) == (2, 1, 0)
    assert cp['seeds'] == [1, 2] and cp['evidence_path'] == 'evidence/k6-holdout-cobol-python-20260101T000000Z.json'
    js = next(p for p in h['pairs'] if p['pair'] == 'js-python')
    assert js['complete'] is False and js['detection_rate_percent_without_rule'] == '0.0'
    assert h['total']['runs'] == 4 and h['total']['caught_without_rule'] == 2
    assert h['total']['detection_rate_percent_without_rule'] == '50.0'
    assert h['seeds'] == [1, 2] and h['catalogue_unchanged'] is True
    assert h['decision'] == 'KEEP_DISABLED' and h['summary_path'] == 'evidence/k6-holdout-summary-20260101T000001Z.json'
    assert 'Blind Challenge' in h['distinct_from'] and 'mutation' in h['distinct_from']
    assert any('3 hold-out mutants' in x for x in h['limitations'])


def test_holdout_detects_a_changed_catalogue(fake_repo):
    (fake_repo / 'mutations' / 'holdout.py').write_bytes(b'HOLDOUT = ["changed"]\n')
    assert frozen_experiment_report.results(str(fake_repo / 'evidence'))['catalogue_unchanged'] is False


def test_holdout_refuses_files_outside_evidence(fake_repo):
    sp = next((fake_repo / 'evidence').glob('k6-holdout-summary-*.json'))
    s = json.loads(sp.read_text(encoding='utf-8'))
    (fake_repo / 'outside.json').write_text(json.dumps({'rows': []}), encoding='utf-8')
    s['files'] = {'cobol-python': 'outside.json', 'js-python': 'evidence/../outside.json'}
    sp.write_text(json.dumps(s), encoding='utf-8')
    h = frozen_experiment_report.results(str(fake_repo / 'evidence'))
    assert all(p['status'] == 'not run' for p in h['pairs'])
    assert h['total']['runs'] == 0


def test_holdout_without_evidence_says_not_run(tmp_path):
    (tmp_path / 'evidence').mkdir()
    h = frozen_experiment_report.results(str(tmp_path / 'evidence'))
    assert h['status'] == 'not run' and 'pairs' not in h


def test_real_holdout_results_match_their_files_and_leave_them_unchanged():
    if not glob.glob(os.path.join(ROOT, 'evidence', 'k6-holdout-summary-2*.json')):
        pytest.skip('no K6 hold-out summary in this clone')
    files = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'k6-holdout-*.json')))
    before = {p: _sha(p) for p in files}
    h = frozen_experiment_report.results()
    assert h['status'] == 'recorded'
    for p in h['pairs']:
        if p['status'] != 'recorded':
            continue
        with open(os.path.join(ROOT, p['evidence_path']), encoding='utf-8') as f:
            rows = json.load(f)['rows']
        hold = [r for r in rows if r['kind'] == 'holdout' and r['status'] == 'RUN']
        assert p['runs'] == len(hold)
        assert p['caught_without_rule'] == sum(1 for r in hold if r['caught_off'])
        assert p['caught_with_rule'] == sum(1 for r in hold if r['caught_on'])
    assert {p: _sha(p) for p in files} == before


def test_server_route_serves_holdout_read_only():
    import server
    code, body = server.read_only_report('/api/assurance', {'section': ['holdout']})
    assert code == 200 and body['mode'] == 'REPLAY' and body['kind'] == 'HELD_OUT'
