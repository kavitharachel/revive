"""Independent audit of the recorded repair proposals (scripts/repair_audit.py; evidence/repair-audit-*.json)."""
import glob
import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
FILES = sorted(glob.glob(os.path.join(ROOT, 'evidence', 'repair-audit-2*.json')))
pytestmark = pytest.mark.skipif(not FILES, reason='repair audit not run yet')


@pytest.fixture(scope='module')
def audit():
    return json.load(open(FILES[-1], encoding='utf-8'))


def _rows(a):
    return [(p['pair'], r) for p in a['pairs'] for r in p['rows']]


def test_every_recorded_proposal_is_reproducible_from_the_sealed_port_plus_one_edit(audit):
    rows = _rows(audit)
    assert len(rows) == 12
    assert all(r['rebuilt_from_sealed_port_plus_one_edit'] for _, r in rows)
    assert all(p['not_reproducible'] == 0 and p['flags_agree'] for p in audit['pairs'])


def test_counts_match_the_recorded_tallies(audit):
    by = {p['pair']: p for p in audit['pairs']}
    assert by['cobol-python']['proposals'] == 8 and by['js-python']['proposals'] == 4
    for p in audit['pairs']:
        assert p['identical_to_shipped'] + p['equivalent_variant'] + p['behaviour_differs'] == p['proposals']


def test_every_proposal_was_reverified_on_a_seed_the_repairer_never_saw(audit):
    assert audit['reverify_seed'] not in (2026, 7)
    for _, r in _rows(audit):
        v = r['reverification_new_seed']
        assert v['seed'] == audit['reverify_seed'] and v['status'] == 'REVERIFIED'
        assert all(v['clauses'].values()) and v['cases_run'] > 0


def test_identical_and_novel_proposals_are_distinguished_and_ports_stay_hidden(audit):
    kinds = {r['classification'] for _, r in _rows(audit)}
    assert {'IDENTICAL_TO_SHIPPED', 'EQUIVALENT_VARIANT', 'BEHAVIOUR_DIFFERS'} <= kinds
    blob = json.dumps(audit)
    for hidden in ('"port":', '"M8"', '"JM8"', 'card_port'):
        assert hidden not in blob


def test_a_proposal_that_differs_from_the_shipped_port_is_shown_with_its_evidence(audit):
    diff = [r for _, r in _rows(audit) if r['classification'] == 'BEHAVIOUR_DIFFERS']
    assert diff, 'the audit is expected to expose at least one overfit proposal'
    for r in diff:
        b = r['behaviour_vs_shipped_port']
        assert b['inputs_where_output_differs'] >= 1 and b['first_differing_input']
        assert r['diff_vs_shipped_port'].startswith('--- shipped port')
        # it still passed the reverifier: the reverifier is not a proof of correctness
        assert r['reverification_new_seed']['status'] == 'REVERIFIED'


def test_equivalent_variants_differ_in_text_only(audit):
    for _, r in _rows(audit):
        if r['classification'] == 'EQUIVALENT_VARIANT':
            assert r['behaviour_vs_shipped_port']['inputs_where_output_differs'] == 0
            assert r['behaviour_vs_shipped_port']['probe_inputs'] >= 100
