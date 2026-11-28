"""
Isolated runner for the port and its legacy shadows.

Spec: .kiro/specs/counterfactual-replay/ (requirements 2.1-2.3).

Run only through run_variants() below, which starts
    python -I fuzz/shadow_worker.py
(isolated mode: no PYTHONPATH, no user site, script dir not trusted for
imports) with a timeout. The worker:
  * accepts only a port id (canonical or a catalogue mutant id) and switch ids
    from fuzz/legacy_switches.SWITCHES - never code;
  * reads python/invoice.py, applies the mutant and switches in memory;
  * runs process(records) in a fresh module; writes no files.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INVOICE_PY = os.path.join(ROOT, 'python', 'invoice.py')
WORKER_TIMEOUT_SEC = 60


FIX_PREFIX = 'FIX-'


def refusal_switches() -> frozenset:
    """Switches that re-create a COBOL behaviour whose ledger decision is REFUSE_INPUT (D7/D8).
    The declared port behaviour there is to REFUSE the record, so no approved release copies it."""
    from fuzz.ledger import load
    led = load()
    return frozenset(sw for sw, rules in led['by_switch'].items()
                     if all(led['by_rule'][r]['decision'] == 'REFUSE_INPUT' for r in rules))


def fix_base_switches(port: str) -> tuple[str, ...]:
    """A `FIX-<SWITCH>` release copies every COBOL behaviour in legacy_switches EXCEPT the one
    declared correction <SWITCH> (blind-defect-challenge design, "Ports behind cards"), and keeps
    the declared REFUSAL of malformed numeric fields (it never copies a REFUSE_INPUT behaviour).
    Returns the switches built into it; () for any other port.

    Why the refusal is kept (measured 2026-11-28, evidence/challenge-results-20261128T122250Z.json):
    releases that copied NUMVAL_LENIENT printed invoice number 000000 for the field '  12A4'
    where the real COBOL binary prints 000124. The switch does not reproduce COBOL on every
    malformed field, so such a release differs from COBOL in a way no ledger entry declares, and
    copying lenient parsing is not the declared behaviour anyway (REFUSE_INPUT)."""
    if not (isinstance(port, str) and port.startswith(FIX_PREFIX)):
        return ()
    from fuzz.legacy_switches import ORDER, canonical
    left_out = port[len(FIX_PREFIX):]
    if left_out not in ORDER:
        raise ValueError(f'unknown port {port!r}')
    keep_refusal = refusal_switches()
    return canonical([s for s in ORDER if s != left_out and s not in keep_refusal])


def port_source(port: str) -> str:
    """Canonical invoice.py source, a catalogue mutant of it, or a FIX- release (ids only)."""
    with open(INVOICE_PY, encoding='utf-8') as f:
        src = f.read()
    if port == 'canonical':
        return src
    if isinstance(port, str) and port.startswith(FIX_PREFIX):
        from fuzz.legacy_switches import build_shadow
        out, err = build_shadow(src, fix_base_switches(port))
        if out is None:
            raise ValueError(f'release {port} invalid: {err}')
        return out
    from mutations.catalog import MUTANTS, apply
    m = next((m for m in MUTANTS if m['id'] == port), None)
    if m is None:
        raise ValueError(f'unknown port {port!r}')
    out, err = apply(src, m)
    if out is None:
        raise ValueError(f'mutant {port} invalid: {err}')
    return out


def valid_port(port) -> bool:
    if port == 'canonical':
        return True
    if isinstance(port, str) and port.startswith(FIX_PREFIX):
        from fuzz.legacy_switches import ORDER
        return port[len(FIX_PREFIX):] in ORDER
    from mutations.catalog import MUTANTS
    return isinstance(port, str) and any(m['id'] == port for m in MUTANTS)


def _work(req: dict) -> dict:
    from fuzz.legacy_switches import build_shadow, canonical, key, sha256_text
    port = req.get('port', 'canonical')
    if not valid_port(port):
        raise ValueError(f'unknown port {port!r}')
    base = port_source(port)
    built_in = fix_base_switches(port)
    if built_in:
        # A FIX- release is canonical + built_in; its shadow for switches S is canonical +
        # (built_in | S), so no patch is ever applied twice.
        with open(INVOICE_PY, encoding='utf-8') as f:
            origin = f.read()
    mods: dict[str, tuple] = {}
    shadows: dict[str, dict] = {}
    results = []
    for job in req['jobs']:
        sw = canonical(job.get('switches') or [])
        k = key(sw)
        if k not in mods:
            if built_in:
                src, err = build_shadow(origin, canonical(set(built_in) | set(sw)))
            else:
                src, err = build_shadow(base, sw)
            mod = None
            if src is not None:
                mod = types.ModuleType('shadow_' + k.replace('+', '_'))
                mod.__file__ = INVOICE_PY
                try:
                    exec(compile(src, f'<shadow {k}>', 'exec'), mod.__dict__)
                except Exception as e:  # noqa: BLE001
                    mod, err = None, f'compile: {type(e).__name__}: {e}'
            mods[k] = (mod, err)
            shadows[k] = {'switches': list(sw), 'sha256': sha256_text(src) if src else None, 'error': err}
        mod, err = mods[k]
        if mod is None:
            results.append({'id': job['id'], 'key': k, 'lines': None, 'error': f'SHADOW_INVALID: {err}'})
            continue
        try:
            lines = list(mod.process(list(job['records'])))
            results.append({'id': job['id'], 'key': k, 'lines': lines, 'error': None})
        except Exception as e:  # noqa: BLE001
            results.append({'id': job['id'], 'key': k, 'lines': None, 'error': f'{type(e).__name__}: {e}'})
    return {'port': port, 'port_sha256': sha256_text(base), 'shadows': shadows, 'results': results}


def run_variants(jobs: list[dict], port: str = 'canonical', timeout: int = WORKER_TIMEOUT_SEC) -> dict:
    """Parent side: run jobs in a fresh isolated process. Never raises on worker failure."""
    from fuzz.legacy_switches import canonical
    if not valid_port(port):
        raise ValueError(f'unknown port {port!r}')
    for j in jobs:
        canonical(j.get('switches') or [])  # validate ids before starting anything
    env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'PATH', 'TEMP', 'TMP')}
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    payload = json.dumps({'port': port, 'jobs': jobs})
    try:
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'fuzz', 'shadow_worker.py')],
                           input=payload, capture_output=True, text=True, encoding='utf-8',
                           timeout=timeout, cwd=ROOT, env=env)
        if r.returncode != 0:
            raise RuntimeError(f'worker exit {r.returncode}: {r.stderr.strip()[-300:]}')
        return json.loads(r.stdout)
    except (subprocess.TimeoutExpired, RuntimeError, ValueError) as e:
        msg = f'WORKER_ERROR: {type(e).__name__}: {str(e)[:300]}'
        return {'port': port, 'port_sha256': None, 'shadows': {}, 'worker_error': msg,
                'results': [{'id': j['id'], 'key': None, 'lines': None, 'error': msg} for j in jobs]}


def main() -> int:
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)  # -I removed it on purpose; add only the project root
    req = json.loads(sys.stdin.buffer.read().decode('utf-8'))  # -I ignores PYTHONIOENCODING
    out = _work(req)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
