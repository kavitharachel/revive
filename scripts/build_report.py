"""
Build evidence/report.json and evidence/report.html from saved evidence files.

  python scripts\\build_report.py

Nothing is executed except SHA-256 hashing and `cobc --version`. Every number
is copied from an evidence file whose path is recorded next to it. Sections are
marked OBSERVED (produced by a real run) or INFERRED (human/engineering
judgement, e.g. discrepancy classification). Older report.json/html files are
kept as report-<n>.json/html; nothing is deleted.
"""
from __future__ import annotations

import datetime as dt
import glob
import hashlib
import html
import json
import os
import shutil
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from fuzz.explain import RULES  # noqa: E402
from fuzz.oracle import cobc_version  # noqa: E402

EV = os.path.join(ROOT, 'evidence')


def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def latest(pattern, pred=lambda d: True):
    """Best file by content, never mtime (B1; see fuzz/evidence_select.py)."""
    from fuzz.evidence_select import select
    p, d = select(glob.glob(os.path.join(EV, pattern)),
                  sha(os.path.join(ROOT, 'python', 'invoice.py')), pred)
    return (os.path.relpath(p, ROOT), d) if p else (None, None)


def fuzz_section(pattern):
    path, d = latest(pattern, lambda d: d.get('stop_reason') == 'completed')
    if not d:
        return None
    return {'source': path, 'observed': True, 'profile': d.get('profile'), 'seed': d.get('seed'),
            'comparisons': d.get('executed_comparisons'), 'verdicts': d.get('verdict_counts'),
            'passed': d.get('passed'), 'failed': d.get('failed'), 'duration_seconds': d.get('duration_seconds'),
            'min_free_mb_seen': d.get('min_free_mb_seen'), 'accounting': d.get('accounting'),
            'invoice_py_sha256': (d.get('hashes_sha256') or {}).get('python/invoice.py'),
            'reproduce': d.get('reproduce')}


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    files = {p: os.path.join(ROOT, *p.split('/')) for p in
             ['cobol/invoice.cob', 'cobol/invoice.exe', 'python/invoice.py', 'server.py', 'ui/seance.html']
             + [f'golden/output_{s}.txt' for s in ('basic', 'edge', 'invalid', 'rounding')]}
    hashes = {k: sha(v) for k, v in files.items() if os.path.isfile(v)}
    cur_py = hashes.get('python/invoice.py')

    tpath, tests = latest('test-results-*.json')
    mpath, muts = latest('mutations-*.json', lambda d: d.get('stop_reason') == 'completed')
    dpath, demo = latest('demo-signature-*.json')
    canon = lambda d: d.get('port') == 'canonical' and d.get('stop_reason') == 'completed'  # noqa: E731
    cf = {}
    for prof in ('valid', 'adversarial'):
        cp, cd = latest(f'counterfactual-{prof}-s2026-n1000*.json', canon)
        cf[prof] = cd and {'observed': True, 'source': cp, 'executed': cd.get('executed'),
                           'forensic_verdicts': cd.get('forensic_verdicts'), 'proof_counts': cd.get('proof_counts'),
                           'causal_rule_counts': cd.get('causal_rule_counts'),
                           'detector_agreement': cd.get('detector_agreement'), 'accounting': cd.get('accounting'),
                           'duration_seconds': cd.get('duration_seconds'),
                           'invoice_py_sha256': (cd.get('hashes_sha256') or {}).get('python/invoice.py'),
                           'reproduce': cd.get('reproduce')}
    np_, nd = latest('counterfactual-negative-control-*.json', lambda d: d.get('stop_reason') == 'completed')
    cf['negative_control'] = nd and {'observed': True, 'source': np_, 'count': nd.get('count'),
                                     'summary': nd.get('summary'),
                                     'mutants': [{k: m.get(k) for k in ('id', 'name', 'verdicts', 'port_defect_cases',
                                                                        'hidden_by_input_rules', 'caught')}
                                                 for m in nd.get('mutants', [])],
                                     'invoice_py_sha256': (nd.get('hashes_sha256') or {}).get('python/invoice.py'),
                                     'reproduce': nd.get('reproduce')}
    cases = []
    for p in sorted(glob.glob(os.path.join(EV, 'casefiles', 'case-*.json'))):
        c = load(p)
        cases.append({'source': os.path.relpath(p, ROOT), 'label': c.get('label'), 'port': c.get('port'),
                      'verdict': c.get('verdict'), 'proof': c['counterfactual']['proof'],
                      'causal_rules': c['counterfactual']['causal_rules'], 'generated_utc': c.get('generated_utc')})
    cf['case_files'] = cases
    targeted = []
    for p in sorted(glob.glob(os.path.join(EV, 'fuzz-adversarial-*-s2026-n20-*.json'))):
        d = load(p)
        targeted.append({'source': os.path.relpath(p, ROOT), 'strategy': d.get('strategy'),
                         'verdicts': d.get('verdict_counts'), 'stop_reason': d.get('stop_reason'),
                         'invoice_py_sha256': (d.get('hashes_sha256') or {}).get('python/invoice.py')})

    report = {
        'title': 'REVIVE: The Séance Engine — verification report',
        'generated_at': now, 'generator': 'scripts/build_report.py',
        'environment': {'python': sys.version.split()[0], 'cobc': cobc_version()},
        'hashes_sha256_now': hashes,
        'tests': {'observed': True, 'source': tpath, 'totals': tests and tests.get('totals'),
                  'files': tests and [{k: r.get(k) for k in ('file', 'status', 'summary', 'seconds')} for r in tests['files']],
                  'protected_changed': tests and tests.get('protected_changed'), 'utc': tests and tests.get('utc')},
        'fuzz': {'valid': fuzz_section('fuzz-valid-s2026-n1000-*.json'),
                 'adversarial': fuzz_section('fuzz-adversarial-s2026-n1000-*.json'),
                 'targeted_runs': targeted},
        'mutations': muts and {'observed': True, 'source': mpath, 'corpus': muts.get('corpus'),
                               'counts': muts.get('counts'), 'score': muts.get('mutation_score'),
                               'invoice_py_sha256': muts.get('invoice_py_sha256'),
                               'mutants': [{k: m.get(k) for k in ('id', 'family', 'name', 'status', 'killed_by_golden',
                                                                  'fuzz_cases_killing', 'footer_cases_killing',
                                                                  'contracts_failed', 'expected_equivalent')}
                                           for m in muts.get('mutants', [])],
                               'reproduce': muts.get('reproduce')},
        'counterfactual': cf,
        'demo': demo and {'observed': True, 'source': dpath, 'found': demo.get('found'),
                          'duration_seconds': demo.get('duration_seconds'), 'cobol_runs': demo.get('cobol_runs'),
                          'steps': [{k: v for k, v in s.items() if k not in ('cobol_output', 'flawed_output')}
                                    for s in demo.get('steps', [])],
                          'reproduce': demo.get('reproduce')},
        'discrepancies': {'inferred': True, 'note': 'Classification and decisions are engineering judgement '
                          'based on observed runs; see evidence/discrepancy-register.md and docs/CHANGES-phaseA.md.',
                          'rules': RULES},
        'staleness': {'note': 'Evidence produced with a different invoice.py hash than today is flagged.',
                      'current_invoice_py': cur_py},
        'limitations': [
            'Agreement is shown only for executed, seeded cases; it is not a proof of equivalence.',
            'Evidence files written before the PY_REJECT split (2026-11-15) count intended RecordFormatError '
            'refusals under PY_CRASH; the latest runs separate them.',
            'D2, D3, D4, D5, D6 remain intentional differences (COBOL defects not copied).',
            'D3 inputs have no complete COBOL reference output (COBOL stops with status 46); only the lines '
            'COBOL wrote before stopping can be compared (PARTIAL_PROVEN / NO_ORACLE).',
            'NUMVAL_LENIENT approximates GnuCOBOL NUMVAL; it is credited only on a byte-exact match '
            '(REFUSAL_ONLY cases are refusals whose hidden behaviour was not reproduced).',
            'Counterfactual proof covers the switches D2, D4, D4b/D6, D5, D7/D8. A seeded flaw that edits a '
            "switch's patch point is UNRESOLVED (M19, M21), never approved.",
            'Kiro IDE is not installed here; the hook file was not seen firing. scripts/hook_verify.py was run '
            'manually (evidence/hook-runs/; the trigger label records who ran it).',
            'Official 2026 hackathon rules page returned HTTP 403; requirements are unverified.',
        ],
        'reproduce': ['python scripts\\verify_all.py', 'python fuzz\\run_fuzz.py --profile valid --count 1000 --stop-on none',
                      'python fuzz\\run_fuzz.py --profile adversarial --count 1000 --stop-on none',
                      'python mutations\\run_mutations.py --seed 2026 --valid 300 --adversarial 300 --tag phaseA',
                      'python fuzz\\demo.py',
                      'python scripts\\counterfactual_audit.py --profile valid --count 1000',
                      'python scripts\\counterfactual_audit.py --profile adversarial --count 1000',
                      'python scripts\\counterfactual_negative_control.py --count 300',
                      'python scripts\\verify_verdict.py evidence\\casefiles\\<bundle>.json',
                      'python scripts\\build_report.py'],
    }

    # keep older reports
    for ext in ('json', 'html'):
        cur = os.path.join(EV, f'report.{ext}')
        if os.path.exists(cur):
            n = 1
            while os.path.exists(os.path.join(EV, f'report-{n}.{ext}')):
                n += 1
            shutil.copy2(cur, os.path.join(EV, f'report-{n}.{ext}'))
    with open(os.path.join(EV, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    with open(os.path.join(EV, 'report.html'), 'w', encoding='utf-8') as f:
        f.write(render_html(report))
    print('wrote evidence/report.json and evidence/report.html')
    return 0


def render_html(r: dict) -> str:
    e = lambda x: html.escape(str(x))  # noqa: E731
    cur = r['staleness']['current_invoice_py']
    stale = lambda h: ' <b class="bad">(older invoice.py)</b>' if h and h != cur else ''  # noqa: E731
    rows = lambda pairs: ''.join(f'<tr><td>{e(a)}</td><td>{b}</td></tr>' for a, b in pairs)  # noqa: E731
    t = r['tests']
    out = [f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{e(r["title"])}</title>
<style>body{{font-family:Georgia,serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#222}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.2rem;font-size:.85rem}}td,th{{border:1px solid #ccc;padding:.3rem .5rem;text-align:left;vertical-align:top}}
code{{font-size:.8rem}}.ok{{color:#176}}.bad{{color:#a22}}.tag{{font:bold .7rem monospace;padding:.1rem .4rem;border:1px solid}}</style></head><body>
<h1>{e(r["title"])}</h1><p>Generated {e(r["generated_at"])} by <code>{e(r["generator"])}</code>.
Python {e(r["environment"]["python"])} · {e(r["environment"]["cobc"])}</p>
<p><span class="tag">OBSERVED</span> = copied from a real run's evidence file (path shown).
<span class="tag">INFERRED</span> = engineering judgement.</p>''']
    out.append(f'<h2>Tests <span class="tag">OBSERVED</span></h2><p>Source: <code>{e(t["source"])}</code> ({e(t["utc"])})'
               f' — totals {e(t["totals"])}; protected files changed: {e(t["protected_changed"])}</p><table><tr><th>File</th><th>Status</th><th>Summary</th></tr>')
    for f in t['files'] or []:
        out.append(f'<tr><td>{e(f["file"])}</td><td class="{"ok" if f["status"] == "PASS" else "bad"}">{e(f["status"])}</td><td>{e(f["summary"])}</td></tr>')
    out.append('</table><h2>Differential fuzzing <span class="tag">OBSERVED</span></h2><table><tr><th>Run</th><th>Matched</th><th>Verdicts</th><th>Source</th></tr>')
    for k in ('valid', 'adversarial'):
        f = r['fuzz'][k]
        if f:
            out.append(f'<tr><td>{k} (seed {e(f["seed"])})</td><td>{e(f["passed"])}/{e(f["comparisons"])}</td><td>{e(f["verdicts"])}</td>'
                       f'<td><code>{e(f["source"])}</code>{stale(f["invoice_py_sha256"])}</td></tr>')
    out.append('</table><h3>Accounting of every executed case</h3>'
               '<p>PY_REJECT = Python deliberately refused input outside the unsigned PIC 9 contract '
               '(RecordFormatError, D7/D8). PY_CRASH = any other Python exception (a genuine defect).</p>'
               '<table><tr><th>Run</th><th>Requested</th><th>Executed</th><th>Match</th><th>Non-match</th>'
               '<th>Genuine crashes</th><th>Intended rejections</th><th>Unexplained</th><th>Non-match by rule</th></tr>')
    for k in ('valid', 'adversarial'):
        f = r['fuzz'][k]
        a = f and f.get('accounting')
        if a:
            out.append(f'<tr><td>{k}</td><td>{a["requested"]}</td><td>{a["executed"]}</td><td>{a["match"]}</td>'
                       f'<td>{a["non_match"]}</td><td class="{"bad" if a["genuine_python_crashes"] else "ok"}">'
                       f'{a["genuine_python_crashes"]}</td><td>{a["intended_python_rejections"]}</td>'
                       f'<td class="{"bad" if a["unexplained"] else "ok"}">{a["unexplained"]}</td>'
                       f'<td><code>{e(a["non_match_by_rule"])}</code></td></tr>')
        elif f:
            out.append(f'<tr><td>{k}</td><td colspan="8">older run without accounting</td></tr>')
    out.append('</table><details><summary>Targeted strategy runs (20 cases each; runs before 2026-11-15 label '
               'intended rejections as PY_CRASH)</summary><table>')
    for f in r['fuzz']['targeted_runs']:
        out.append(f'<tr><td>{e(f["strategy"])}</td><td>{e(f["verdicts"])}</td><td><code>{e(f["source"])}</code>{stale(f["invoice_py_sha256"])}</td></tr>')
    out.append('</table></details>')
    m = r['mutations']
    if m:
        s = m['score']
        out.append(f'<h2>Mutation testing <span class="tag">OBSERVED</span></h2><p>Source <code>{e(m["source"])}</code>{stale(m["invoice_py_sha256"])}. '
                   f'Score {e(s["percent"])}% ({e(s["killed"])}/{e(s["non_equivalent_valid"])}, {e(s["formula"])}); '
                   f'COBOL-oracle-only {e(s.get("oracle_only", {}).get("percent"))}%. Corpus {e(m["corpus"])}.</p>'
                   '<table><tr><th>ID</th><th>Mutation</th><th>Status</th><th>Golden</th><th>Fuzz</th><th>Footer</th><th>Contract</th></tr>')
        for x in m['mutants']:
            out.append(f'<tr><td>{e(x["id"])}</td><td>{e(x["name"])}</td><td>{e(x["status"])}</td><td>{e(", ".join(x.get("killed_by_golden") or []) or "-")}</td>'
                       f'<td>{e(x.get("fuzz_cases_killing"))}</td><td>{e(x.get("footer_cases_killing"))}</td><td>{len(x.get("contracts_failed") or [])}</td></tr>')
        out.append('</table>')
    c = r.get('counterfactual') or {}
    if c.get('valid') or c.get('adversarial'):
        out.append('<h2>Counterfactual replay and forensic verdicts <span class="tag">OBSERVED</span></h2>'
                   '<p>A COBOL defect is credited as the cause only when an isolated shadow of the port, with only that '
                   'legacy behaviour switched on, reproduces the real COBOL report byte for byte.</p>'
                   '<table><tr><th>Run</th><th>Executed</th><th>Forensic verdicts</th><th>Proofs</th><th>Causes</th><th>Source</th></tr>')
        for k in ('valid', 'adversarial'):
            f = c.get(k)
            if f:
                out.append(f'<tr><td>{k}</td><td>{e(f["executed"])}</td><td>{e(f["forensic_verdicts"])}</td>'
                           f'<td>{e(f["proof_counts"])}</td><td><code>{e(f["causal_rule_counts"])}</code></td>'
                           f'<td><code>{e(f["source"])}</code>{stale(f["invoice_py_sha256"])}</td></tr>')
        out.append('</table>')
    n = c.get('negative_control')
    if n:
        out.append(f'<h3>Negative control: seeded flaws</h3><p>Source <code>{e(n["source"])}</code>{stale(n["invoice_py_sha256"])}. '
                   f'{e(n["summary"]["caught"])}/{e(n["summary"]["mutants"])} catalogue mutants judged PORT_DEFECT on '
                   f'{e(n["count"])} adversarial cases; not caught: {e(", ".join(n["summary"]["not_caught"]))}. '
                   f'Defect cases an input-only explainer would have excused: {e(n["summary"]["hidden_by_input_rules_total"])}.</p>'
                   '<table><tr><th>ID</th><th>Mutation</th><th>Verdicts</th></tr>'
                   + ''.join(f'<tr><td>{e(m["id"])}</td><td>{e(m["name"])}</td><td>{e(m["verdicts"])}</td></tr>'
                             for m in n['mutants']) + '</table>')
    if c.get('case_files'):
        out.append('<h3>Saved Forensic Case Files (re-check with scripts/verify_verdict.py)</h3>'
                   '<table><tr><th>Case</th><th>Port</th><th>Verdict</th><th>Proof</th><th>Cause</th><th>Bundle</th></tr>'
                   + ''.join(f'<tr><td>{e(x["label"])}</td><td>{e(x["port"])}</td><td>{e(x["verdict"])}</td>'
                             f'<td>{e(x["proof"])}</td><td>{e(", ".join(x["causal_rules"]) or "-")}</td>'
                             f'<td><code>{e(x["source"])}</code></td></tr>' for x in c['case_files']) + '</table>')
    d = r['demo']
    if d:
        out.append(f'<h2>Signature demonstration <span class="tag">OBSERVED</span></h2><p>Source <code>{e(d["source"])}</code>, '
                   f'{e(d["duration_seconds"])}s, {e(d["cobol_runs"])} COBOL runs.</p><ol>')
        for st in d['steps']:
            brief = {k: v for k, v in st.items() if k not in ('step', 'name', 'diffs')}
            out.append(f'<li><b>{e(st["name"])}</b> <code>{e(json.dumps(brief)[:400])}</code></li>')
        out.append('</ol>')
    out.append('<h2>Discrepancy register <span class="tag">INFERRED</span></h2><table><tr><th>ID</th><th>Title</th><th>Class</th><th>Status</th><th>COBOL source</th></tr>')
    for k, v in r['discrepancies']['rules'].items():
        out.append(f'<tr><td>{e(k)}</td><td>{e(v["title"])}</td><td>{e(v["cls"])}</td><td>{e(v["status"])}</td><td><code>{e(v["cobol"])}</code></td></tr>')
    out.append('</table><h2>Hashes (SHA-256, computed at report time)</h2><table>' +
               rows((k, f'<code>{e(v)}</code>') for k, v in r['hashes_sha256_now'].items()) + '</table>')
    out.append('<h2>Limitations</h2><ul>' + ''.join(f'<li>{e(x)}</li>' for x in r['limitations']) + '</ul>')
    out.append('<h2>Reproduce</h2><pre>' + e('\n'.join(r['reproduce'])) + '</pre></body></html>')
    return '\n'.join(out)


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
