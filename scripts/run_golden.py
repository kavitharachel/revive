"""
Compile invoice.cob and capture golden outputs for all three test scenarios.
Uses GnuCOBOL environment variables to locate config and GCC.
"""
import subprocess
import os
import sys

ROOT    = os.path.join(os.path.dirname(__file__), '..')
COBOL   = os.path.join(ROOT, 'cobol')
GOLDEN  = os.path.join(ROOT, 'golden')
TESTDATA = os.path.join(COBOL, 'testdata')

TOOLS   = r'C:\ProgramData\chocolatey\lib\gnucobol\tools'
COBC    = os.path.join(TOOLS, 'bin', 'cobc.exe')
COBRUN  = os.path.join(TOOLS, 'bin', 'cobcrun.exe')

os.makedirs(GOLDEN, exist_ok=True)

ENV = os.environ.copy()
ENV['COB_CONFIG_DIR']   = os.path.join(TOOLS, 'config')
ENV['COB_COPY_DIR']     = os.path.join(TOOLS, 'copy')
ENV['COB_LIBRARY_PATH'] = os.path.join(TOOLS, 'lib')
ENV['PATH']             = os.path.join(TOOLS, 'bin') + os.pathsep + ENV.get('PATH', '')

# ── Step 1: Compile ────────────────────────────────────────────────────────
print("Compiling invoice.cob ...")
result = subprocess.run(
    [COBC, '-x', '-o', os.path.join(COBOL, 'invoice.exe'),
     os.path.join(COBOL, 'invoice.cob')],
    env=ENV, capture_output=True, text=True
)
if result.returncode != 0:
    print("COMPILE FAILED:")
    print(result.stdout)
    print(result.stderr)
    sys.exit(1)
print("Compiled OK.")

# ── Step 2: Run each scenario ──────────────────────────────────────────────
# GnuCOBOL uses WS-INPUT-FILE / WS-REPORT-FILE with VALUE "input.dat" / "output.txt"
# Strategy: copy input to COBOL/input.dat, run, copy COBOL/output.txt to golden/
import shutil

SCENARIOS = ['basic', 'edge', 'invalid']
RUNTIME_INPUT  = os.path.join(COBOL, 'input.dat')
RUNTIME_OUTPUT = os.path.join(COBOL, 'output.txt')

for scenario in SCENARIOS:
    input_src   = os.path.join(TESTDATA, f'input_{scenario}.dat')
    golden_dest = os.path.join(GOLDEN,   f'output_{scenario}.txt')

    print(f"\nRunning scenario: {scenario}")

    # Stage input
    shutil.copy2(input_src, RUNTIME_INPUT)

    # Remove any previous output
    if os.path.exists(RUNTIME_OUTPUT):
        os.remove(RUNTIME_OUTPUT)

    result = subprocess.run(
        [os.path.join(COBOL, 'invoice.exe')],
        env=ENV, capture_output=True, text=True,
        cwd=COBOL
    )
    print(f"  Exit code: {result.returncode}")
    if result.stdout:
        print(f"  stdout: {result.stdout[:300]}")
    if result.stderr:
        print(f"  stderr: {result.stderr[:300]}")

    if os.path.exists(RUNTIME_OUTPUT):
        shutil.copy2(RUNTIME_OUTPUT, golden_dest)
        with open(golden_dest, encoding='ascii', errors='replace') as f:
            lines = f.readlines()
        print(f"  Golden captured: {len(lines)} lines")
        for line in lines:
            print(f"    {line.rstrip()}")
    else:
        print(f"  WARNING: output.txt not created")

print("\nDone.")
