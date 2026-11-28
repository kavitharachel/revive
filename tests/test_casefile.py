"""
Forensic Case File tests (.kiro/specs/forensic-case-file/).

Verdict-table and financial tests are pure. Live tests run the real COBOL
binary. Bundles are written only to pytest's tmp_path.
"""
from __future__ import annotations

import copy
import json
import os
import socket
import sys
import threading
import urllib.error
import urllib.request

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

import server as srv  # noqa: E402
from fuzz.casefile import APPROVED, build_case_file, financial_impact, forensic_verdict, save_bundle  # noqa: E402
from scripts.verify_verdict import verify  # noqa: E402

CX = os.path.join(ROOT, 'evidence', 'counterexamples')
TD = os.path.join(ROOT, 'cobol', 'testdata')


def _recs(path):
    with open(path, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


# ── verdict table (pure) ────────────────────────────────────────────────────

@pytest.mark.parametrize('cmp,err,proof,detected,expected', [
    ('MATCH', None, {'proof': 'NONE_NEEDED'}, [], 'FAITHFUL'),
    ('PY_CRASH', 'KeyError: x', {'proof': 'NOT_REPRODUCED'}, ['D5'], 'PORT_DEFECT'),
    ('FINANCIAL', None, {'proof': 'PROVEN', 'causal_rules': ['D4']}, ['D4'], 'APPROVED_DIVERGENCE'),
    ('FINANCIAL', None, {'proof': 'PROVEN', 'causal_rules': ['D99']}, [], 'PORT_DEFECT'),
    ('STRUCTURE', None, {'proof': 'NOT_REPRODUCED'}, ['D5'], 'PORT_DEFECT'),   # rule present, not the cause
    ('PY_REJECT', 'RecordFormatError: r', {'proof': 'REFUSAL_ONLY'}, ['D8'], 'APPROVED_DIVERGENCE'),
    ('PY_REJECT', 'RecordFormatError: r', {'proof': 'REFUSAL_ONLY'}, [], 'PORT_DEFECT'),
    ('COBOL_FAIL', None, {'proof': 'NO_ORACLE', 'partial_prefix_agrees': True}, ['D3'], 'APPROVED_DIVERGENCE'),
    ('COBOL_FAIL', None, {'proof': 'NO_ORACLE'}, [], 'UNRESOLVED'),
    ('COBOL_FAIL', None, {'proof': 'PARTIAL_PROVEN', 'causal_rules': ['D2']}, ['D3'], 'APPROVED_DIVERGENCE'),
    ('COBOL_FAIL', None, {'proof': 'PARTIAL_NOT_REPRODUCED'}, ['D3'], 'PORT_DEFECT'),
    ('FINANCIAL', None, {'proof': 'SHADOW_INVALID'}, ['D4'], 'UNRESOLVED'),
    ('FINANCIAL', None, {'proof': 'PROVEN', 'causal_rules': ['D4'], 'worker_error': 'WORKER_ERROR: x'}, ['D4'],
     'UNRESOLVED'),
])
def test_verdict_table(cmp, err, proof, detected, expected):
    assert forensic_verdict(cmp, err, proof, detected)[0] == expected


def test_every_approval_cites_a_decision_record():
    for rule, (decision, record) in APPROVED.items():
        assert decision and os.path.isfile(os.path.join(ROOT, *record.split('/'))), rule


def test_financial_impact_never_invents_numbers():
    fi = financial_impact(None, ['x'], [])
    assert fi['observed'] is False and fi['fields'] == [] and fi['grand_total'] is None
    fi = financial_impact(['  GRAND TOTAL (   1 invoices):      10.00'],
                          ['  GRAND TOTAL (   0 invoices):       0.00'], [])
    assert fi['observed'] and fi['grand_total']['delta_port_minus_cobol'] == '-10.00'


# ── live case files ─────────────────────────────────────────────────────────

LIVE = [
    (os.path.join(TD, 'input_basic.dat'), 'canonical', 'FAITHFUL', 'NONE_NEEDED'),
    (os.path.join(CX, 'manual-d4-line-total-wraps.dat'), 'canonical', 'APPROVED_DIVERGENCE', 'PROVEN'),
    (os.path.join(CX, 'cx-count_more-s2026-i0-financial.dat'), 'canonical', 'APPROVED_DIVERGENCE', 'PROVEN'),
    (os.path.join(CX, 'cx-truncated_eof-s2026-i0-cobol_fail.dat'), 'canonical', 'APPROVED_DIVERGENCE', 'NO_ORACLE'),
    (os.path.join(CX, 'cx-adversarial-s2026-i0-py_reject.dat'), 'canonical', 'APPROVED_DIVERGENCE', 'PROVEN'),
    (os.path.join(CX, 'mut-M8-s2026.dat'), 'M8', 'PORT_DEFECT', 'NOT_REPRODUCED'),
    (os.path.join(CX, 'manual-d5-overflow-stale-footer.dat'), 'M2', 'PORT_DEFECT', 'NOT_REPRODUCED'),
]


@pytest.mark.parametrize('path,port,verdict,proof', LIVE)
def test_live_case_file(path, port, verdict, proof):
    c = build_case_file(_recs(path), port, os.path.basename(path))
    assert (c['verdict'], c['counterfactual']['proof']) == (verdict, proof), c['verdict_reason']
    assert c['mode'] == 'LIVE' and c['cobol']['mode'] == 'LIVE' and c['python']['mode'] == 'LIVE'
    pv = c['provenance']['sha256']
    assert all(pv[k] for k in ('cobol/invoice.cob', 'cobol/invoice.exe', 'python/invoice.py', 'port_under_test'))
    if verdict == 'APPROVED_DIVERGENCE':
        assert c['approvals'] and all(a['record'].startswith('docs/') for a in c['approvals'])
    else:
        assert c['approvals'] == []
    if c['cobol']['lines'] is None or c['python']['lines'] is None:
        assert c['financial_impact']['observed'] is False and c['financial_impact']['grand_total'] is None


def test_d4_money_is_read_from_both_reports():
    c = build_case_file(_recs(os.path.join(CX, 'manual-d4-line-total-wraps.dat')))
    g = c['financial_impact']['grand_total']
    cobol_grand = [ln for ln in c['cobol']['lines'] if ln.startswith('  GRAND TOTAL')][0]
    port_grand = [ln for ln in c['python']['lines'] if ln.startswith('  GRAND TOTAL')][0]
    assert cobol_grand.endswith(g['cobol']) and port_grand.endswith(g['port'])
    assert c['counterfactual']['causal_rules'] == ['D4']


# ── bundle round trip ───────────────────────────────────────────────────────

def test_bundle_round_trip_and_tamper(tmp_path):
    c = build_case_file(_recs(os.path.join(CX, 'manual-d5-overflow-stale-footer.dat')), label='d5.dat')
    p = save_bundle(c, str(tmp_path))
    p2 = save_bundle(c, str(tmp_path))
    assert p != p2 and p2.endswith('-r2.json')          # never overwrites
    with open(p, encoding='utf-8') as f:
        b = json.load(f)
    assert verify(b)[0] == 0
    bad = copy.deepcopy(b)
    bad['verdict'] = 'FAITHFUL'
    assert verify(bad)[0] == 1
    bad = copy.deepcopy(b)
    bad['provenance']['sha256']['python/invoice.py'] = '0' * 64
    assert verify(bad)[0] == 2


# ── API ─────────────────────────────────────────────────────────────────────

@pytest.fixture(scope='module')
def base():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    from http.server import HTTPServer
    httpd = HTTPServer(('127.0.0.1', port), srv.SeanceHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{port}'
    httpd.shutdown()
    httpd.server_close()


def _post(url, body, origin=None):
    h = {'Content-Type': 'application/json'}
    if origin:
        h['Origin'] = origin
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_api_casefile_live(base):
    recs = _recs(os.path.join(CX, 'manual-d4-line-total-wraps.dat'))
    code, j = _post(base + '/api/casefile', {'records': recs, 'label': 'manual-d4-line-total-wraps.dat'})
    assert code == 200 and j['verdict'] == 'APPROVED_DIVERGENCE' and j['label'] == 'manual-d4-line-total-wraps.dat'


@pytest.mark.parametrize('body', [
    {'records': ['X' * 81]},
    {'records': ['H'], 'port': 'import os'},
    {'records': ['H'], 'port': {'code': 'x'}},
])
def test_api_casefile_rejects_bad_input(base, body):
    assert _post(base + '/api/casefile', body)[0] == 400


def test_api_casefile_refuses_other_origins(base):
    assert _post(base + '/api/casefile', {'records': ['H']}, origin='http://evil.example')[0] == 403


def test_api_ports_lists_ids_only(base):
    with urllib.request.urlopen(base + '/api/ports', timeout=30) as r:
        ports = json.loads(r.read())['ports']
    assert ports[0]['id'] == 'canonical' and {p['id'] for p in ports[1:]} == {f'M{i}' for i in range(1, 22)}
