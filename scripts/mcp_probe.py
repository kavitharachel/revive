#!/usr/bin/env python3
"""Drive the revive MCP server over real stdio, exactly as an MCP client would.

    python scripts/mcp_probe.py <card> <seed>

Prints the tool calls (names + arguments) and the results. This is a hand-run probe from a script:
it is NOT a Kiro agent calling the tools. Provenance of any transcript made with it must say so.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    card, seed = sys.argv[1], int(sys.argv[2])
    p = subprocess.Popen([sys.executable, '-E', '-s', '-m', 'revive_mcp.server'], cwd=ROOT, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True, encoding='utf-8')

    def rpc(i, method, params=None):
        p.stdin.write(json.dumps({'jsonrpc': '2.0', 'id': i, 'method': method, 'params': params or {}}) + '\n')
        p.stdin.flush()
        return json.loads(p.stdout.readline())

    rpc(1, 'initialize', {'protocolVersion': '2025-06-18'})
    names = [t['name'] for t in rpc(2, 'tools/list')['result']['tools']]
    print('tools:', names)
    args = {'pair': 'cobol-python', 'card_id': card, 'seed': seed}
    print('CALL run_card', json.dumps(args))
    r = rpc(3, 'tools/call', {'name': 'run_card', 'arguments': args})
    if 'error' in r or r['result'].get('isError'):
        print('RESULT', json.dumps(r, indent=2))
        return 1
    env = r['result']['structuredContent']
    print('RESULT', json.dumps(env, indent=2)[:3000])
    n = env['summary'].get('case_count') or 0
    if n:
        a2 = {'run_id': env['run_id'], 'case_no': 1}
        print('CALL get_case', json.dumps(a2))
        print('RESULT', json.dumps(rpc(4, 'tools/call', {'name': 'get_case', 'arguments': a2})['result']['structuredContent'], indent=2)[:3000])
    p.stdin.close()
    p.wait(timeout=10)
    return 0


if __name__ == '__main__':
    sys.exit(main())
