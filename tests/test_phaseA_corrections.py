"""
Phase A regression tests for the Python corrections in docs/CHANGES-phaseA.md.

Where COBOL is the reference (D1, D9, blank numeric fields) the expectation is
a LIVE run of the compiled COBOL binary, never a hand-written value. Where the
port intentionally refuses to copy a COBOL defect (D2, D7, D8) the test checks
the documented Python rule and also pins the COBOL behaviour, so a future
change on either side is noticed.
"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

from fuzz.generator import H, I  # noqa: E402
from fuzz.oracle import CobolOracle, load_module, run_python  # noqa: E402

BLANK = ' ' * 80


@pytest.fixture(scope='module')
def oracle():
    o = CobolOracle()
    yield o
    o.close()


@pytest.fixture(scope='module')
def mod():
    return load_module()


def _grand(lines):
    return [ln for ln in lines if ln.startswith('  GRAND TOTAL')][0]


# ── D1: non-item records inside an item block (COBOL is the reference) ──────

@pytest.mark.parametrize('filler', [BLANK, '', 'Xjunk record'.ljust(80), 'T' + ' ' * 79])
def test_d1_non_item_record_uses_a_slot_like_cobol(oracle, mod, filler):
    recs = [H(5, 'GAP CO', 3, 1000, 825), I('A', 1, 100), filler, I('B', 2, 250)]
    cobol = oracle.run(recs)
    assert cobol['error'] is None
    assert run_python(mod, recs)['lines'] == cobol['lines']


def test_d1_non_item_record_still_counts_against_declared_items(oracle, mod):
    # 2 slots: 'A' and the blank. 'B' is outside the block and ignored by both.
    recs = [H(6, 'SLOT CO', 2, 0, 0), I('A', 1, 100), BLANK, I('B', 1, 200)]
    cobol = oracle.run(recs)
    py = run_python(mod, recs)['lines']
    assert py == cobol['lines']
    assert _grand(py).endswith('1.00')


# ── D9: FUNCTION TRIM on customer and description (COBOL is the reference) ──

def test_d9_leading_spaces_trimmed_like_cobol(oracle, mod):
    recs = [H(2, '   LEAD CO', 2, 0, 0), I('   WIDGET', 1, 100), I('  ZERO', 0, 100)]
    cobol = oracle.run(recs)
    py = run_python(mod, recs)['lines']
    assert py == cobol['lines']
    assert '  Invoice: 000002  Customer: LEAD CO' in py


def test_blank_description_and_blank_numeric_fields_match_cobol(oracle, mod):
    blank_qty = 'I' + 'NO QTY'.ljust(20) + '    ' + '00000100'
    recs = [H(1, 'ACME', 3, 0, 0), I('', 1, 100), I('', 0, 100), blank_qty.ljust(80)]
    cobol = oracle.run(recs)
    assert run_python(mod, recs)['lines'] == cobol['lines']


# ── D2: header inside an item block (COBOL defect, not copied) ──────────────

D2_RECS = [H(3, 'FIRST', 3, 0, 0), I('A', 1, 100), H(4, 'SECOND', 1, 0, 0),
           I('B', 1, 200), I('C', 1, 300)]


def test_d2_python_resyncs_on_next_header(mod):
    py = run_python(mod, D2_RECS)['lines']
    assert '  Invoice: 000003  Customer: FIRST' in py
    assert '  Invoice: 000004  Customer: SECOND' in py      # invoice not lost
    assert _grand(py) == '  GRAND TOTAL (   2 invoices):       3.00'


def test_d2_cobol_behaviour_is_pinned(oracle):
    """COBOL swallows header 000004 and bills item B to FIRST (defect, documented)."""
    cobol = oracle.run(D2_RECS)['lines']
    assert not any('000004' in ln for ln in cobol)
    assert '    B  qty=0001  total=      2.00' in cobol
    assert _grand(cobol) == '  GRAND TOTAL (   1 invoices):       3.00'


# ── D7 / D8: numeric fields outside the unsigned PIC 9 contract ─────────────

@pytest.mark.parametrize('qty,price', [('   -', '00000500'), ('0001', '    -500'), ('0001', '+0000500'),
                                       ('1 2 ', '00000500'), ('00AB', '00000500'), ('0001', '1_000000')])
def test_d7_d8_bad_numeric_item_field_is_refused(mod, qty, price):
    rec = ('I' + 'BAD'.ljust(20) + qty + price).ljust(80)
    out = run_python(mod, [H(1, 'ACME', 1, 0, 0), rec])
    assert out['lines'] is None
    assert out['error'].startswith('RecordFormatError: record 2: field ')


def test_d7_bad_header_field_names_the_field(mod):
    rec = H(1, 'ACME', 1, 0, 0)
    rec = rec[:43] + '1 2 ' + rec[47:]
    out = run_python(mod, [rec, I('A', 1, 100)])
    assert 'field tax_rate' in out['error']


def test_record_format_error_is_a_value_error(mod):
    assert issubclass(mod.RecordFormatError, ValueError)


def test_d8_python_never_bills_a_negative_amount(mod):
    rec = ('I' + 'REFUND'.ljust(20) + '0016' + '    -500').ljust(80)
    with pytest.raises(mod.RecordFormatError):
        mod.process([H(1, 'ACME', 1, 0, 0), rec])


def test_d8_cobol_drops_the_sign_pinned(oracle):
    rec = ('I' + 'REFUND'.ljust(20) + '0016' + '    -500').ljust(80)
    cobol = oracle.run([H(1, 'ACME', 1, 0, 0), rec])['lines']
    assert '    REFUND  qty=0016  total=     80.00' in cobol


# ── Golden behaviour preserved ──────────────────────────────────────────────

@pytest.mark.parametrize('scenario', ['basic', 'edge', 'invalid', 'rounding'])
def test_golden_unchanged_after_phase_a(mod, scenario):
    def lines(p):
        with open(p, encoding='ascii') as f:
            return [ln.rstrip('\r\n') for ln in f]
    inp = lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{scenario}.dat'))
    gold = lines(os.path.join(ROOT, 'golden', f'output_{scenario}.txt'))
    assert run_python(mod, inp)['lines'] == gold
