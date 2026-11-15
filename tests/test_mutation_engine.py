"""
Phase 2 -- mutation engine checks (Python-only except where noted; light).
The full scored run is mutations/run_mutations.py; these tests guard the
engine's own correctness so the score cannot silently drift.
"""
import os
import sys
from decimal import Decimal

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.generator import H, I, make_case  # noqa: E402
from fuzz.oracle import CobolOracle, load_module, read_source, run_python  # noqa: E402
from mutations.catalog import IMPORT_NEW, IMPORT_OLD, MUTANTS, apply  # noqa: E402

SCENARIOS = ['basic', 'edge', 'invalid', 'rounding']
BY_ID = {m['id']: m for m in MUTANTS}


def _lines(path):
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


def _golden(s):
    return (_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat')),
            _lines(os.path.join(ROOT, 'golden', f'output_{s}.txt')))


def _mutant(mid):
    src, why = apply(read_source(), BY_ID[mid])
    assert src is not None, why
    return load_module(src, f'mutant_{mid}')


def test_catalogue_has_m1_to_m21_unique():
    # M20, M21 added in Phase A (docs/CHANGES-phaseA.md)
    ids = [m['id'] for m in MUTANTS]
    assert ids == [f'M{i}' for i in range(1, 22)]


def test_original_passes_contracts_and_m20_m21_fail_them():
    from mutations.contracts import run_contracts
    assert run_contracts(load_module()) == []
    assert run_contracts(_mutant('M20'))
    assert run_contracts(_mutant('M21'))


@pytest.mark.parametrize('mid', [m['id'] for m in MUTANTS])
def test_every_patch_applies_exactly_once_and_changes_source(mid):
    src, why = apply(read_source(), BY_ID[mid])
    assert src is not None, why
    assert src != read_source().replace(IMPORT_OLD, IMPORT_NEW)


def test_unpatched_engine_load_reproduces_golden():
    mod = load_module()
    for s in SCENARIOS:
        inp, gold = _golden(s)
        assert run_python(mod, inp)['lines'] == gold, s


def test_invoice_py_on_disk_is_never_patched():
    before = read_source()
    for m in MUTANTS:
        apply(before, m)
    assert read_source() == before


def test_m1_killed_by_rounding_golden_only():
    mod = _mutant('M1')
    killed = [s for s in SCENARIOS if run_python(mod, _golden(s)[0])['lines'] != _golden(s)[1]]
    assert killed == ['rounding']


def test_m8_boundary_killed_against_real_cobol():
    """Subtotal exactly 999999.99: original agrees with COBOL, '>=' mutant does not."""
    recs = [H(1, 'BOUNDARY CO', 1, 0, 0), I('EXACT LIMIT', 1, 99999999)]
    with CobolOracle() as o:
        cobol = o.run(recs)['lines']
    assert run_python(load_module(), recs)['lines'] == cobol
    assert run_python(_mutant('M8'), recs)['lines'] != cobol


def test_m16_matches_original_on_seeded_valid_inputs():
    """Supports the M16 equivalence argument (not a proof; the proof is in catalog.py)."""
    orig, mut = load_module(), _mutant('M16')
    for i in range(50):
        recs = make_case(2026, i, 'valid')['records']
        assert run_python(mut, recs)['lines'] == run_python(orig, recs)['lines'], i


def test_m18_branch_is_unreachable_for_any_4_digit_field():
    assert Decimal(int('9999')) / Decimal(100) <= Decimal(100)
