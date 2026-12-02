"""Migration Assurance Report (spec: migration-court R6). Reads stored evidence only."""
import ast
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import assurance  # noqa: E402

COBOL_RUN = 'challenge-results-20261129T014856Z'           # 27-card COBOL run (aggregate)
JS_RUN = 'challenge-results-js-python-20261128T133102Z'    # 16-card JS run (aggregate)
M8_CASE = 'case-mut-M8-s2026-M8-49aadef61c87'
D4_CASE = 'case-manual-d4-line-total-wraps-canonical-14517f67a19f'
SECTIONS = ('identity', 'business_contract', 'verification', 'counterexamples', 'approved_corrections',
            'unresolved_risks', 'repair', 'reproduce', 'limitations')
ABS = re.compile(r'[A-Za-z]:[\\/]|/Users/|/home/')


@pytest.mark.parametrize('run', [COBOL_RUN, JS_RUN, M8_CASE, D4_CASE])
def test_every_section_present_and_no_absolute_paths(run):
    r = assurance.build(run)
    for s in SECTIONS:
        assert s in r, s
    assert r['schema'] == 'revive.assurance/1' and r['mode'] == 'REPLAY'
    text = json.dumps(r, ensure_ascii=False)
    assert not ABS.search(text), ABS.search(text).group(0)
    assert r['evidence_path'].startswith('evidence/')


@pytest.mark.parametrize('run', [COBOL_RUN, JS_RUN, M8_CASE])
def test_hash_is_stable_across_builds(run):
    a, b = assurance.build(run), assurance.build(run)
    assert a['report_sha256'] == b['report_sha256']
    assert len(a['report_sha256']) == 64


def test_pairs_and_release_rulings_follow_the_evidence():
    cobol, js = assurance.build(COBOL_RUN), assurance.build(JS_RUN)
    assert cobol['pair'] == 'cobol-python' and js['pair'] == 'js-python'
    # both recorded runs contain caught regressions, so the release is blocked
    assert cobol['release_ruling'] == 'BLOCK' and js['release_ruling'] == 'BLOCK'
    assert assurance.build(M8_CASE)['release_ruling'] == 'BLOCK'
    assert assurance.build(D4_CASE)['release_ruling'] == 'APPROVE'


def test_case_counts_equal_the_evidence_file():
    with open(os.path.join(ROOT, 'evidence', COBOL_RUN + '.json'), encoding='utf-8') as f:
        doc = json.load(f)
    n = sum(len(c.get('cases') or []) for c in doc['cards'])
    assert assurance.build(COBOL_RUN)['verification']['cases_stored'] == n


def test_sections_without_evidence_say_not_run():
    r = assurance.build('case-input_basic-canonical-5d067b7b67c4')     # FAITHFUL: nothing approved
    assert r['approved_corrections']['status'] == 'not run'
    assert r['repair']['status'] in ('not run', 'recorded')


def test_repair_section_is_pair_level_recorded_evidence_with_the_real_tally():
    r = assurance.build(M8_CASE)['repair']
    assert r['status'] == 'recorded' and 'not on this case' in r['scope']
    assert r['evidence_path'].startswith('evidence/repair-loop-cobol-python-')
    assert r['tally']['REPAIRED_AWAITING_HUMAN_APPROVAL'] + r['tally']['NO_REPAIR_FOUND'] + r['tally']['REJECTED'] == r['cards']
    assert 'human decision' in r['reason']


def test_sealed_identity_is_never_copied():
    with open(os.path.join(ROOT, 'evidence', COBOL_RUN + '.json'), encoding='utf-8') as f:
        ports = {c['port'] for c in json.load(f)['cards']}
    r = assurance.build(COBOL_RUN)
    refs = json.dumps(r['counterexamples'])
    for p in ports - {'canonical'}:
        assert f'"{p}"' not in refs, p


@pytest.mark.parametrize('bad', ['', '../evidence/x', 'C:\\x', 'nope-not-a-run', 'a' * 200, None, 7])
def test_bad_run_ids_are_refused(bad):
    with pytest.raises(assurance.AssuranceError):
        assurance.build(bad)


def test_redact_removes_path_like_text():
    v = assurance.redact({'a': ['see C:\\Users\\x\\y.txt', '/home/u/f'], 'b': 'ok'})
    assert v == {'a': ['see <path>', '<path>'], 'b': 'ok'}


def test_html_escapes_untrusted_values():
    r = assurance.build(M8_CASE)
    r = json.loads(json.dumps(r))
    r['counterexamples']['cases'][0]['untrusted_data']['minimal_records'] = ['<script>alert(1)</script>']
    page = assurance.render_html(r)
    assert '<script>' not in page and '&lt;script&gt;' in page
    assert r['report_sha256'] in page


def test_no_network_or_execution_imports():
    tree = ast.parse(open(os.path.join(ROOT, 'engine', 'assurance.py'), encoding='utf-8').read())
    mods = {(n.module or '').split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    mods |= {a.name.split('.')[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not mods & {'socket', 'http', 'urllib', 'subprocess', 'mutations', 'fuzz'}
