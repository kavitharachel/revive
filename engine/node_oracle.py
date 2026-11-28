"""
Legacy JavaScript oracle: runs the REAL legacy .js file under Node.js (engine/node_runner.js).

One persistent `node` process per oracle; every request runs in a fresh vm context with a timeout
(see node_runner.js). Same result shape as the COBOL oracle: {'lines', 'error'}.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
RUNNER = os.path.join(ROOT, 'engine', 'node_runner.js')
REQUEST_TIMEOUT_SEC = 10


def node_path() -> str | None:
    return shutil.which('node')


def node_version() -> str:
    n = node_path()
    if not n:
        return 'unavailable'
    try:
        return subprocess.run([n, '--version'], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f'unavailable ({type(e).__name__})'


class NodeOracle:
    def __init__(self, legacy_file: str, entry: str):
        path = os.path.abspath(legacy_file)
        if not path.startswith(ROOT + os.sep) or not os.path.isfile(path):
            raise ValueError('legacy file must be a file inside the repository')
        node = node_path()
        if not node:
            raise RuntimeError('Node.js is not installed (needed to run the legacy JavaScript)')
        env = {k: v for k, v in os.environ.items() if k.upper() in ('SYSTEMROOT', 'PATH', 'TEMP', 'TMP')}
        self.proc = subprocess.Popen([node, RUNNER, path, entry], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.DEVNULL, text=True, encoding='utf-8', cwd=ROOT, env=env,
                                     bufsize=1)
        self.runs = 0

    def run(self, records: list[str]) -> dict:
        self.runs += 1
        req = {'id': self.runs, 'records': list(records)}
        try:
            self.proc.stdin.write(json.dumps(req) + '\n')
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
            if not line:
                return {'lines': None, 'error': 'node runner stopped'}
            rep = json.loads(line)
        except (OSError, ValueError) as e:
            return {'lines': None, 'error': f'node runner failed: {type(e).__name__}: {e}'}
        return {'lines': rep.get('lines'), 'error': rep.get('error')}

    def close(self) -> None:
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
