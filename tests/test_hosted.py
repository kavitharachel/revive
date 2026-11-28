"""Hosted mode (server.py --hosted) and the platform layer (fuzz/cobol_platform.py).

No COBOL is run here: only routing, origin, rate-limit and path logic. The Linux build itself is
NOT tested on this Windows machine (no Docker/WSL); scripts/linux_gate.py is the Linux check.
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
from fuzz import cobol_platform as cp  # noqa: E402


@pytest.fixture
def hosted(monkeypatch):
    monkeypatch.setitem(srv.HOSTED, 'on', True)
    monkeypatch.setitem(srv.HOSTED, 'origins', frozenset({'https://revive.example.app'}))
    monkeypatch.setitem(srv.HOSTED, 'trust_proxy', False)
    monkeypatch.setattr(srv, '_RATE', {})
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(('127.0.0.1', port), srv.SeanceHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{port}'
    httpd.shutdown()
    httpd.server_close()


def _req(url, body=None, origin=None):
    h = {'Content-Type': 'application/json', **({'Origin': origin} if origin else {})}
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers=h, method='GET' if body is None else 'POST')
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_hosted_mode_exposes_only_the_allowlist(hosted):
    st, body = _req(hosted + '/health')
    assert st == 200 and body['hosted'] is True and 'demo' not in body['features']
    assert _req(hosted + '/api/compare', {'x': 1})[0] == 404      # free-form invoice endpoint off
    assert _req(hosted + '/api/demo', {})[0] == 404
    assert _req(hosted + '/api/nope')[0] == 404
    assert _req(hosted + '/api/challenge/cards')[0] == 200


def test_hosted_origins(hosted):
    assert _req(hosted + '/api/challenge/start', {'card': 'bad'}, origin='https://evil.example')[0] == 403
    # allowed origin reaches validation (400 for a malformed card id), not the origin check
    assert _req(hosted + '/api/challenge/start', {'card': 'bad'}, origin='https://revive.example.app')[0] == 400


def test_rate_limit_window(monkeypatch):
    monkeypatch.setattr(srv, '_RATE', {})
    t = 1000.0
    for _ in range(srv.RATE_MAX_CHALLENGES):
        assert srv._rate_ok('1.2.3.4', 'challenge', now=t)
    assert not srv._rate_ok('1.2.3.4', 'challenge', now=t)
    assert srv._rate_ok('5.6.7.8', 'challenge', now=t)                 # per client
    assert srv._rate_ok('1.2.3.4', 'challenge', now=t + srv.RATE_WINDOW_SEC + 1)   # window slides


def test_local_mode_unchanged():
    assert srv.HOSTED['on'] is False
    assert srv._origin_allowed(None) and srv._origin_allowed('http://localhost:7878')
    assert not srv._origin_allowed('https://revive.example.app')


def test_platform_paths_on_this_machine():
    if cp.IS_WINDOWS:
        assert cp.INVOICE_BIN.endswith(os.path.join('cobol', 'invoice.exe'))
        assert 'libcob-4.dll' in cp.RUNTIME_DLLS and cp.cobc_path().endswith('cobc.exe')
    else:
        assert cp.INVOICE_BIN.endswith(os.path.join('cobol', 'invoice')) and cp.RUNTIME_DLLS == []
    assert cp.free_mb() != 0
