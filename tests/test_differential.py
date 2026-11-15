"""
Layer 1: Differential testing.
Runs both COBOL (invoice.exe) and Python (invoice.py) on identical inputs,
then diffs the outputs byte-for-byte.

Pass condition: zero diff on all golden scenarios.
"""
import os
import subprocess
import shutil
import difflib
import pytest

ROOT     = os.path.join(os.path.dirname(__file__), '..')
COBOL    = os.path.join(ROOT, 'cobol')
GOLDEN   = os.path.join(ROOT, 'golden')
TESTDATA = os.path.join(COBOL, 'testdata')
TOOLS    = r'C:\ProgramData\chocolatey\lib\gnucobol\tools'

COBOL_ENV = {
    **os.environ,
    'COB_CONFIG_DIR':   os.path.join(TOOLS, 'config'),
    'COB_COPY_DIR':     os.path.join(TOOLS, 'copy'),
    'COB_LIBRARY_PATH': os.path.join(TOOLS, 'lib'),
    'PATH':             os.path.join(TOOLS, 'bin') + os.pathsep + os.environ.get('PATH', ''),
}

SCENARIOS = ['basic', 'edge', 'invalid', 'rounding']


def run_cobol(scenario: str) -> list[str]:
    """Run invoice.exe on scenario input, return output lines."""
    inp = os.path.join(TESTDATA, f'input_{scenario}.dat')
    staged_in  = os.path.join(COBOL, 'input.dat')
    staged_out = os.path.join(COBOL, 'output.txt')
    shutil.copy2(inp, staged_in)
    if os.path.exists(staged_out):
        os.remove(staged_out)
    result = subprocess.run(
        [os.path.join(COBOL, 'invoice.exe')],
        env=COBOL_ENV, capture_output=True, text=True, cwd=COBOL,
    )
    assert result.returncode == 0, f"COBOL failed: {result.stderr}"
    with open(staged_out, encoding='ascii', errors='replace') as f:
        return f.readlines()


def run_python(scenario: str, tmp_path) -> list[str]:
    """Run invoice.py on scenario input, return output lines."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, 'python'))
    # Reload module to avoid caching between parametrize runs
    import importlib
    import invoice as inv_mod
    importlib.reload(inv_mod)
    inp  = os.path.join(TESTDATA, f'input_{scenario}.dat')
    outp = os.path.join(tmp_path, f'output_{scenario}.txt')
    inv_mod.run(inp, outp)
    with open(outp, encoding='ascii', errors='replace') as f:
        return f.readlines()


def normalise(lines: list[str]) -> list[str]:
    """Strip CR from each line so CRLF (COBOL) and LF (Python) compare equal."""
    return [line.rstrip('\r\n') + '\n' for line in lines]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_golden_exists(scenario):
    """Golden files must exist (captured in Phase 1)."""
    golden = os.path.join(GOLDEN, f'output_{scenario}.txt')
    assert os.path.exists(golden), f"Golden file missing: {golden}"


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_cobol_matches_golden(scenario):
    """COBOL output must match stored golden exactly."""
    golden_path = os.path.join(GOLDEN, f'output_{scenario}.txt')
    with open(golden_path, encoding='ascii', errors='replace') as f:
        golden = normalise(f.readlines())
    cobol_out = normalise(run_cobol(scenario))
    diff = list(difflib.unified_diff(golden, cobol_out,
                                     fromfile=f'golden/{scenario}',
                                     tofile=f'cobol/{scenario}'))
    assert not diff, "COBOL output diverged from golden:\n" + "".join(diff)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_python_matches_golden(scenario, tmp_path):
    """Python output must match golden exactly."""
    golden_path = os.path.join(GOLDEN, f'output_{scenario}.txt')
    with open(golden_path, encoding='ascii', errors='replace') as f:
        golden = normalise(f.readlines())
    python_out = normalise(run_python(scenario, tmp_path))
    diff = list(difflib.unified_diff(golden, python_out,
                                     fromfile=f'golden/{scenario}',
                                     tofile=f'python/{scenario}'))
    assert not diff, "Python output diverged from golden:\n" + "".join(diff)
