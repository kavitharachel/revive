#!/usr/bin/env python3
"""Build the static REPLAY site (GitHub Pages) from recorded evidence.

Written by Claude Code (2026-12-01) as a presentation artefact; it adds no engine behaviour.
It copies an allowlist of genuine evidence files into ``site/``, writes ``site/data/revive-data.js``
(the page's data, so the page also works from ``file://``), a manifest with SHA-256 of every
file, and a deterministic zip bundle. It never runs the engine and never invents a value: every
number on the page is computed in the browser from these files.

The build FAILS if any copied file contains an absolute user path or a home-directory pattern.

    python scripts/build_site.py            # writes site/data, site/evidence, site/downloads
    python scripts/build_site.py --check    # verify the committed output is up to date
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'site')

RESULTS = {
    # full decks re-run on the current code, 2026-12-03 (same headline counts as the 2026-11-28/29 runs)
    'cobol-python': 'evidence/challenge-results-20261203T051354Z.json',
    'js-python': 'evidence/challenge-results-js-python-20261203T050842Z.json',
}
BENCHMARKS = {
    'cobol-python': 'evidence/benchmark-discovery-cobol-python-20261129T015440Z.json',
    'js-python': 'evidence/benchmark-discovery-js-python-20261128T134436Z.json',
}
LEDGERS = {
    'cobol-python': 'evidence/declared-fixes-ledger.json',
    'js-python': 'pairs/js_pricing/ledger.json',
}
E2E = 'evidence/e2e-20261203T045916Z.json'
CASEFILE_GLOB = 'evidence/casefiles/*.json'

# Public extras (2026-12-03): the sections that mirror the local app. Repair-loop runs and hold-out pair files are
# added from the files these name. Extras may contain machine paths (hook records, payloads); they are published
# only as REDACTED copies, marked in the manifest. The sources above stay strict: a path there fails the build.
FEATURED = 'evidence/challenge-results-mcp-20261202T143623Z-card-15-s2026-cobol-python.json'
COURT_RUN = 'evidence/court-cobol-python-20261202T040853Z.json'
REPAIR_AUDIT = 'evidence/repair-audit-20261202T124207Z.json'
HOLDOUT_SUMMARY = 'evidence/k6-holdout-summary-20261202T123252Z.json'
# first native fileEdited firing (2026-12-02, already committed). Later hook runs stay local (privacy decision
# 2026-12-03) and are not listed, because the Pages CI must rebuild the site from committed files only.
HOOK_RUNS = ['evidence/hook-runs/hook-20261202T043231Z-kiro-hook.json']
K2_SAMPLE = 'docs/reviews/K2-payload-sample.json'
K2_BLOCK = 'docs/reviews/K2-native-block-record.json'
REDACTION_NOTE = ('Redacted copy: absolute user-home paths replaced by <home>, AppData folders by <appdata>, the local '
                  'user name by <user>. All other bytes unchanged. sha256 is of the original local file; '
                  'published_sha256 is of this copy.')

# Anything that looks like a machine-specific path or a personal identifier blocks the build.
# The current OS user name is added at run time, so no name is written in this file. On CI
# runners the account is a generic service user ("runner"), which is not personal and is also an
# ordinary English word, so the name check applies only outside CI; the path patterns always apply.
_ME = '' if os.environ.get('CI') else re.escape(os.environ.get('USERNAME') or os.environ.get('USER') or '')
LEAK = re.compile(r'(?i)([a-z]:[\\/]+users[\\/])|(/home/[a-z])|(/users/[a-z])|appdata[\\/]+(local|roaming)'
                  + (r'|\b' + _ME + r'\b' if len(_ME) >= 4 else ''))


_REDACT = [(re.compile(r'(?i)[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+[^\\/"\s]+'), '<home>'),
           (re.compile(r'(?i)appdata(?:\\\\|\\|/)+(?:local|roaming)'), '<appdata>')]
if len(_ME) >= 4:
    _REDACT.append((re.compile(r'(?i)\b' + _ME + r'\b'), '<user>'))


def redact(text: str) -> str:
    for rx, sub in _REDACT:
        text = rx.sub(sub, text)
    return text


def rel(p: str) -> str:
    return p.replace('\\', '/')


def sources() -> list[str]:
    files = list(RESULTS.values()) + list(BENCHMARKS.values()) + list(LEDGERS.values()) + [E2E]
    files += sorted(rel(os.path.relpath(p, ROOT)) for p in glob.glob(os.path.join(ROOT, CASEFILE_GLOB)))
    return files


def extra_sources() -> list[str]:
    files = [FEATURED, COURT_RUN, REPAIR_AUDIT, HOLDOUT_SUMMARY] + HOOK_RUNS + [K2_SAMPLE, K2_BLOCK]
    audit = json.loads(read(REPAIR_AUDIT).decode('utf-8'))
    files += [p['recorded_run'] for p in audit.get('pairs', []) if p.get('recorded_run')]
    summ = json.loads(read(HOLDOUT_SUMMARY).decode('utf-8'))
    files += sorted((summ.get('files') or {}).values())
    return list(dict.fromkeys(files))


def read(path: str) -> bytes:
    with open(os.path.join(ROOT, path), 'rb') as f:
        return f.read()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git_head() -> str:
    try:
        return subprocess.run(['git', 'rev-parse', '--short', 'HEAD'], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return 'unknown'


def build_outputs() -> dict[str, bytes]:
    """Return {site-relative path: bytes} for every generated file."""
    out: dict[str, bytes] = {}
    manifest = []
    raw: dict[str, bytes] = {}
    for p in sources():
        b = read(p)
        m = LEAK.search(b.decode('utf-8', 'replace'))
        if m:
            raise SystemExit(f'refusing to publish {p}: contains a machine-specific path ({m.group(0)!r})')
        raw[p] = b
        out['evidence/' + p] = b
        manifest.append({'path': p, 'bytes': len(b), 'sha256': sha(b)})

    for p in extra_sources():
        if p in raw:
            continue
        b = read(p)
        pb = redact(b.decode('utf-8')).encode('utf-8')
        m = LEAK.search(pb.decode('utf-8', 'replace'))
        if m:
            raise SystemExit(f'refusing to publish {p}: still contains a machine-specific path after redaction ({m.group(0)!r})')
        raw[p] = pb
        out['evidence/' + p] = pb
        row = {'path': p, 'bytes': len(b), 'sha256': sha(b)}
        if pb != b:
            row.update({'redacted': True, 'published_bytes': len(pb), 'published_sha256': sha(pb), 'redaction': REDACTION_NOTE})
        manifest.append(row)

    def j(p):
        return json.loads(raw[p].decode('utf-8'))

    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)
    from engine import copilot_fallback as cf   # deterministic, reads only the documents passed in; no model
    from engine import court                     # from_case_file is pure: the same case file gives the same record
    import frozen_experiment_report as fer       # read-only K6 report (project level, outside engine/)

    casefiles = {p.rsplit('/', 1)[-1]: j(p) for p in raw if p.startswith('evidence/casefiles/')}
    featured_id = FEATURED.rsplit('/', 1)[-1][:-len('.json')]
    qa_docs = {featured_id: (j(FEATURED), FEATURED)}
    qa_docs.update({n[:-len('.json')]: (d, 'evidence/casefiles/' + n) for n, d in sorted(casefiles.items())})
    holdout = fer.results(os.path.join(ROOT, 'evidence'))
    if holdout.get('summary_path') != HOLDOUT_SUMMARY:
        raise SystemExit(f'HOLDOUT_SUMMARY is stale: the newest summary is {holdout.get("summary_path")}')
    audit = j(REPAIR_AUDIT)

    data = {
        'schema': 'revive.site/1',
        'mode': 'REPLAY',
        'note': 'Recorded evidence from local runs. Nothing on this page executes the legacy program or the port.',
        'pairs': {pid: j(p) for pid, p in RESULTS.items()},
        'benchmarks': {pid: j(p) for pid, p in BENCHMARKS.items()},
        'ledgers': {pid: j(p) for pid, p in LEDGERS.items()},
        'casefiles': {p.rsplit('/', 1)[-1]: j(p) for p in raw if p.startswith('evidence/casefiles/')},
        'e2e': j(E2E),
        'featured': j(FEATURED),
        'court_records': {n: court.from_case_file(d) for n, d in casefiles.items()},
        'court_run': j(COURT_RUN),
        'copilot': {
            'label': cf.LABEL, 'questions': cf.QUESTIONS, 'intents': [[q, list(w)] for q, w in cf.INTENTS],
            'refusal': ('I can only answer five fixed questions from stored evidence: '
                        + '; '.join(f'{q} {t}' for q, t in cf.QUESTIONS.items())),
            'answers': {rid: {q: cf.answer_doc(q, d, rid, path) for q in cf.QUESTIONS} for rid, (d, path) in qa_docs.items()},
            'source': 'engine/copilot_fallback.py answer_doc(), run by scripts/build_site.py over the evidence files below',
        },
        'repair': {'audit': audit, 'loops': {p['pair']: j(p['recorded_run']) for p in audit.get('pairs', []) if p.get('recorded_run')}},
        'holdout': holdout,
        'kiro': {'hook_runs': {p: j(p) for p in HOOK_RUNS}, 'k2_sample': j(K2_SAMPLE), 'k2_block': j(K2_BLOCK)},
        'manifest': manifest,
        'source_paths': {'results': RESULTS, 'benchmarks': BENCHMARKS, 'ledgers': LEDGERS, 'e2e': E2E,
                         'featured': FEATURED, 'court_run': COURT_RUN, 'repair_audit': REPAIR_AUDIT,
                         'holdout_summary': HOLDOUT_SUMMARY, 'hook_runs': HOOK_RUNS, 'k2_sample': K2_SAMPLE,
                         'k2_block': K2_BLOCK},
    }
    body = json.dumps(data, sort_keys=True, ensure_ascii=False)
    m = LEAK.search(body)
    if m:
        raise SystemExit(f'refusing to publish site data: contains a machine-specific path ({m.group(0)!r})')
    js = ('// Generated by scripts/build_site.py from recorded evidence. Do not edit by hand.\n'
          'window.REVIVE_DATA = ' + body + ';\n')
    out['data/revive-data.js'] = js.encode('utf-8')

    man = {'schema': 'revive.evidence-manifest/1', 'files': manifest,
           'how_to_verify': 'sha256sum each file and compare; re-run with: python scripts/challenge_all.py '
                            '(COBOL pair) and python scripts/challenge_all.py --pair js-python',
           'redacted_files': 'Entries with "redacted": true are published as redacted copies: compare published_sha256 '
                             'with the copy in this bundle; sha256 refers to the original local file. ' + REDACTION_NOTE}
    man_b = json.dumps(man, indent=2, sort_keys=True).encode('utf-8')
    out['evidence/MANIFEST.json'] = man_b

    def entry(name: str) -> zipfile.ZipInfo:
        # Byte-identical on every OS: stored (deflate bytes differ between zlib builds), fixed
        # date, and a fixed "made by" system and permissions (ZipInfo otherwise records the host OS).
        zi = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_STORED
        zi.create_system = 3
        zi.external_attr = 0o100644 << 16
        return zi

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:
        for p in sorted(raw):
            z.writestr(entry('revive-evidence/' + p), raw[p])
        z.writestr(entry('revive-evidence/MANIFEST.json'), man_b)
    out['downloads/revive-evidence-bundle.zip'] = buf.getvalue()
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true', help='fail if site/ differs from a fresh build')
    a = ap.parse_args()
    outs = build_outputs()
    stale = []
    for p, b in outs.items():
        dest = os.path.join(SITE, p)
        cur = open(dest, 'rb').read() if os.path.exists(dest) else None
        if cur != b:
            stale.append(p)
            if not a.check:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with open(dest, 'wb') as f:
                    f.write(b)
    if a.check:
        print('site up to date' if not stale else f'STALE: {stale}')
        return 1 if stale else 0
    print(f'built {len(outs)} files ({len(stale)} changed) at commit {git_head()}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
