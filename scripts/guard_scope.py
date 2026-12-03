#!/usr/bin/env python3
"""PreToolUse guard: block writes to protected REVIVE files. Exit code 2 = block, 0 = allow.

Reads the hook payload (JSON) on stdin, collects every path-like value and every command string,
and refuses the call if any target is protected (requirements.md INV-1) or outside the repository.
Fail closed: an unreadable payload, or a write tool with no path we can read, is blocked.

STATUS: the real Kiro PreToolUse payload format has NOT been observed on this machine (the Kiro IDE
is not installed). The parser therefore accepts any JSON shape. Replace the guesses with the real
format once docs/reviews/K2-payload-sample.json has been captured by a logging hook.
"""
from __future__ import annotations

import fnmatch
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PROTECTED = [
    'cobol/invoice.cob', 'cobol/invoice.exe', 'python/invoice.py', 'fuzz/legacy_switches.py',
    'pairs/js_pricing/legacy/**', 'pairs/js_pricing/golden/**', 'golden/**', 'evidence/casefiles/**',
    'evidence/declared-fixes-ledger.json', 'pairs/js_pricing/ledger.json',
    'engine/verdict.py', 'engine/replay.py', 'engine/discover.py',
]
PATH_KEYS = re.compile(r'(path|file|target|dest|uri)', re.I)
WRITE_WORDS = re.compile(r'(write|edit|replace|append|create|delete|remove|move|rename|patch|shell|bash|exec|command)', re.I)
# A redirect writes a file, except descriptor duplication such as 2>&1, >&2, *>&1 or 2>&- (no file is written).
# `>&word` with a non-digit word still counts (bash writes stdout+stderr to that file).
REDIRECT = r'>>?(?!&\s*[0-9-])'
CMD_WRITE = re.compile(r'(' + REDIRECT + r'|\bSet-Content\b|\bAdd-Content\b|\bOut-File\b|\bRemove-Item\b|\bMove-Item\b|\bCopy-Item\b|'
                       r'\brm\b|\bdel\b|\bmv\b|\bcp\b|\bsed\b|\btee\b|git\s+(checkout|restore|reset|clean))', re.I)


def _norm(p: str) -> str:
    p = p.replace('\\', '/').strip().strip('"\'')
    if re.match(r'^[A-Za-z]:/', p) or p.startswith('/'):
        try:
            rel = os.path.relpath(p, ROOT).replace('\\', '/')
        except ValueError:
            return '../' + p
        return rel
    return os.path.normpath(p).replace('\\', '/')


def is_protected(rel: str) -> bool:
    if rel.startswith('../') or rel == '..':
        return True  # outside the repository
    if any(fnmatch.fnmatch(rel, pat) for pat in PROTECTED):
        return True
    if rel.startswith('evidence/') and os.path.exists(os.path.join(ROOT, rel)):
        return True  # existing evidence is never rewritten; new files are fine
    return False


def _walk(obj, key=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _walk(v, str(k))
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v, key)
    elif isinstance(obj, str):
        yield key, obj


def decide(payload) -> tuple[int, str]:
    if not isinstance(payload, (dict, list)):
        return 2, 'blocked: payload is not a JSON object'
    strings = list(_walk(payload))
    names = ' '.join(v for k, v in strings if re.search(r'(tool|name)', k, re.I))
    is_write = bool(WRITE_WORDS.search(names)) or not names
    targets = [v for k, v in strings if PATH_KEYS.search(k) and v and len(v) < 500]
    commands = [v for k, v in strings if re.search(r'(command|script|cmd)', k, re.I)]
    for t in targets:
        rel = _norm(t)
        if is_write and is_protected(rel):
            return 2, f'blocked: {rel} is protected or outside the repository'
    for c in commands:
        if CMD_WRITE.search(c):
            low = c.replace('\\', '/')
            for pat in PROTECTED:
                stem = pat.rstrip('*').rstrip('/')
                if stem and stem in low:
                    return 2, f'blocked: command touches protected path {stem}'
            if re.search(r'evidence/(?!challenge-results-mcp|hook-runs)', low) and re.search(r'(' + REDIRECT + r'|Set-Content|Remove-Item|\brm\b|\bdel\b|\bmv\b)', c):
                return 2, 'blocked: command may rewrite existing evidence'
    if is_write and not targets and not commands:
        return 2, 'blocked: write-type tool call with no readable target (fail closed)'
    return 0, 'allowed'


def capture_dir(argv: list[str]) -> str | None:
    """Payload capture is OFF unless asked for: `--capture` (default folder in the system temp dir) or
    `--capture-dir DIR`. A folder inside the guarded repository is refused, so running the guard never
    changes the repository (or a fixture copy of it) that it inspects."""
    d = None
    if '--capture-dir' in argv:
        i = argv.index('--capture-dir')
        d = argv[i + 1] if i + 1 < len(argv) else None
    elif '--capture' in argv:
        import tempfile
        d = os.path.join(tempfile.gettempdir(), 'revive-hook-payloads')
    if not d:
        return None
    d = os.path.abspath(d)
    try:
        inside = os.path.commonpath([os.path.normcase(d), os.path.normcase(ROOT)]) == os.path.normcase(ROOT)
    except ValueError:      # different drives: outside the repository
        inside = False
    return None if inside else d


def _capture(d: str | None, raw: str, code: int, why: str) -> None:
    """Keep the raw payload the hook really received, so its format can be checked later.
    Only into a folder outside the repository; a failure to log never changes the decision."""
    if not d:
        return
    try:
        import datetime
        os.makedirs(d, exist_ok=True)
        utc = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        with open(os.path.join(d, f'payload-{utc}.json'), 'w', encoding='utf-8') as f:
            json.dump({'utc': utc, 'exit_code': code, 'decision': why, 'raw_stdin': raw[:20000]}, f, indent=2)
    except Exception:  # noqa: BLE001
        pass


def main(argv: list[str] | None = None) -> int:
    cap = capture_dir(sys.argv[1:] if argv is None else argv)
    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except Exception:  # noqa: BLE001
        code, why = 2, 'blocked: unreadable hook payload (fail closed)'
    else:
        code, why = decide(payload)
    _capture(cap, raw, code, why)
    print(why, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == '__main__':
    sys.exit(main())
