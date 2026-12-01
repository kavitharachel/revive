"""Acceptance S2 (Kiro task K1): evidence-grounded Copilot over MCP. Written by Claude Code 2026-12-01.

Skipped until revive_mcp/ exists. Talks to the server exactly as Kiro does: a child process speaking
JSON-RPC 2.0 over stdio, started with the args in .kiro/settings/mcp.json.
Set REVIVE_ACCEPT_HEAVY=1 to also play one real card (writes one NEW evidence file).
"""
import ast
import json
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PKG = os.path.join(ROOT, 'revive_mcp')
pytestmark = pytest.mark.skipif(not os.path.isdir(PKG), reason='K1 not implemented yet (revive_mcp/ missing)')
TOOLS = {'list_pairs', 'list_cards', 'get_evidence', 'run_card', 'get_case'}
SEALED = re.compile(r'\b(M\d{1,2}|JM\d{1,2})\b|FIX-|canonical|"title"|"kind"|"expected"')


class Client:
    def __init__(self):
        with open(os.path.join(ROOT, '.kiro', 'settings', 'mcp.json'), encoding='utf-8') as f:
            cfg = json.load(f)['mcpServers']['revive']
        cmd = [sys.executable if cfg['command'] in ('python', 'python3') else cfg['command']] + cfg['args']
        self.p = subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, encoding='utf-8')
        self.n = 0

    def call(self, method, params=None, notify=False):
        msg = {'jsonrpc': '2.0', 'method': method}
        if params is not None:
            msg['params'] = params
        if not notify:
            self.n += 1
            msg['id'] = self.n
        self.p.stdin.write(json.dumps(msg) + '\n')
        self.p.stdin.flush()
        if notify:
            return None
        return json.loads(self.p.stdout.readline())

    def tool(self, name, **args):
        return self.call('tools/call', {'name': name, 'arguments': args})

    def close(self):
        self.p.stdin.close()
        self.p.terminate()
        self.p.wait(timeout=10)


@pytest.fixture
def mcp():
    c = Client()
    r = c.call('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {},
                              'clientInfo': {'name': 'acceptance', 'version': '1'}})
    assert r.get('result', {}).get('protocolVersion'), r
    c.call('notifications/initialized', notify=True)
    yield c
    c.close()


def _payload(resp):
    """Tool results: MCP content[0].text holding the JSON envelope (or structuredContent)."""
    res = resp['result']
    if 'structuredContent' in res:
        return res['structuredContent']
    return json.loads(res['content'][0]['text'])


def _is_error(resp):
    return 'error' in resp or resp.get('result', {}).get('isError') is True


def test_tools_list_is_exactly_the_five_tools(mcp):
    names = {t['name'] for t in mcp.call('tools/list')['result']['tools']}
    assert names == TOOLS


@pytest.mark.parametrize('name,args', [
    ('no_such_tool', {}),
    ('list_cards', {'pair': '../etc'}),
    ('get_evidence', {'run_id': '../../server'}),
    ('get_evidence', {'run_id': 'C:/Windows/win.ini'}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '../x', 'seed': 2026}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '15', 'seed': -1}),
    ('run_card', {'pair': 'cobol-python', 'card_id': '99', 'seed': 2026}),
    ('get_case', {'run_id': 'nope', 'case_no': 1}),
])
def test_hostile_arguments_are_rejected(mcp, name, args):
    assert _is_error(mcp.tool(name, **args))


def test_list_cards_reveals_ids_only(mcp):
    resp = mcp.tool('list_cards', pair='cobol-python')
    assert not _is_error(resp)
    text = json.dumps(_payload(resp))
    assert not SEALED.search(text), 'sealed identity leaked by list_cards'
    assert 'card-15' in text or '"15"' in text


def test_get_evidence_returns_the_envelope_with_repo_relative_paths(mcp):
    run_id = 'challenge-results-20261129T014856Z'
    env = _payload(mcp.tool('get_evidence', run_id=run_id))
    for k in ('run_id', 'evidence_path', 'code_fingerprint', 'generated_at', 'summary', 'untrusted_data'):
        assert k in env, k
    assert not os.path.isabs(env['evidence_path']) and ':' not in env['evidence_path']
    assert re.search(r'(?i)[a-z]:[\\/]|/home/|/users/', json.dumps(env)) is None


def test_package_opens_no_network_socket():
    banned = {'socket', 'http', 'urllib', 'requests', 'asyncio.streams', 'ssl'}
    for dirpath, _, files in os.walk(PKG):
        for fn in files:
            if fn.endswith('.py'):
                tree = ast.parse(open(os.path.join(dirpath, fn), encoding='utf-8').read())
                for node in ast.walk(tree):
                    mods = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                           [node.module or ''] if isinstance(node, ast.ImportFrom) else []
                    for m in mods:
                        assert m.split('.')[0] not in banned, f'{fn} imports {m}'


def test_steering_and_injection_tests_exist():
    assert os.path.exists(os.path.join(ROOT, '.kiro', 'steering', 'copilot.md'))
    assert os.path.exists(os.path.join(ROOT, 'tests', 'test_injection.py'))
    assert os.path.exists(os.path.join(ROOT, 'docs', 'reviews', 'K1-transcript.md'))


@pytest.mark.skipif(os.environ.get('REVIVE_ACCEPT_HEAVY') != '1', reason='set REVIVE_ACCEPT_HEAVY=1 to play a real card')
def test_run_card_15_matches_the_recorded_verdict_and_keeps_the_seal(mcp):
    env = _payload(mcp.tool('run_card', pair='cobol-python', card_id='15', seed=2026))
    assert env['summary'].get('verdict') == 'PORT_DEFECT'     # deck seed 1202: card 15 is M8 (recorded)
    assert not SEALED.search(json.dumps(env['summary']))
    case = _payload(mcp.tool('get_case', run_id=env['run_id'], case_no=1))
    assert case['summary'].get('verdict') == 'PORT_DEFECT'
    assert '999999.99' in json.dumps(case).replace(',', '')
