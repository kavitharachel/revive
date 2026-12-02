"""Minimal MCP server over stdio (newline-delimited JSON-RPC 2.0). Opens no network port."""
from __future__ import annotations

import json
import os
import sys

if os.path.dirname(os.path.dirname(os.path.abspath(__file__))) not in sys.path:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from revive_mcp import tools  # noqa: E402

SUPPORTED = ('2025-06-18', '2025-03-26', '2024-11-05')
MAX_LINE = 1_000_000


def _err(id_, code, msg):
    return {'jsonrpc': '2.0', 'id': id_, 'error': {'code': code, 'message': msg}}


def handle(req) -> dict | None:
    if not isinstance(req, dict) or req.get('jsonrpc') != '2.0' or not isinstance(req.get('method'), str):
        return _err(req.get('id') if isinstance(req, dict) else None, -32600, 'invalid request')
    id_, method, params = req.get('id'), req['method'], req.get('params') or {}
    if 'id' not in req:  # notification
        return None
    if not isinstance(params, dict):
        return _err(id_, -32602, 'params must be an object')
    if method == 'initialize':
        v = params.get('protocolVersion')
        return {'jsonrpc': '2.0', 'id': id_, 'result': {
            'protocolVersion': v if v in SUPPORTED else SUPPORTED[0],
            'capabilities': {'tools': {'listChanged': False}},
            'serverInfo': {'name': 'revive', 'version': '1.0.0'}}}
    if method == 'ping':
        return {'jsonrpc': '2.0', 'id': id_, 'result': {}}
    if method == 'tools/list':
        lst = [{'name': n, 'description': s['description'],
                'inputSchema': {'type': 'object', 'properties': s['props'], 'required': s['required'],
                                'additionalProperties': False}} for n, s in tools.TOOLS.items()]
        return {'jsonrpc': '2.0', 'id': id_, 'result': {'tools': lst}}
    if method == 'tools/call':
        name = params.get('name')
        if not isinstance(name, str):
            return _err(id_, -32602, 'tool name required')
        try:
            env = tools.call(name, params.get('arguments', {}))
        except tools.ToolError as e:
            return _err(id_, -32602, str(e))
        except tools.ToolFailure as e:
            return {'jsonrpc': '2.0', 'id': id_, 'result': {'isError': True,
                                                            'content': [{'type': 'text', 'text': str(e)}]}}
        except Exception as e:  # noqa: BLE001
            return _err(id_, -32603, f'internal error: {type(e).__name__}')
        return {'jsonrpc': '2.0', 'id': id_, 'result': {
            'isError': False, 'structuredContent': env,
            'content': [{'type': 'text', 'text': json.dumps(env, ensure_ascii=False)}]}}
    return _err(id_, -32601, 'method not found')


def main() -> int:
    out = sys.stdout
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding='utf-8')
        except Exception:  # noqa: BLE001
            pass
    inp = sys.stdin.buffer
    while True:
        line = inp.readline(MAX_LINE + 1)
        if not line:
            return 0
        if len(line) > MAX_LINE and not line.endswith(b'\n'):
            while True:  # drain the oversized request
                rest = inp.readline(MAX_LINE)
                if not rest or rest.endswith(b'\n'):
                    break
            resp = _err(None, -32600, 'request too large')
        elif not line.strip():
            continue
        else:
            try:
                resp = handle(json.loads(line.decode('utf-8')))
            except (ValueError, UnicodeDecodeError):
                resp = _err(None, -32700, 'parse error')
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False) + '\n')
            out.flush()


if __name__ == '__main__':
    sys.exit(main())
