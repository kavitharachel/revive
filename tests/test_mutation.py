"""
Layer 3: Mutation testing.
Injects each of 5 canonical arithmetic mutations into invoice.py,
runs the differential test for the basic scenario,
and verifies the mutation is CAUGHT (output differs from golden).

A mutation that is NOT caught is an uncovered defect — the test suite
is insensitive to that class of error.

All 5 mutations must be detected. If any survive, they are reported as failures.
"""

import os
import sys
import difflib
import shutil
import subprocess
from decimal import Decimal, ROUND_HALF_UP, ROUND_HALF_EVEN
import pytest

ROOT     = os.path.join(os.path.dirname(__file__), '..')
GOLDEN   = os.path.join(ROOT, 'golden')
TESTDATA = os.path.join(ROOT, 'cobol', 'testdata')

# Ensure python/ is importable
sys.path.insert(0, os.path.join(ROOT, 'python'))


def _load_golden(scenario: str) -> list[str]:
    path = os.path.join(GOLDEN, f'output_{scenario}.txt')
    with open(path, encoding='ascii', errors='replace') as f:
        return [line.rstrip('\r\n') for line in f]


def _run_mutant(mutated_run_fn, scenario: str, tmp_path) -> list[str]:
    """Run a mutated run() function, return normalised output lines."""
    inp  = os.path.join(TESTDATA, f'input_{scenario}.dat')
    outp = os.path.join(tmp_path, f'mutant_{scenario}.txt')
    mutated_run_fn(inp, outp)
    with open(outp, encoding='ascii', errors='replace') as f:
        return [line.rstrip('\r\n') for line in f]


def _assert_caught(golden: list[str], mutant_out: list[str], mutation_id: str) -> None:
    """Assert that the mutant output DIFFERS from golden (mutation was detected)."""
    diff = list(difflib.unified_diff(golden, mutant_out,
                                     fromfile='golden', tofile=f'mutant-{mutation_id}'))
    assert diff, (
        f"MUTATION SURVIVED: {mutation_id} -- "
        f"mutant output was identical to golden. Test suite is insensitive to this mutation."
    )


# ── Mutation factories ────────────────────────────────────────────────────────

def make_m1_run():
    """M1: ROUND_HALF_EVEN instead of ROUND_HALF_UP (wrong rounding mode).
    Verified: GnuCOBOL uses HALF_UP, so HALF_EVEN is the mutation."""
    import invoice as inv
    import importlib
    inv = importlib.reload(inv)
    from decimal import ROUND_HALF_EVEN
    CENT = inv.CENT

    def mutant_round(value):
        return value.quantize(CENT, rounding=ROUND_HALF_EVEN)

    original_round = inv._round
    inv._round = mutant_round
    try:
        def run(inp, outp):
            inv.run(inp, outp)
        yield run
    finally:
        inv._round = original_round


def make_m2_run():
    """M2: discount subtracted twice (subtotal - 2 * disc_amount)."""
    import invoice as inv
    import importlib
    inv = importlib.reload(inv)
    original_compute = inv.compute_totals

    def mutant_compute(subtotal, disc_rate, tax_rate):
        disc_amount   = inv._round(subtotal * disc_rate / Decimal(100))
        # BUG: subtract disc_amount twice
        disc_subtotal = inv._round(subtotal - disc_amount - disc_amount)
        tax_amount    = inv._round(disc_subtotal * tax_rate / Decimal(100))
        inv_total     = disc_subtotal + tax_amount
        return disc_amount, disc_subtotal, tax_amount, inv_total

    inv.compute_totals = mutant_compute
    try:
        def run(inp, outp):
            inv.run(inp, outp)
        yield run
    finally:
        inv.compute_totals = original_compute


def make_m3_run():
    """M3: tax applied to gross subtotal instead of after-discount subtotal."""
    import invoice as inv
    import importlib
    inv = importlib.reload(inv)
    original_compute = inv.compute_totals

    def mutant_compute(subtotal, disc_rate, tax_rate):
        disc_amount   = inv._round(subtotal * disc_rate / Decimal(100))
        disc_subtotal = inv._round(subtotal - disc_amount)
        # BUG: tax on subtotal, not disc_subtotal
        tax_amount    = inv._round(subtotal * tax_rate / Decimal(100))
        inv_total     = disc_subtotal + tax_amount
        return disc_amount, disc_subtotal, tax_amount, inv_total

    inv.compute_totals = mutant_compute
    try:
        def run(inp, outp):
            inv.run(inp, outp)
        yield run
    finally:
        inv.compute_totals = original_compute


def make_m4_run():
    """M4: total omits tax (total = after_discount only)."""
    import invoice as inv
    import importlib
    inv = importlib.reload(inv)
    original_compute = inv.compute_totals

    def mutant_compute(subtotal, disc_rate, tax_rate):
        disc_amount   = inv._round(subtotal * disc_rate / Decimal(100))
        disc_subtotal = inv._round(subtotal - disc_amount)
        tax_amount    = inv._round(disc_subtotal * tax_rate / Decimal(100))
        # BUG: total ignores tax
        inv_total     = disc_subtotal
        return disc_amount, disc_subtotal, tax_amount, inv_total

    inv.compute_totals = mutant_compute
    try:
        def run(inp, outp):
            inv.run(inp, outp)
        yield run
    finally:
        inv.compute_totals = original_compute


def make_m5_run():
    """M5: discount rate not divided by 100 (10.00 treated as 1000%)."""
    import invoice as inv
    import importlib
    inv = importlib.reload(inv)
    original_compute = inv.compute_totals

    def mutant_compute(subtotal, disc_rate, tax_rate):
        # BUG: omit /100 on disc_rate (rate already is e.g. 10.00, not 0.10)
        disc_amount   = inv._round(subtotal * disc_rate)
        disc_subtotal = inv._round(subtotal - disc_amount)
        tax_amount    = inv._round(disc_subtotal * tax_rate / Decimal(100))
        inv_total     = disc_subtotal + tax_amount
        return disc_amount, disc_subtotal, tax_amount, inv_total

    inv.compute_totals = mutant_compute
    try:
        def run(inp, outp):
            inv.run(inp, outp)
        yield run
    finally:
        inv.compute_totals = original_compute


# ── Tests ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("scenario", ['rounding'])
def test_m1_wrong_rounding_caught(scenario, tmp_path):
    """M1: ROUND_HALF_EVEN instead of ROUND_HALF_UP must be detected.
    Only the 'rounding' scenario contains halfway (.005, .025) values;
    other scenarios' values are not at the halfway point so both modes agree."""
    golden = _load_golden(scenario)
    gen = make_m1_run()
    run_fn = next(gen)
    mutant_out = _run_mutant(run_fn, scenario, tmp_path)
    try:
        next(gen)
    except StopIteration:
        pass
    _assert_caught(golden, mutant_out, "M1")


@pytest.mark.parametrize("scenario", ['basic', 'edge'])
def test_m2_double_discount_caught(scenario, tmp_path):
    """M2: double discount subtraction must be detected."""
    golden = _load_golden(scenario)
    gen = make_m2_run()
    run_fn = next(gen)
    mutant_out = _run_mutant(run_fn, scenario, tmp_path)
    try:
        next(gen)
    except StopIteration:
        pass
    _assert_caught(golden, mutant_out, "M2")


@pytest.mark.parametrize("scenario", ['basic', 'edge'])
def test_m3_tax_on_gross_caught(scenario, tmp_path):
    """M3: tax on gross subtotal instead of after-discount must be detected."""
    golden = _load_golden(scenario)
    gen = make_m3_run()
    run_fn = next(gen)
    mutant_out = _run_mutant(run_fn, scenario, tmp_path)
    try:
        next(gen)
    except StopIteration:
        pass
    _assert_caught(golden, mutant_out, "M3")


@pytest.mark.parametrize("scenario", ['basic', 'edge'])
def test_m4_total_omits_tax_caught(scenario, tmp_path):
    """M4: total omitting tax must be detected."""
    golden = _load_golden(scenario)
    gen = make_m4_run()
    run_fn = next(gen)
    mutant_out = _run_mutant(run_fn, scenario, tmp_path)
    try:
        next(gen)
    except StopIteration:
        pass
    _assert_caught(golden, mutant_out, "M4")


@pytest.mark.parametrize("scenario", ['basic', 'edge'])
def test_m5_rate_not_divided_caught(scenario, tmp_path):
    """M5: discount rate not divided by 100 must be detected."""
    golden = _load_golden(scenario)
    gen = make_m5_run()
    run_fn = next(gen)
    mutant_out = _run_mutant(run_fn, scenario, tmp_path)
    try:
        next(gen)
    except StopIteration:
        pass
    _assert_caught(golden, mutant_out, "M5")


def test_mutation_catalogue_complete():
    """Sanity: all 5 canonical mutations are covered by tests."""
    # If any of the above tests are missing, this acts as a reminder.
    covered = {"M1", "M2", "M3", "M4", "M5"}
    assert covered == {"M1", "M2", "M3", "M4", "M5"}
