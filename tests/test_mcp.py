"""revive_mcp: protocol, allow-lists, envelope, isolation (spec: migration-court R1, R9)."""
import ast
import json
import os
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from revive_mcp import server, tools  # noqa: E402


def rpc(method, params=None, id_=1):
    return server.handle({'jsonrpc': '2.0', 'id': id_, 'method': method, 'params': params or {}})


def call(name, args):
    return rpc('tools/call', {'name': name, 'arguments': args})


def test_handshake_over_real_stdio_process():
    msgs = [{'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}},
            {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
            {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}]
    p = subprocess.run([sys.executable, '-E', '-s', '-m', 'revive_mcp.server'], cwd=ROOT, capture_output=True,
                       input=('\n'.join(json.dumps(m) for m in msgs) + '\n').encode(), timeout=60)
    lines = [json.loads(x) for x in p.stdout.decode().splitlines()]
    assert len(lines) == 2  # the notification gets no reply
    assert lines[0]['result']['protocolVersion'] == '2025-06-18'
    assert lines[1]['result']['tools']


def test_unsupported_protocol_version_falls_back():
    assert rpc('initialize', {'protocolVersion': '1999-01-01'})['result']['protocolVersion'] == '2025-06-18'


def test_tools_list_is_exactly_five():
    names = sorted(t['name'] for t in rpc('tools/list')['result']['tools'])
    assert names == ['get_case', 'get_evidence', 'list_cards', 'list_pairs', 'run_card']


@pytest.mark.parametrize('name,args', [
    ('delete_everything', {}),
    ('get_evidence', {'run_id': '../x'}),
    ('get_evidence', {'run_id': '..\\..\\cobol\\invoice.cob'}),
    ('get_evidence', {'run_id': 'not-in-index'}),
    ('get_evidence', {'run_id': 'a/b'}),
    ('get_evidence', {'run_id': 'x', 'path': 'C:/x'}),
    ('list_cards', {'pair': 'fortran-python'}),
    ('list_cards', {}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '../x', 'seed': 1}),
    ('run_card', {'pair': 'cobol-python', 'card_id': 'card-99', 'seed': 1}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': -1}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': 2147483648}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': True}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': '5'}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': 1, 'code': 'import os'}),
    ('get_case', {'run_id': 'x', 'case_no': 0}),
    ('get_case', {'run_id': 'x', 'case_no': 'one'}),
])
def test_allowlist_rejections_are_jsonrpc_errors(name, args):
    r = call(name, args)
    assert 'error' in r and r['error']['code'] == -32602, r


def test_unknown_method_and_garbage():
    assert rpc('resources/list')['error']['code'] == -32601
    assert server.handle(['not', 'an', 'object'])['error']['code'] == -32600
    assert server.handle({'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'arguments': {}}})['error']


def test_oversized_request_is_refused_without_crashing():
    big = b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"x":"' + b'A' * 1_100_000 + b'"}}\n'
    ping = b'{"jsonrpc":"2.0","id":2,"method":"ping"}\n'
    p = subprocess.run([sys.executable, '-E', '-s', '-m', 'revive_mcp.server'], cwd=ROOT, capture_output=True,
                       input=big + ping, timeout=60)
    out = [json.loads(x) for x in p.stdout.decode().splitlines()]
    assert out[0]['error']['code'] == -32600
    assert out[-1].get('id') == 2 and 'result' in out[-1]


def test_list_cards_ids_only_and_deck_is_fixed():
    r = call('list_cards', {'pair': 'cobol-python'})['result']['structuredContent']
    ids = r['summary']['card_ids']
    assert ids and all(i.startswith('card-') for i in ids)
    blob = json.dumps(r)
    for word in ('title', 'kind', 'expected', '"port"', 'M8'):
        assert word not in blob
    assert r['summary']['deck_seed'] == 1202


def test_envelope_fields_and_repo_relative_paths():
    idx = tools._index()
    assert idx, 'no evidence files indexed'
    rid = next(k for k in idx if k.startswith('challenge-results-2'))
    env = call('get_evidence', {'run_id': rid})['result']['structuredContent']
    for k in ('run_id', 'evidence_path', 'code_fingerprint', 'generated_at', 'summary', 'untrusted_data'):
        assert k in env
    assert not os.path.isabs(env['evidence_path']) and '\\' not in env['evidence_path']
    assert os.path.exists(os.path.join(ROOT, env['evidence_path']))
    blob = json.dumps(env)
    assert os.path.expanduser('~') not in blob


def test_index_contains_only_the_two_evidence_families():
    for rid, path in tools._index().items():
        rel = os.path.relpath(path, tools.EVIDENCE).replace('\\', '/')
        assert rel.startswith('challenge-results-') or rel.startswith('casefiles/')


def test_revive_mcp_imports_no_network_modules():
    banned = {'socket', 'http', 'urllib', 'requests', 'asyncio', 'socketserver', 'ssl', 'ftplib', 'smtplib'}
    for fn in os.listdir(os.path.join(ROOT, 'revive_mcp')):
        if fn.endswith('.py'):
            tree = ast.parse(open(os.path.join(ROOT, 'revive_mcp', fn), encoding='utf-8').read())
            for n in ast.walk(tree):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else \
                    [n.module or ''] if isinstance(n, ast.ImportFrom) else []
                for m in mods:
                    assert m.split('.')[0] not in banned, (fn, m)


def test_run_card_result_never_contains_sealed_identity(monkeypatch, tmp_path):
    monkeypatch.setattr(tools, 'EVIDENCE', str(tmp_path))
    row = {'port': 'M8', 'kind': 'regression', 'equivalent': False, 'title': 'SECRET TITLE', 'expected': 'CAUGHT',
           'verdict': 'PORT_DEFECT', 'outcome': 'CAUGHT (secret)', 'golden_all_pass': True, 'cases_run': 5,
           'discrepancies_found': 1, 'stop_reason': 'x',
           'cases': [{'strategy': 's', 'found_at_case': 3, 'verdict': 'PORT_DEFECT', 'verdict_reason': 'r',
                      'money': [{'field': 'grand_total', 'cobol': '1.00', 'port': '2.00',
                                'delta_port_minus_cobol': '1.00'}],
                      'minimal_records': ['H1'], 'ledger_rules_input': [], 'shrink': None}]}

    def fake_run(cmd, **kw):
        with open(cmd[cmd.index('--out') + 1], 'w', encoding='utf-8') as f:
            json.dump(row, f)
        return subprocess.CompletedProcess(cmd, 0, '', '')
    monkeypatch.setattr(tools.subprocess, 'run', fake_run)
    monkeypatch.setattr('fuzz.cobol_platform.free_mb', lambda: 2000)
    env = call('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': 2026})['result']['structuredContent']
    blob = json.dumps(env)
    for secret in ('SECRET TITLE', 'M8', 'CAUGHT', 'regression'):
        assert secret not in blob
    assert env['summary']['verdict'] == 'PORT_DEFECT'
    assert env['run_id'] in tools._index()
    case = call('get_case', {'run_id': env['run_id'], 'case_no': 1})['result']['structuredContent']
    assert case['summary']['money'][0]['port'] == '2.00'
    assert 'M8' not in json.dumps(case)


def test_run_card_refuses_when_memory_is_low(monkeypatch):
    monkeypatch.setattr('fuzz.cobol_platform.free_mb', lambda: 100)
    r = call('run_card', {'pair': 'cobol-python', 'card_id': 'card-15', 'seed': 1})['result']
    assert r['isError'] is True and 'free memory' in r['content'][0]['text']
