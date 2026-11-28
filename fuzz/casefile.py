"""
Interactive Forensic Case File.

Spec: .kiro/specs/forensic-case-file/ (requirements 1-5).

build_case_file(records, port) runs the real COBOL binary and the port (in the
isolated worker), runs counterfactual replay, and returns one JSON-able dict
with a three-way forensic verdict:

  FAITHFUL             port output == COBOL output, byte for byte
  APPROVED_DIVERGENCE  differs only by an approved COBOL behaviour (D2-D8);
                       PROVEN by counterfactual replay where an oracle exists
  PORT_DEFECT          differs and no approved behaviour reproduces COBOL
  (UNRESOLVED          COBOL gave no complete report and no approved rule applies:
                       a human must look; never counted as a pass)

Financial impact lists only amounts read from the two outputs of this run.

  python fuzz\\casefile.py <file.dat> [--port M8] [--save]
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import sys
from decimal import Decimal, InvalidOperation

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from fuzz.compare import REJECT_PREFIX, classify  # noqa: E402
from fuzz.counterfactual import cobol_reads_past_eof, replay_cases  # noqa: E402
from fuzz.explain import RULES, analyze, explain  # noqa: E402
from fuzz.legacy_switches import SWITCHES  # noqa: E402
from fuzz.oracle import INVOICE_BIN_REL, INVOICE_COB, INVOICE_EXE, INVOICE_PY, CobolOracle, cobc_version  # noqa: E402

SCHEMA = 'revive.casefile/1'
CASE_DIR = os.path.join(ROOT, 'evidence', 'casefiles')

# Decisions that make a divergence "approved". A switch whose rules are not all
# listed here can never turn a difference into APPROVED_DIVERGENCE.
APPROVED = {
    'D2': ('Do not copy: Python ends the block at the next header (COBOL merges invoices).', 'docs/D2-DECISION.md'),
    'D3': ('Keep Python: finish the report (COBOL stops with status 46).', 'docs/CHANGES-phaseA.md'),
    'D4': ('Never copy: Python flags OVERFLOW instead of dropping high digits.', 'docs/CHANGES-phaseA.md'),
    'D4b': ('Keep Python: print the full amount.', 'docs/CHANGES-phaseA.md'),
    'D5': ('Keep Python: no stale footer after OVERFLOW.', 'docs/CHANGES-phaseA.md'),
    'D6': ('Keep Python: print the true grand total.', 'docs/CHANGES-phaseA.md'),
    'D7': ('Refuse input: do not guess a money value from letters or spaces.', 'docs/CHANGES-phaseA.md'),
    'D8': ('Refuse input: no signs in unsigned PIC 9 fields.', 'docs/CHANGES-phaseA.md'),
}


def _refuse_input_rules() -> frozenset:
    """Rules whose declared correction is 'refuse the record' (evidence/declared-fixes-ledger.json)."""
    from fuzz.ledger import load
    return frozenset(r for r, e in load()['by_rule'].items() if e['decision'] == 'REFUSE_INPUT')


REFUSE_INPUT_RULES = _refuse_input_rules()


def _sha_text(lines) -> str | None:
    if lines is None:
        return None
    return hashlib.sha256(('\n'.join(lines) + '\n').encode('utf-8')).hexdigest()


def _sha_file(p: str) -> str | None:
    try:
        with open(p, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def _dec(s):
    try:
        return Decimal(str(s).strip())
    except (InvalidOperation, ValueError):
        return None


def _grand(lines):
    for ln in lines or []:
        if ln.startswith('  GRAND TOTAL'):
            return ln.rsplit(':', 1)[1].strip()
    return None


def financial_impact(cobol_lines, port_lines, diffs) -> dict:
    """Observed amounts only. No estimates, no projections."""
    if cobol_lines is None or port_lines is None:
        who = 'COBOL' if cobol_lines is None else 'the port'
        return {'observed': False, 'reason': f'{who} produced no complete report; no amount can be compared.',
                'fields': [], 'grand_total': None}
    fields = []
    for d in diffs:
        for name, f in (d.get('fields') or {}).items():
            if f.get('category') != 'FINANCIAL':
                continue
            c, p = _dec(f.get('cobol')), _dec(f.get('python'))
            fields.append({'cobol_line': d.get('cobol_line_no'), 'port_line': d.get('python_line_no'),
                           'field': name, 'cobol': f.get('cobol'), 'port': f.get('python'),
                           'delta_port_minus_cobol': (str(p - c) if c is not None and p is not None else None)})
    gc, gp = _grand(cobol_lines), _grand(port_lines)
    g = None
    if gc is not None and gp is not None:
        dc, dp = _dec(gc), _dec(gp)
        g = {'cobol': gc, 'port': gp, 'delta_port_minus_cobol': str(dp - dc) if dc is not None and dp is not None else None}
    return {'observed': True, 'basis': 'Read from the two reports produced by this run. Printed values, as shown '
                                       '(a printed COBOL value may itself be truncated, e.g. D6).',
            'fields': fields, 'grand_total': g}


def post_run_rules(records, port_lines, cobol_res) -> list[dict]:
    """Rules that can only be seen after the run.

    D6 from the port's grand total (fuzz/explain.py); D3 from COBOL's own
    reading model when COBOL failed (e.g. a D2 merge that then runs past EOF).
    """
    hits = [{k: h[k] for k in ('rule', 'records', 'detail')}
            for h in explain(records, {'python_lines': port_lines})['rules']]
    if cobol_res.get('error') and not any(h['rule'] == 'D3' for h in hits) and cobol_reads_past_eof(records):
        hits.append({'rule': 'D3', 'records': [],
                     'detail': 'COBOL reading model: an item block reaches end of file '
                               '(after COBOL read a header as an item, D2)'})
    return hits


def forensic_verdict(cmp_verdict: str, port_error: str | None, proof: dict, detected: list[str]) -> tuple[str, str]:
    """Return (verdict, reason). Pure function; see design table."""
    p = proof.get('proof')
    if proof.get('worker_error'):
        return 'UNRESOLVED', 'The isolated port runner failed; nothing can be concluded. ' + proof['worker_error']
    if cmp_verdict == 'MATCH' or p == 'NONE_NEEDED':
        return 'FAITHFUL', 'The port output equals the COBOL output byte for byte.'
    if port_error and not port_error.startswith(REJECT_PREFIX):
        return 'PORT_DEFECT', f'The port crashed: {port_error}'
    if p == 'SHADOW_INVALID':
        return 'UNRESOLVED', ('A legacy switch could not be applied to this port (its source differs at the patch '
                              'point), so it cannot be shown that no approved behaviour explains the difference.')
    if p == 'PARTIAL_NOT_REPRODUCED':
        if 'D3' in detected:
            return 'PORT_DEFECT', ('COBOL stopped before finishing (D3), but the lines it did write differ from the '
                                   'port and no approved behaviour reproduces them.')
        return 'UNRESOLVED', 'COBOL produced no complete report and no approved rule explains why. Needs review.'
    if p in ('NO_ORACLE', 'PARTIAL_PROVEN'):
        if 'D3' not in detected:
            return 'UNRESOLVED', 'COBOL produced no complete report and no approved rule explains why. Needs review.'
        head = 'COBOL stopped before finishing (D3, no full oracle). Approved: keep Python.'
        if p == 'PARTIAL_PROVEN':
            rules = proof.get('causal_rules') or []
            if not all(r in APPROVED for r in rules):
                return 'PORT_DEFECT', 'The lines COBOL wrote are reproduced only by a behaviour that is not approved.'
            return 'APPROVED_DIVERGENCE', (head + ' Every line COBOL wrote before stopping is reproduced byte for '
                                           'byte by re-creating only ' + ', '.join(rules) + ' inside the port.')
        pre = proof.get('partial_prefix_agrees')
        extra = ' The port output starts with every line COBOL wrote before stopping.' if pre else ''
        return 'APPROVED_DIVERGENCE', head + extra
    if p == 'PROVEN':
        rules = proof.get('causal_rules') or []
        refuse = [r for r in rules if r in REFUSE_INPUT_RULES]
        if refuse and not (port_error or '').startswith(REJECT_PREFIX):
            # Declared-fixes ledger: for these rules the approved port behaviour is to REFUSE the
            # record. A port that bills it differs from COBOL for a declared reason, but does not do
            # what was declared - so the difference is not approved.
            return 'PORT_DEFECT', ('The difference comes from ' + ', '.join(refuse) + ', but the declared-fixes '
                                   'ledger requires the port to refuse that input (RecordFormatError). This port '
                                   'processed it instead.')
        if rules and all(r in APPROVED for r in rules):
            return 'APPROVED_DIVERGENCE', ('Proven by counterfactual replay: re-creating only '
                                           + ', '.join(rules) + ' inside the port reproduces the COBOL report byte for byte.')
        return 'PORT_DEFECT', 'Reproduced only by a behaviour that is not approved.'
    if p == 'REFUSAL_ONLY' and any(r in ('D7', 'D8') for r in detected):
        return 'APPROVED_DIVERGENCE', ('The port refused input outside the unsigned PIC 9 contract (D7/D8). '
                                       'Not verified that the refusal is the only difference.')
    return 'PORT_DEFECT', ('The outputs differ and no approved COBOL behaviour reproduces the COBOL report. '
                           'Rules present in the input do not explain it.')


def build_case_file(records: list[str], port: str = 'canonical', label: str | None = None,
                    oracle: CobolOracle | None = None) -> dict:
    started = dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    own = oracle is None
    oracle = oracle or CobolOracle()
    try:
        cobol = oracle.run(records)
    finally:
        if own:
            oracle.close()
    detected_hits = analyze(records)
    detected = [h['rule'] for h in detected_hits]
    proof = replay_cases([{'records': records, 'cobol': cobol, 'rules': detected}], port=port)[0]
    port_lines = proof.pop('port_lines')
    port_res = {'lines': port_lines, 'error': proof.get('port_error')}
    for h in post_run_rules(records, port_lines, cobol):
        if h['rule'] not in detected:
            detected.append(h['rule'])
            detected_hits.append(h)
    if proof.get('proof') == 'PROVEN':
        from fuzz.counterfactual import _rules_of
        proof['causal_rules'] = _rules_of(proof['causal_switches'], detected)
    cmp = classify(cobol, port_res)
    verdict, reason = forensic_verdict(cmp['verdict'], port_res['error'], proof, detected)
    pr = proof.get('proof')
    rules_for_approval = list(proof.get('causal_rules') or [])
    if pr in ('NO_ORACLE', 'PARTIAL_PROVEN'):
        rules_for_approval.append('D3')
    if pr == 'REFUSAL_ONLY':
        rules_for_approval += [r for r in detected if r in ('D7', 'D8')]
    approvals = ([{'rule': r, 'title': RULES[r]['title'], 'decision': APPROVED[r][0], 'record': APPROVED[r][1]}
                  for r in dict.fromkeys(rules_for_approval) if r in APPROVED]
                 if verdict == 'APPROVED_DIVERGENCE' else [])
    shadow_sha = {v['key']: v['shadow_sha256'] for v in proof.get('variants', []) if v.get('shadow_sha256')}
    return {
        'schema': SCHEMA,
        'mode': 'LIVE',
        'generated_utc': started,
        'label': label,
        'port': port,
        'input': {'records': list(records), 'sha256': _sha_text(records)},
        'cobol': {'mode': 'LIVE', 'source': INVOICE_BIN_REL, 'rc': cobol.get('rc'), 'error': cobol.get('error'),
                  'lines': cobol.get('lines'), 'sha256': _sha_text(cobol.get('lines')),
                  'partial_lines': cobol.get('partial_lines')},
        'python': {'mode': 'LIVE', 'source': 'python/invoice.py' if port == 'canonical'
                   else f'python/invoice.py + catalogue mutant {port} (in memory)',
                   'error': port_res['error'], 'lines': port_lines, 'sha256': _sha_text(port_lines)},
        'comparison': {'verdict': cmp['verdict'], 'categories': cmp['categories'], 'diffs': cmp['diffs'],
                       'detail': cmp.get('detail')},
        'detected_rules': detected_hits,
        'counterfactual': {
            'proof': proof.get('proof'), 'causal_switches': proof.get('causal_switches', []),
            'causal_rules': proof.get('causal_rules', []), 'reproduced_by': proof.get('reproduced_by'),
            'detected_switches': proof.get('detected_switches', []),
            'partial_lines': proof.get('partial_lines'), 'partial_prefix_agrees': proof.get('partial_prefix_agrees'),
            'variants': proof.get('variants', []), 'worker_error': proof.get('worker_error'),
            'switches': {s: {'rules': SWITCHES[s]['rules'], 'title': SWITCHES[s]['title'],
                             'cobol': SWITCHES[s]['cobol']} for s in proof.get('causal_switches', [])},
        },
        'verdict': verdict,
        'verdict_reason': reason,
        'approvals': approvals,
        'financial_impact': financial_impact(cobol.get('lines'), port_lines, cmp['diffs']),
        'provenance': {
            'sha256': {'cobol/invoice.cob': _sha_file(INVOICE_COB), INVOICE_BIN_REL: _sha_file(INVOICE_EXE),
                       'python/invoice.py': _sha_file(INVOICE_PY),
                       'fuzz/legacy_switches.py': _sha_file(os.path.join(ROOT, 'fuzz', 'legacy_switches.py')),
                       'port_under_test': proof.get('port_sha256')},
            'shadow_sha256': shadow_sha,
            'python': platform.python_version(), 'cobc': cobc_version(),
            'runner': 'fuzz/shadow_worker.py (python -I, separate process, timeout)',
            'oracle': INVOICE_BIN_REL + ' in a temporary folder',
        },
    }


def save_bundle(case: dict, out_dir: str = CASE_DIR) -> str:
    """Write the bundle; never overwrite (adds -rN)."""
    os.makedirs(out_dir, exist_ok=True)
    stem = (case.get('label') or 'case').rsplit('.', 1)[0]
    stem = ''.join(ch if ch.isalnum() or ch in '-_' else '-' for ch in stem)[:80]
    base = f"case-{stem}-{case['port']}-{case['input']['sha256'][:12]}"
    path = os.path.join(out_dir, base + '.json')
    n = 2
    while os.path.exists(path):
        path = os.path.join(out_dir, f'{base}-r{n}.json')
        n += 1
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(case, f, indent=2)
    return path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('dat')
    ap.add_argument('--port', default='canonical')
    ap.add_argument('--save', action='store_true')
    a = ap.parse_args()
    with open(a.dat, encoding='ascii') as f:
        recs = [ln.rstrip('\r\n') for ln in f]
    case = build_case_file(recs, a.port, os.path.basename(a.dat))
    cf = case['counterfactual']
    print(f"verdict : {case['verdict']}  (proof {cf['proof']}; causal {', '.join(cf['causal_rules']) or '-'})")
    print(f"reason  : {case['verdict_reason']}")
    fi = case['financial_impact']
    if fi['observed'] and fi['grand_total']:
        g = fi['grand_total']
        print(f"grand   : COBOL {g['cobol']}  port {g['port']}  delta {g['delta_port_minus_cobol']}")
    elif not fi['observed']:
        print('money   :', fi['reason'])
    if a.save:
        print('saved   :', os.path.relpath(save_bundle(case), ROOT))
    return 0


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
