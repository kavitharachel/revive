"""
Phase 3 (Séance Trace 2.0) tests: /api/trace, /api/demo, REPLAY endpoints,
origin checks, the rule explainer and UI honesty. LIVE endpoints run the real
GnuCOBOL binary.
"""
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
from fuzz.explain import RULES, analyze, explain  # noqa: E402

CX = os.path.join(ROOT, 'evidence', 'counterexamples')


def _lines(p):
    with open(p, encoding='ascii') as f:
        return [ln.rstrip('\r\n') for ln in f]


@pytest.fixture(scope='module')
def base():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    from http.server import HTTPServer
    httpd = HTTPServer(('127.0.0.1', port), srv.SeanceHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f'http://127.0.0.1:{port}'
    httpd.shutdown()
    httpd.server_close()


def _req(url, body=None, headers=None, timeout=120):
    data = None if body is None else json.dumps(body).encode()
    h = {'Content-Type': 'application/json', **(headers or {})}
    req = urllib.request.Request(url, data=data, headers=h, method='POST' if body is not None else 'GET')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read()), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read()), dict(e.headers)


# ── explainer (no execution) ────────────────────────────────────────────────

@pytest.mark.parametrize('fname,rule', [
    ('cx-blank_or_unknown-s2026-i0-financial.dat', 'D1'),
    ('cx-count_more-s2026-i0-financial.dat', 'D2'),
    ('cx-truncated_eof-s2026-i0-cobol_fail.dat', 'D3'),
    ('manual-d4-line-total-wraps.dat', 'D4'),
    ('cx-wide_line_total-s2026-i0-financial.dat', 'D4b'),
    ('manual-d5-overflow-stale-footer.dat', 'D5'),
    ('cx-adversarial-s2026-i0-py_crash.dat', 'D7'),
    ('cx-junk_numeric-s2026-i19-financial.dat', 'D8'),
    ('cx-leading_space_text-s2026-i0-text.dat', 'D9'),
])
def test_analyze_detects_rule_on_pinned_counterexample(fname, rule):
    assert rule in [h['rule'] for h in analyze(_lines(os.path.join(CX, fname)))]


def test_analyze_golden_inputs_trigger_no_rule():
    for s in ('basic', 'edge', 'invalid', 'rounding'):
        assert analyze(_lines(os.path.join(ROOT, 'cobol', 'testdata', f'input_{s}.dat'))) == [], s


def test_explain_flags_unexplained_difference():
    e = explain(['H000001ACME                          0000000000'], {'verdict': 'FINANCIAL', 'python_lines': []})
    assert e['rules'] == [] and e['unexplained'] is True


def test_every_rule_cites_invoice_cob():
    assert set(RULES) == {'D1', 'D2', 'D3', 'D4', 'D4b', 'D5', 'D6', 'D7', 'D8', 'D9'}
    assert all(r['cobol'].startswith('invoice.cob:') for r in RULES.values())


# ── LIVE endpoints ──────────────────────────────────────────────────────────

def test_trace_golden_basic_is_match(base):
    code, r, _ = _req(base + '/api/trace', {'records': _lines(os.path.join(ROOT, 'cobol', 'testdata', 'input_basic.dat'))})
    assert code == 200 and r['mode'] == 'LIVE LOCAL EXECUTION'
    assert r['verdict'] == 'MATCH' and r['diffs'] == []
    assert r['explanation']['unexplained'] is False


def test_trace_d4_reports_financial_delta_and_rule(base):
    code, r, _ = _req(base + '/api/trace', {'records': _lines(os.path.join(CX, 'manual-d4-line-total-wraps.dat'))})
    assert code == 200 and r['verdict'] == 'FINANCIAL'
    assert 'D4' in [x['rule'] for x in r['explanation']['rules']]
    assert any('     10.00' in ln for ln in r['cobol']['output'])        # COBOL bills 10.00
    assert any('OVERFLOW' in ln for ln in r['python']['output'])       # Python flags it


def test_trace_d3_keeps_partial_cobol_output(base):
    code, r, _ = _req(base + '/api/trace', {'records': _lines(os.path.join(CX, 'cx-truncated_eof-s2026-i0-cobol_fail.dat'))})
    assert code == 200 and r['verdict'] == 'COBOL_FAIL'
    assert 'status = 46' in r['cobol']['error']
    assert r['cobol']['partial_output']
    assert 'D3' in [x['rule'] for x in r['explanation']['rules']]


@pytest.mark.parametrize('body,frag', [
    ({}, 'records'), ({'records': 'H'}, 'records'), ({'records': []}, '1–'),
    ({'records': ['X' * 81]}, 'longer than 80'), ({'records': ['Hé']}, 'non-ASCII'),
    ({'records': [1]}, 'must be a string'), ({'records': ['I'] * 201}, '1–200'),
])
def test_trace_rejects_bad_input(base, body, frag):
    code, r, _ = _req(base + '/api/trace', body)
    assert code == 400 and frag in r['error']


def test_cross_origin_post_refused(base):
    code, r, h = _req(base + '/api/trace', {'records': ['H']}, headers={'Origin': 'http://evil.example'})
    assert code == 403
    assert 'Access-Control-Allow-Origin' not in h


def test_local_origin_allowed_and_echoed(base):
    code, _, h = _req(base + '/health', headers={'Origin': 'http://127.0.0.1:7878'})
    assert code == 200 and h.get('Access-Control-Allow-Origin') == 'http://127.0.0.1:7878'


def test_demo_live_flaw_passes_golden_then_is_caught(base):
    code, r, _ = _req(base + '/api/demo', {}, timeout=180)
    assert code == 200 and r['ok'] and r['found'] and r['observed']
    steps = {s['step']: s for s in r['steps']}
    assert steps[1]['passed_all'] is True                 # flawed port passes golden files
    assert steps[5]['verdict'] == 'FINANCIAL'
    assert steps[4]['to_records'] <= steps[4]['from_records']
    assert steps[6]['passed_all'] is True                 # corrected port re-verified


# ── REPLAY endpoints ────────────────────────────────────────────────────────

def test_evidence_is_replay_with_live_hashes(base):
    code, r, _ = _req(base + '/api/evidence')
    assert code == 200 and r['mode'] == 'REPLAY'
    assert r['hashes_now']['cobol/invoice.cob'].startswith('c8287b7e539f71c6')
    assert r['fuzz_valid'] and r['fuzz_valid']['comparisons'] >= 1000


def test_counterexample_list_and_load(base):
    code, r, _ = _req(base + '/api/counterexamples')
    assert code == 200 and r['count'] >= 11
    code, one, _ = _req(base + '/api/counterexample?file=manual-d4-line-total-wraps.dat')
    assert code == 200 and one['mode'] == 'REPLAY' and one['rules'] == ['D4'] and len(one['records']) == 2


@pytest.mark.parametrize('name', ['../server.py', '..%5Cserver.py', 'nope.dat', 'x.txt', ''])
def test_counterexample_path_traversal_refused(base, name):
    code, r, _ = _req(base + '/api/counterexample?file=' + name)
    assert code == 404


# ── UI honesty (static) ─────────────────────────────────────────────────────

def test_ui_has_no_false_parity_claims_or_typed_scores():
    with open(os.path.join(ROOT, 'ui', 'seance.html'), encoding='utf-8') as f:
        html = f.read()
    assert 'parity confirmed' not in html.lower()
    assert '27/27' not in html and '12/12' not in html
    for tag in ('LIVE', 'REPLAY', 'SIMULATION'):
        assert tag in html
    assert 'The Ghost' in html and 'The Resurrection' in html
