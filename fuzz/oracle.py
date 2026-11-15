"""
Run the SAME input records through the real GnuCOBOL binary and the Python port.

- COBOL: invoice.exe is copied (with its runtime DLLs) into a private temp
  work dir once; each run rewrites input.dat there and reads output.txt back.
  The project's cobol/input.dat and cobol/output.txt are never touched.
- Python: invoice.py is loaded from source text into a fresh module, so the
  mutation engine can load patched source the same way.

Only '\r\n' / '\n' line terminators are removed from output lines (COBOL writes
CRLF, Python LF). No other normalisation is applied.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
TOOLS = os.environ.get('REVIVE_GNUCOBOL_TOOLS', r'C:\ProgramData\chocolatey\lib\gnucobol\tools')
TOOLS_BIN = os.path.join(TOOLS, 'bin')
INVOICE_EXE = os.path.join(ROOT, 'cobol', 'invoice.exe')
INVOICE_COB = os.path.join(ROOT, 'cobol', 'invoice.cob')
INVOICE_PY = os.path.join(ROOT, 'python', 'invoice.py')
RUNTIME_DLLS = ['libcob-4.dll', 'libgcc_s_dw2-1.dll', 'libgmp-10.dll', 'libdb-18.1.dll', 'pdcurses.dll']
COBOL_TIMEOUT_SEC = 10


def cobol_env() -> dict:
    env = os.environ.copy()
    env['COB_CONFIG_DIR'] = os.path.join(TOOLS, 'config')
    env['COB_COPY_DIR'] = os.path.join(TOOLS, 'copy')
    env['COB_LIBRARY_PATH'] = os.path.join(TOOLS, 'lib')
    env['PATH'] = TOOLS_BIN + os.pathsep + env.get('PATH', '')
    return env


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def cobc_version() -> str:
    try:
        r = subprocess.run([os.path.join(TOOLS_BIN, 'cobc.exe'), '--version'], capture_output=True,
                           text=True, timeout=10, env=cobol_env())
        return (r.stdout.splitlines() or ['unknown'])[0].strip()
    except Exception as e:  # pragma: no cover - environment specific
        return f'unavailable ({type(e).__name__})'


def free_mb() -> int:
    """Available physical memory in MB (Windows GlobalMemoryStatusEx)."""
    class MEMSTAT(ctypes.Structure):
        _fields_ = [('dwLength', ctypes.c_ulong), ('dwMemoryLoad', ctypes.c_ulong),
                    ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                    ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                    ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                    ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]
    try:
        m = MEMSTAT()
        m.dwLength = ctypes.sizeof(MEMSTAT)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return int(m.ullAvailPhys // (1024 * 1024))
    except Exception:  # non-Windows: unknown, do not block
        return -1


class CobolOracle:
    """Reusable runner for the compiled COBOL program."""

    def __init__(self, base_dir: str | None = None):
        self.workdir = tempfile.mkdtemp(prefix='revive_oracle_', dir=base_dir)
        shutil.copy2(INVOICE_EXE, self.workdir)
        for dll in RUNTIME_DLLS:
            src = os.path.join(TOOLS_BIN, dll)
            if os.path.isfile(src):
                shutil.copy2(src, self.workdir)
        self.exe = os.path.join(self.workdir, 'invoice.exe')
        self.env = cobol_env()
        self.runs = 0

    def run(self, records: list[str]) -> dict:
        inp = os.path.join(self.workdir, 'input.dat')
        out = os.path.join(self.workdir, 'output.txt')
        with open(inp, 'w', encoding='ascii', newline='\n') as f:
            for rec in records:
                f.write(rec + '\n')
        if os.path.exists(out):
            os.remove(out)
        self.runs += 1
        try:
            r = subprocess.run([self.exe], cwd=self.workdir, env=self.env, capture_output=True,
                               text=True, timeout=COBOL_TIMEOUT_SEC)
        except subprocess.TimeoutExpired:
            return {'lines': None, 'rc': None, 'error': f'timeout after {COBOL_TIMEOUT_SEC}s'}
        if r.returncode != 0 or not os.path.isfile(out):
            partial = None
            if os.path.isfile(out):  # e.g. D3: report written before libcob stopped the run
                with open(out, encoding='ascii', errors='replace') as f:
                    partial = [ln.rstrip('\r\n') for ln in f]
            return {'lines': None, 'rc': r.returncode, 'partial_lines': partial,
                    'error': f'exit {r.returncode}: {(r.stderr or r.stdout).strip()[:300]}'}
        with open(out, encoding='ascii', errors='strict') as f:
            lines = [ln.rstrip('\r\n') for ln in f]
        return {'lines': lines, 'rc': 0, 'error': None}

    def close(self) -> None:
        shutil.rmtree(self.workdir, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def read_source(path: str = INVOICE_PY) -> str:
    with open(path, encoding='utf-8') as f:
        return f.read()


def load_module(source: str | None = None, name: str = 'invoice_under_test') -> types.ModuleType:
    """Compile invoice.py (or patched source text) into a fresh module object."""
    if source is None:
        source = read_source()
    mod = types.ModuleType(name)
    mod.__file__ = INVOICE_PY
    exec(compile(source, INVOICE_PY, 'exec'), mod.__dict__)
    return mod


def run_python(mod: types.ModuleType, records: list[str]) -> dict:
    try:
        return {'lines': list(mod.process(list(records))), 'error': None}
    except Exception as e:
        return {'lines': None, 'error': f'{type(e).__name__}: {e}'}
