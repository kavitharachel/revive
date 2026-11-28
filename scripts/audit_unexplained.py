"""
Attribution audit: for every non-MATCH case in a fuzz report, regenerate the
input (deterministic seed) and check that at least one discrepancy-register
rule explains it. Python-only; uses the verdict recorded by the real run.

  python scripts\\audit_unexplained.py evidence\\fuzz-adversarial-s2026-n1000-stop-none-r2.json
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from fuzz.explain import explain  # noqa: E402
from fuzz.generator import make_case  # noqa: E402
from fuzz.oracle import load_module, run_python  # noqa: E402


def main(path: str) -> int:
    with open(path, encoding='utf-8') as f:
        rep = json.load(f)
    mod = load_module()
    by_verdict = collections.defaultdict(collections.Counter)
    unexplained = []
    for fc in rep['failing_cases']:
        idx, verdict = fc['index'], fc['verdict']
        case = make_case(rep['seed'], idx, rep['profile'], rep.get('strategy'))
        py = run_python(mod, case['records'])
        e = explain(case['records'], {'verdict': verdict, 'python_lines': py['lines']})
        rules = sorted({r['rule'] for r in e['rules']})
        by_verdict[verdict][('+'.join(rules)) or 'NONE'] += 1
        if not rules:
            unexplained.append({'index': idx, 'verdict': verdict})
    out = {'source': os.path.relpath(path, ROOT), 'failing_cases': len(rep['failing_cases']),
           'unexplained': unexplained,
           'rules_by_verdict': {v: dict(c.most_common()) for v, c in by_verdict.items()}}
    print(json.dumps(out, indent=1))
    return 1 if unexplained else 0


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main(sys.argv[1]))
