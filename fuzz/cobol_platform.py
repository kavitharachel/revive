"""
Where the compiled COBOL program and the GnuCOBOL runtime live, per platform.

Windows (development machine, unchanged behaviour):
  binary   cobol/invoice.exe
  runtime  GnuCOBOL from Chocolatey (REVIVE_GNUCOBOL_TOOLS, default
           C:\\ProgramData\\chocolatey\\lib\\gnucobol\\tools); its DLLs are copied next to the
           binary in each private work dir, COB_* variables point into the tools folder.

Linux (container / hosted):
  binary   cobol/invoice  (built from the UNCHANGED cobol/invoice.cob by `cobc -x`)
  runtime  the distribution's gnucobol package: libcob is found by the dynamic loader and
           COB_* defaults are compiled in, so no DLL copying and no COB_* overrides, unless
           REVIVE_GNUCOBOL_TOOLS is set (then COB_* point into it, as on Windows).

REVIVE_INVOICE_BIN overrides the binary path on either platform.
"""
from __future__ import annotations

import os
import shutil

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
IS_WINDOWS = os.name == 'nt'

if IS_WINDOWS:
    TOOLS = os.environ.get('REVIVE_GNUCOBOL_TOOLS', r'C:\ProgramData\chocolatey\lib\gnucobol\tools')
    BIN_NAME = 'invoice.exe'
    RUNTIME_DLLS = ['libcob-4.dll', 'libgcc_s_dw2-1.dll', 'libgmp-10.dll', 'libdb-18.1.dll', 'pdcurses.dll']
else:
    TOOLS = os.environ.get('REVIVE_GNUCOBOL_TOOLS', '')
    BIN_NAME = 'invoice'
    RUNTIME_DLLS = []

TOOLS_BIN = os.path.join(TOOLS, 'bin') if TOOLS else ''
INVOICE_BIN = os.environ.get('REVIVE_INVOICE_BIN') or os.path.join(ROOT, 'cobol', BIN_NAME)


def cobc_path() -> str:
    if IS_WINDOWS:
        return os.path.join(TOOLS_BIN, 'cobc.exe')
    if TOOLS_BIN and os.path.isfile(os.path.join(TOOLS_BIN, 'cobc')):
        return os.path.join(TOOLS_BIN, 'cobc')
    return shutil.which('cobc') or 'cobc'


def cobol_env() -> dict:
    env = os.environ.copy()
    if TOOLS:
        env['COB_CONFIG_DIR'] = os.path.join(TOOLS, 'config')
        env['COB_COPY_DIR'] = os.path.join(TOOLS, 'copy')
        env['COB_LIBRARY_PATH'] = os.path.join(TOOLS, 'lib')
        env['PATH'] = TOOLS_BIN + os.pathsep + env.get('PATH', '')
    return env


def stage(workdir: str) -> str:
    """Copy the binary (and, on Windows, its runtime DLLs) into workdir; return the binary path."""
    shutil.copy2(INVOICE_BIN, workdir)          # copy2 keeps the executable bit on Linux
    for dll in RUNTIME_DLLS:
        src = os.path.join(TOOLS_BIN, dll)
        if os.path.isfile(src):
            shutil.copy2(src, workdir)
    return os.path.join(workdir, os.path.basename(INVOICE_BIN))


def free_mb() -> int:
    """Available physical memory in MB; -1 if unknown (never blocks)."""
    if IS_WINDOWS:
        import ctypes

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
        except Exception:
            return -1
    try:
        with open('/proc/meminfo', encoding='ascii') as f:
            for ln in f:
                if ln.startswith('MemAvailable:'):
                    return int(ln.split()[1]) // 1024
    except Exception:
        pass
    return -1
