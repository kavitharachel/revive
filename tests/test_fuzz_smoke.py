"""
Phase 2 -- adversarial differential fuzzing: smoke and regression tests.

All comparisons run the real GnuCOBOL binary (fuzz.oracle.CobolOracle) and the
Python port on identical input. Known real discrepancies are pinned: each
saved counterexample must still reproduce its recorded verdict. If one stops
reproducing (e.g. invoice.py is changed), the discrepancy register must be
updated deliberately -- that is the point of the failure.
"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.compare import SEVERITY, classify, compare_case, parse_line  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import CobolOracle, load_module  # noqa: E402
from fuzz.shrink import shrink  # noqa: E402

SCENARIOS = ['basic', 'edge', 'invalid', 'rounding']
CX = os.path.join(ROOT, 'evidence', 'counterexamples')

# discrepancy id -> (counterexample file, verdict it must reproduce NOW)
# Updated deliberately after the Phase A Python corrections (docs/CHANGES-phaseA.md).
# The Phase 2 verdicts (pre-correction) are kept in PHASE2_VERDICTS for the record.
KNOWN_DISCREPANCIES = {
    # D1 fixed; this shrunk case also has a header inside the item block, so only D2 remains.
    'D1-nonitem-in-item-block': ('cx-adversarial-s2026-i2-financial.dat', 'STRUCTURE'),
    'D1-blank-line-in-item-block': ('cx-blank_or_unknown-s2026-i0-financial.dat', 'MATCH'),
    'D2-count-overrun-merges-invoices': ('cx-count_more-s2026-i0-financial.dat', 'FINANCIAL'),
    'D3-cobol-crash-short-eof': ('cx-truncated_eof-s2026-i0-cobol_fail.dat', 'COBOL_FAIL'),
    'D4-line-total-wraps-mod-1e8': ('manual-d4-line-total-wraps.dat', 'FINANCIAL'),
    'D4-line-total-display-truncated': ('cx-wide_line_total-s2026-i0-financial.dat', 'FINANCIAL'),
    'D5-overflow-footer-stale-values': ('manual-d5-overflow-stale-footer.dat', 'STRUCTURE'),
    'D6-grand-total-display-truncated': ('cx-wide_grand_total-s2026-i0-financial.dat', 'FINANCIAL'),
    # D7/D8: intended refusal (RecordFormatError) is PY_REJECT, not a crash.
    'D7-numval-junk-python-crash': ('cx-adversarial-s2026-i0-py_crash.dat', 'PY_REJECT'),
    # D8: Python now refuses signed input instead of billing a negative amount.
    'D8-negative-sign-dropped-by-cobol': ('cx-junk_numeric-s2026-i19-financial.dat', 'PY_REJECT'),
    'D9-leading-spaces-trimmed': ('cx-leading_space_text-s2026-i0-text.dat', 'MATCH'),
}

PHASE2_VERDICTS = {
    'D1-nonitem-in-item-block': 'FINANCIAL', 'D1-blank-line-in-item-block': 'FINANCIAL',
    'D8-negative-sign-dropped-by-cobol': 'FINANCIAL', 'D9-leading-spaces-trimmed': 'TEXT',
}


def _lines(path):
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


@pytest.fixture(scope='module')
def oracle():
    o = CobolOracle()
    yield o
    o.close()


@pytest.fixture(scope='module')
def module():
    return load_module()


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_oracle_reproduces_golden(oracle, scenario):
    """The harness runs the real binary: it must reproduce every frozen golden file."""
    out = oracle.run(_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{scenario}.dat')))
    assert out['error'] is None
    assert out['lines'] == _lines(os.path.join(ROOT, 'golden', f'output_{scenario}.txt'))


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_python_matches_cobol_on_golden_inputs(oracle, module, scenario):
    res = compare_case(oracle, module, _lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{scenario}.dat')))
    assert res['verdict'] == 'MATCH', res['diffs'][:3]


def test_generator_is_deterministic():
    a, b = make_case(2026, 7, 'adversarial'), make_case(2026, 7, 'adversarial')
    assert a == b
    for i in range(30):
        for r in make_case(2026, i, 'adversarial')['records']:
            assert len(r) <= 80 and r.isascii()


def test_valid_profile_smoke_has_no_financial_difference(oracle, module):
    """Inside the record contract, 20 seeded batches show no money difference.
    The only allowed difference is D5 (COBOL prints a footer after OVERFLOW)."""
    for i in range(20):
        case = make_case(2026, i, 'valid')
        res = compare_case(oracle, module, case['records'])
        assert res['verdict'] in ('MATCH', 'STRUCTURE'), (i, res['verdict'], res['diffs'][:2])
        if res['verdict'] == 'STRUCTURE':
            assert 'boundary_subtotal' in case['tags'], (i, case['tags'])


def test_adversarial_smoke_executes(oracle, module):
    verdicts = [compare_case(oracle, module, make_case(2026, i, 'adversarial')['records'])['verdict']
                for i in range(20)]
    assert len(verdicts) == 20 and all(v in SEVERITY for v in verdicts)
    assert 'MATCH' in verdicts


@pytest.mark.parametrize('did', sorted(KNOWN_DISCREPANCIES))
def test_known_discrepancy_reproduces(oracle, module, did):
    fname, expected = KNOWN_DISCREPANCIES[did]
    res = compare_case(oracle, module, _lines(os.path.join(CX, fname)))
    assert res['verdict'] == expected, (did, res['verdict'], res.get('python_error'), res['diffs'][:2])
    if expected == 'PY_REJECT':
        assert (res.get('python_error') or '').startswith('RecordFormatError:'), res.get('python_error')


def test_classifier_separates_intended_reject_from_genuine_crash():
    c = {'lines': ['x'], 'error': None}
    rej = classify(c, {'lines': None, 'error': "RecordFormatError: record 2: field price='    -500' is not an unsigned number"})
    crash = classify(c, {'lines': None, 'error': "ValueError: invalid literal for int() with base 10: 'AB'"})
    assert rej['verdict'] == 'PY_REJECT' and crash['verdict'] == 'PY_CRASH'
    assert SEVERITY.index('PY_REJECT') < SEVERITY.index('PY_CRASH')


def test_classifier_marks_amount_difference_financial():
    c = {'lines': ['  TOTAL:                 1.24'], 'error': None}
    p = {'lines': ['  TOTAL:                 0.00'], 'error': None}
    res = classify(c, p)
    assert res['verdict'] == 'FINANCIAL'
    assert res['diffs'][0]['fields']['total']['delta_python_minus_cobol'] == '-1.24'


def test_classifier_marks_description_difference_text():
    c = {'lines': ['    Gadget  qty=0001  total=     41.54'], 'error': None}
    p = {'lines': ['      Gadget  qty=0001  total=     41.54'], 'error': None}
    assert classify(c, p)['verdict'] == 'TEXT'


def test_parse_line_distinguishes_rate_and_amount():
    assert parse_line('  Discount: 10.00%')[0] == 'disc_rate'
    assert parse_line('  Discount amount:     100.00')[0] == 'discount_amount'


def test_shrink_minimises_to_single_record():
    recs = [f'R{i}' for i in range(40)]
    out, runs = shrink(recs, lambda rs: 'R17' in rs, limit=200)
    assert out == ['R17'] and runs <= 200
