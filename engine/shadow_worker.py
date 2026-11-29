"""
Isolated runner for a target port and its legacy shadows, for ANY migration pair whose target is
Python (moved from fuzz/shadow_worker.py; logic unchanged).

Parent: run_variants(pair_id, jobs, port) starts `python -I engine/shadow_worker.py` with a
minimal environment, sends JSON on stdin, reads JSON from stdout, enforces a timeout.
Child: resolves the pair from engine/pairs.py (catalogue ids only - never code from the request),
builds each shadow with the pair's SwitchSet and calls the port's `process(records)`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import types

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
WORKER_TIMEOUT_SEC = 120


def _work(req: dict) -> dict:
    from engine.pairs import get_pair
    from engine.switchset import sha256_text
    pair = get_pair(req['pair'])
    ss = pair.switches
    port = req.get('port', 'canonical')
    if not pair.valid_port(port):
        raise ValueError(f'unknown port {port!r}')
    base = pair.port_source(port)
    built_in = pair.fix_base(port)
    origin = pair.origin_source() if built_in else None
    mods: dict[str, tuple] = {}
    shadows: dict[str, dict] = {}
    results = []
    for job in req['jobs']:
        sw = ss.canonical(job.get('switches') or [])
        k = ss.key(sw)
        if k not in mods:
            if built_in:
                # A FIX- release is canonical + built_in; its shadow for switches S is canonical +
                # (built_in | S), so no patch is ever applied twice.
                src, err = ss.build_shadow(origin, ss.canonical(set(built_in) | set(sw)))
            else:
                src, err = ss.build_shadow(base, sw)
            mod = None
            if src is not None:
                mod = types.ModuleType('shadow_' + k.replace('+', '_'))
                mod.__file__ = os.path.join(ROOT, pair.port_file)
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


def run_variants(pair_id: str, jobs: list[dict], port: str = 'canonical', timeout: int = WORKER_TIMEOUT_SEC) -> dict:
    """Parent side: run jobs in a fresh isolated process. Never raises on worker failure."""
    from engine.pairs import get_pair
    pair = get_pair(pair_id)
    if not pair.valid_port(port):
        raise ValueError(f'unknown port {port!r}')
    for j in jobs:
        pair.switches.canonical(j.get('switches') or [])  # validate ids before starting anything
    env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'PATH', 'TEMP', 'TMP')}
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONDONTWRITEBYTECODE'] = '1'
    payload = json.dumps({'pair': pair_id, 'port': port, 'jobs': jobs})
    try:
        r = subprocess.run([sys.executable, '-I', os.path.join(ROOT, 'engine', 'shadow_worker.py')],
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
    req = json.loads(sys.stdin.buffer.read().decode('utf-8'))
    out = _work(req)
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
