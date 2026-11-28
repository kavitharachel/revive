"""
Blind Defect Challenge (spec: .kiro/specs/blind-defect-challenge/).

Unit tests need no COBOL. `live` tests run the real cobol/invoice.exe with small search plans.
"""
from __future__ import annotations

import ast
import copy
import inspect
import json
import math
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)

import fuzz.discover as discover_mod  # noqa: E402
import server as srv  # noqa: E402
from fuzz.boundary import boundary_cases, lines_for, mine_thresholds, tie_cases, tie_subtotal  # noqa: E402
from fuzz.challenge import EQUIVALENT, card_table, deal, make_runner, outcome, run_card, sealed_case  # noqa: E402
from fuzz.ledger import LEDGER_PATH, LedgerError, load, validate  # noqa: E402
from fuzz.oracle import CobolOracle  # noqa: E402
from fuzz.shadow_worker import fix_base_switches, port_source, valid_port  # noqa: E402
from mutations.catalog import MUTANTS  # noqa: E402

FAST = {'n_random': 6, 'n_boundary': 0, 'n_ties': 0, 'n_sweep': 0, 'n_struct': 0}
BOUNDARY_ONLY = {'n_random': 0, 'n_boundary': 26, 'n_ties': 0, 'n_sweep': 0, 'n_struct': 0}


# ── ledger (req 1) ───────────────────────────────────────────────────────────
def test_ledger_loads_and_covers_every_rule_and_switch():
    L = load()
    assert set(L['by_rule']) == {'D1', 'D2', 'D3', 'D4', 'D4b', 'D5', 'D6', 'D7', 'D8', 'D9'}
    assert set(L['by_switch']) == {'MERGE_ON_HEADER', 'PIC9_8V99_WRAP', 'EDIT_7_DIGITS', 'STALE_FOOTER', 'NUMVAL_LENIENT'}


@pytest.mark.parametrize('mutate,msg', [
    (lambda L: L['entries'].pop(0), 'without a decision'),
    (lambda L: L['entries'][3].update(switch='NOPE'), 'unknown switch'),
    (lambda L: L['entries'][3].update(decision='MAYBE'), 'unknown decision'),
    (lambda L: L['entries'][0].update(switch='STALE_FOOTER'), 'must not name a switch'),
    (lambda L: L['entries'][3].update(switch=None), 'needs the switch'),
    (lambda L: L['entries'][3].update(switch='STALE_FOOTER'), 'does not cover'),
])
def test_ledger_inconsistent_is_refused(mutate, msg):
    with open(LEDGER_PATH, encoding='utf-8') as f:
        L = json.load(f)
    bad = copy.deepcopy(L)
    mutate(bad)
    with pytest.raises(LedgerError, match=msg):
        validate(bad)


# ── FIX- releases (design: ports behind cards) ───────────────────────────────
def test_fix_port_ids_and_sources():
    assert valid_port('FIX-PIC9_8V99_WRAP') and not valid_port('FIX-NOPE') and not valid_port('FIX-')
    base = fix_base_switches('FIX-STALE_FOOTER')
    # every switch except the corrected one, and never the REFUSE_INPUT behaviour (D7/D8)
    assert 'STALE_FOOTER' not in base and 'NUMVAL_LENIENT' not in base and len(base) == 3
    assert 'NUMVAL_LENIENT' not in fix_base_switches('FIX-NUMVAL_LENIENT')
    assert len(fix_base_switches('FIX-NUMVAL_LENIENT')) == 4
    src = port_source('FIX-STALE_FOOTER')
    assert 'LEGACY' in src and src != port_source('canonical')


# ── boundary mining and ties (req 2.3, 2.4) ──────────────────────────────────
def test_boundary_thresholds_are_mined_from_the_cobol_source():
    th = {t['value']: ' '.join(t['sources']) for t in mine_thresholds()}
    from decimal import Decimal
    assert 'invoice.cob:253' in th[Decimal('999999.99')]       # IF WS-INV-SUBTOTAL > 999999.99
    assert 'WS-LINE-TOTAL' in th[Decimal('99999999.99')]       # PIC 9(8)V99
    assert 'WS-OUT-AMT' in th[Decimal('9999999.99')]           # ZZZZZZ9.99


def test_boundary_amounts_are_exact():
    for cents in (1, 99_999_999, 100_000_000, 100_000_001, 9_999_999_999):
        pairs = lines_for(cents)
        assert pairs and sum(q * p for q, p in pairs) == cents
        assert all(1 <= q <= 9999 and 1 <= p <= 99_999_999 for q, p in pairs)
    assert boundary_cases() and all(len(c['records'][0]) == 80 for c in boundary_cases())


@pytest.mark.parametrize('rate', [1, 50, 125, 250, 2082, 8782, 9999])
def test_tie_solver_gives_exact_half_cents_with_requested_parity(rate):
    for parity in (0, 1):
        s = tie_subtotal(rate, 12_345, parity)
        if 5000 % math.gcd(rate, 10000):
            assert s is None
            continue
        assert s >= 12_345 and (s * rate) % 10000 == 5000 and (s * rate // 10000) % 2 == parity


def test_tie_cases_are_ties():
    for c in tie_cases():
        h = c['records'][0]
        disc, tax = int(h[39:43]), int(h[43:47])
        s = sum(int(r[21:25]) * int(r[25:33]) for r in c['records'][1:])
        if disc:
            assert (s * disc) % 10000 == 5000
        else:
            assert tax and (s * tax) % 10000 == 5000


# ── blindness (req 2.1) ──────────────────────────────────────────────────────
def test_discover_is_blind():
    """discover() gets only a callable; its module imports nothing that knows the answer."""
    params = list(inspect.signature(discover_mod.discover).parameters)
    assert params[0] == 'run_port' and not {'port', 'card', 'mutant', 'patch', 'source'} & set(params)
    tree = ast.parse(inspect.getsource(discover_mod))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
               {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in imported if m and ('mutation' in m or 'challenge' in m or 'shadow_worker' in m
                                              or 'casefile' in m or 'counterfactual' in m or 'legacy' in m)}
    src = inspect.getsource(discover_mod)
    assert 'counterexamples' not in src and not any(f"'{m['id']}'" in src for m in MUTANTS)


# ── cards, sealing, outcome (req 4, 5) ───────────────────────────────────────
def test_card_table():
    cards = card_table()
    assert len(cards) == 21 + 1 + 5
    reg = [c for c in cards if c['kind'] == 'regression']
    assert {c['port'] for c in reg} == {m['id'] for m in MUTANTS}
    assert {c['port'] for c in reg if c.get('equivalent')} == EQUIVALENT
    assert all(c['expected'] == 'PORT_DEFECT' for c in reg if not c.get('equivalent'))
    assert all(c['expected'] == 'APPROVED_DIVERGENCE' for c in cards if c['kind'] == 'approved' or c.get('equivalent'))
    d1, d2 = deal(1), deal(1)
    assert [c['port'] for c in d1.values()] == [c['port'] for c in d2.values()] and len(d1) == 27


@pytest.mark.parametrize('kind,expected,verdict,word', [
    ('regression', 'PORT_DEFECT', 'PORT_DEFECT', 'CORRECT'),
    ('regression', 'PORT_DEFECT', 'NOT_DISTINGUISHED', 'MISSED'),
    ('regression', 'PORT_DEFECT', 'APPROVED_DIVERGENCE', 'MISSED'),
    ('regression', 'PORT_DEFECT', 'UNRESOLVED', 'HELD'),
    ('equivalent', 'APPROVED_DIVERGENCE', 'APPROVED_DIVERGENCE', 'CORRECT (equivalent'),
    ('equivalent', 'APPROVED_DIVERGENCE', 'PORT_DEFECT', 'FALSE ALARM'),
    ('approved', 'APPROVED_DIVERGENCE', 'APPROVED_DIVERGENCE', 'CORRECT'),
    ('approved', 'APPROVED_DIVERGENCE', 'PORT_DEFECT', 'FALSE ALARM'),
])
def test_outcome_never_counts_a_miss_as_a_catch(kind, expected, verdict, word):
    card = {'kind': 'regression' if kind == 'equivalent' else kind, 'expected': expected,
            'equivalent': kind == 'equivalent'}
    assert outcome(card, verdict).startswith(word)


def test_sealed_case_removes_port_identity():
    case = {'port': 'M8', 'label': 'x', 'python': {'source': 'python/invoice.py + catalogue mutant M8 (in memory)'},
            'provenance': {'sha256': {'port_under_test': 'ab'}, 'shadow_sha256': {'PORT': 'ab'}},
            'counterfactual': {'port_sha256': 'ab', 'variants': [{'shadow_sha256': 'ab'}]}}
    s = json.dumps(sealed_case(case, 'challenge-card-01-1'))
    assert 'M8' not in s and '"ab"' not in s


# ── live: real COBOL ─────────────────────────────────────────────────────────
def test_discover_finds_nothing_when_the_port_is_cobol_itself():
    """A port that IS the COBOL program must not produce a discrepancy (no false positives)."""
    with CobolOracle() as o:
        r = discover_mod.discover(lambda recs: {'lines': o.run(recs)['lines'], 'error': None}, plan=FAST,
                                  shrink_budget=5)
    assert r['discrepancies_found'] == 0 and r['forwarded'] == [] and r['golden_all_pass']


def test_discover_finds_m8_blind_and_minimises_it():
    r = discover_mod.discover(make_runner('M8'), plan=FAST, shrink_budget=40)
    assert r['golden_all_pass']                       # golden tests alone would ship M8
    assert r['forwarded'] and r['forwarded'][0]['rules'] == []
    d = r['forwarded'][0]
    assert d['shrink']['to_records'] <= d['shrink']['from_records'] and d['shrink']['to_records'] <= 3


def test_challenge_regression_card_is_sealed_until_reveal():
    card = next(c for c in card_table() if c['port'] == 'M8')
    out = run_card('card-99', card, plan=FAST)
    s = json.dumps(out['sealed'])
    assert out['sealed']['verdict'] == 'PORT_DEFECT'
    for leak in ('M8', card['title'], 'catalogue mutant', card['patch'][0]['new']):
        assert leak not in s
    assert out['reveal']['outcome'].startswith('CORRECT') and out['reveal']['port'] == 'M8'
    assert out['sealed']['cases'][0]['money']                     # money read from the two outputs


def test_challenge_approved_release_found_by_boundary_mining():
    card = next(c for c in card_table() if c['port'] == 'FIX-PIC9_8V99_WRAP')
    out = run_card('card-98', card, plan=BOUNDARY_ONLY)
    assert out['sealed']['verdict'] == 'APPROVED_DIVERGENCE'
    assert out['sealed']['cases'][0]['strategy'] == 'boundary'
    assert out['reveal']['outcome'].startswith('CORRECT')


# ── server protocol (req 5.1, 6.2) ───────────────────────────────────────────
@pytest.fixture()
def base(monkeypatch):
    host = srv.ChallengeHost(seed=7)
    release = threading.Event()

    def fake_run_card(card_id, card, on_event=None, **kw):
        on_event({'type': 'step', 'step': 'golden', 'cobol_runs': 0})
        release.wait(10)
        return {'sealed': {'card': card_id, 'verdict': 'PORT_DEFECT', 'cases': []},
                'reveal': {'card': card_id, 'port': card['port'], 'outcome': 'CORRECT'}, 'case_files': []}
    monkeypatch.setattr('fuzz.challenge.run_card', fake_run_card)
    monkeypatch.setattr(srv, 'CHALLENGE', host)
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    from http.server import HTTPServer
    httpd = HTTPServer(('127.0.0.1', port), srv.SeanceHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{port}', host, release
    release.set()
    httpd.shutdown()
    httpd.server_close()


def _get(url):
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def _post(url, body, origin=None):
    h = {'Content-Type': 'application/json', **({'Origin': origin} if origin else {})}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h, method='POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_server_challenge_protocol(base):
    url, host, release = base
    code, cards = _get(url + '/api/challenge/cards')
    assert code == 200 and len(cards['cards']) == 27
    ports = {c['port'] for c in host.cards().values()}
    assert not any(p in json.dumps(cards) for p in ports)                # no port id in the deck listing
    code, st = _post(url + '/api/challenge/start', {'card': 'card-03'})
    assert code == 200
    run = st['run']
    assert _post(url + '/api/challenge/start', {'card': 'card-04'})[0] == 409   # one run at a time
    assert _get(f'{url}/api/challenge/reveal?run={run}')[0] == 409               # no reveal while running
    code, s = _get(f'{url}/api/challenge/status?run={run}&since=0')
    assert s['state'] == 'running' and 'result' not in s and host.cards()['card-03']['port'] not in json.dumps(s)
    release.set()
    for _ in range(50):
        if _get(f'{url}/api/challenge/status?run={run}')[1]['state'] == 'done':
            break
        time.sleep(0.1)
    code, v = _get(f'{url}/api/challenge/reveal?run={run}')
    assert code == 200 and v['port'] == host.cards()['card-03']['port']


@pytest.mark.parametrize('body', [{'card': 'card-99'}, {'card': 'M8'}, {'card': {'x': 1}}, {}])
def test_server_challenge_rejects_bad_cards(base, body):
    assert _post(base[0] + '/api/challenge/start', body)[0] == 400


def test_server_challenge_refuses_other_origins(base):
    assert _post(base[0] + '/api/challenge/start', {'card': 'card-01'}, origin='http://evil.example')[0] == 403


# ── ledger-driven rules added after the first measured run (req 1.4, 2.6) ───
@pytest.mark.parametrize('rules,port_error,expected', [
    ([], None, False),                                           # nothing declared
    (['D1'], None, False),                                       # PRESERVE_LEGACY never excuses a difference
    (['D9'], None, False),
    (['D5'], None, True),                                        # a declared correction
    (['D8'], 'RecordFormatError: record 2: price', True),        # refused, as declared
    (['D8'], None, False),                                       # D8 met but the port billed it (M20)
    (['D5', 'D8'], None, False),                                 # a broken declaration is never covered
])
def test_discovery_coverage_follows_the_ledger(rules, port_error, expected):
    assert discover_mod.covered(rules, port_error=port_error) is expected


def test_forensic_verdict_requires_the_declared_refusal():
    from fuzz.casefile import forensic_verdict
    proof = {'proof': 'PROVEN', 'causal_rules': ['D8']}
    assert forensic_verdict('FINANCIAL', None, proof, ['D8'])[0] == 'PORT_DEFECT'
    assert forensic_verdict('PY_REJECT', 'RecordFormatError: record 2', proof, ['D8'])[0] == 'APPROVED_DIVERGENCE'
    assert forensic_verdict('STRUCTURE', None, {'proof': 'PROVEN', 'causal_rules': ['D5']}, ['D5'])[0] == \
        'APPROVED_DIVERGENCE'


def test_field_sweep_is_generic_and_deterministic():
    """The field-validation sweep uses only the generator's generic malformed tokens, one field at a
    time, identically for every port (added after the measured M20 miss, 2026-11-28)."""
    from fuzz.discover import field_sweep
    from fuzz.generator import JUNK
    a, b = field_sweep(), field_sweep()
    assert a == b and 40 <= len(a) <= 72
    toks = {t.strip() for t in JUNK}
    for c in a:
        assert len(c['records']) == 2 and all(len(r) == 80 for r in c['records'])
        assert any(t and t in ''.join(c['records']) for t in toks)

