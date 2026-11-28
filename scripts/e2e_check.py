"""
End-to-end check of the real server process (not an in-process test server).

  python scripts\\e2e_check.py [port]

Starts `python server.py <port>` as a child process, exercises the UI page and
every API the UI calls (the same JSON shapes the buttons send), then stops the
child it started. Writes evidence/e2e-<UTC>.json. Default port 7979 so an
already-running server on 7878 is not touched.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def call(base, path, body=None, origin=None, timeout=180):
    h = {'Content-Type': 'application/json'}
    if origin:
        h['Origin'] = origin
    req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                 headers=h, method='GET' if body is None else 'POST')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return r.status, raw, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 7979
    base = f'http://127.0.0.1:{port}'
    origin = base
    proc = subprocess.Popen([sys.executable, 'server.py', str(port)], cwd=ROOT,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    checks = []

    def check(name, ok, detail=''):
        checks.append({'check': name, 'pass': bool(ok), 'detail': detail})
        print(('PASS ' if ok else 'FAIL ') + name + (f' — {detail}' if detail else ''))

    try:
        for _ in range(50):
            try:
                if call(base, '/health')[0] == 200:
                    break
            except OSError:
                time.sleep(0.2)
        code, raw, _ = call(base, '/')
        page = raw.decode('utf-8', 'replace')
        check('GET / serves Séance Trace 2.0 UI', code == 200 and 'Séance Trace' in page and 'Signature demonstration' in page)
        check('UI has no "parity confirmed" claim', 'parity confirmed' not in page.lower())

        code, raw, h = call(base, '/health', origin=origin)
        hj = json.loads(raw)
        check('health: cobol and python available', code == 200 and hj['cobol'] and hj['python'], str(hj))
        check('local origin echoed in CORS', h.get('Access-Control-Allow-Origin') == origin)

        form = {'inv_num': 1, 'customer': 'Acme Corporation', 'disc_pct': 10.0, 'tax_pct': 8.5,
                'items': [{'desc': 'Widget Pro', 'qty': 10, 'price': 100.0},
                          {'desc': 'Support Package', 'qty': 5, 'price': 500.0},
                          {'desc': 'Gadget Deluxe', 'qty': 2, 'price': 25.0}]}
        code, raw, _ = call(base, '/api/compare', form, origin)
        cj = json.loads(raw)
        check('form → /api/compare LIVE identical', code == 200 and cj['diff']['identical'], f"{cj['diff']['total_lines']} lines")
        code, raw, _ = call(base, '/api/trace', {'records': cj['records']}, origin)
        tj = json.loads(raw)
        check('form records → /api/trace MATCH', code == 200 and tj['verdict'] == 'MATCH')

        d4 = ['H000101TRUNCATION TEST CO            0100000000'.ljust(80), 'IBIG ORDER           100010000001'.ljust(80)]
        code, raw, _ = call(base, '/api/trace', {'records': d4}, origin)
        tj = json.loads(raw)
        delta = [f for d in tj['diffs'] for f in d['fields'].values() if f['category'] == 'FINANCIAL']
        check('default trace input (D4) → FINANCIAL + rule D4', tj['verdict'] == 'FINANCIAL'
              and 'D4' in [r['rule'] for r in tj['explanation']['rules']], f'{len(delta)} financial field diffs')

        code, raw, _ = call(base, '/api/counterexamples')
        lj = json.loads(raw)
        check('counterexample list (REPLAY)', code == 200 and lj['mode'] == 'REPLAY', f"{lj['count']} files")
        bad = []
        for it in [x for x in lj['items'] if x['rules']]:
            c2, r2, _ = call(base, '/api/counterexample?file=' + it['file'])
            one = json.loads(r2)
            c3, r3, _ = call(base, '/api/trace', {'records': one['records']}, origin)
            if c2 != 200 or c3 != 200:
                bad.append(it['file'])
        check('every labelled counterexample loads and re-runs live', not bad, ','.join(bad))

        code, raw, _ = call(base, '/api/evidence')
        ej = json.loads(raw)
        check('evidence ledger (REPLAY)', code == 200 and ej['mode'] == 'REPLAY' and ej['mutations'] is not None,
              f"mutation score {ej['mutations'] and ej['mutations']['mutation_score']['percent']}%")

        t0 = time.time()
        code, raw, _ = call(base, '/api/demo', {}, origin, timeout=300)
        dj = json.loads(raw)
        steps = {s['step']: s for s in dj.get('steps', [])}
        check('signature demo LIVE: flaw passes golden, caught, fix re-verified',
              code == 200 and dj.get('found') and steps[1]['passed_all'] and steps[6]['passed_all'],
              f'{time.time() - t0:.1f}s')

        check('UI has Forensic Case File panel', 'Forensic Case File' in page and 'runCaseFile' in page)
        code, raw, _ = call(base, '/api/ports')
        pj = json.loads(raw)
        check('ports list: canonical + 21 mutant ids', code == 200 and len(pj['ports']) == 22)
        code, raw, _ = call(base, '/api/casefile', {'records': d4, 'label': 'manual-d4-line-total-wraps.dat'}, origin)
        kj = json.loads(raw)
        check('case file LIVE: D4 -> APPROVED_DIVERGENCE, PROVEN by counterfactual replay',
              code == 200 and kj['verdict'] == 'APPROVED_DIVERGENCE' and kj['counterfactual']['proof'] == 'PROVEN'
              and kj['counterfactual']['causal_rules'] == ['D4'], kj.get('verdict_reason', '')[:80])
        m8 = next(x for x in lj['items'] if x['file'] == 'mut-M8-s2026.dat')
        one = json.loads(call(base, '/api/counterexample?file=' + m8['file'])[1])
        code, raw, _ = call(base, '/api/casefile', {'records': one['records'], 'port': 'M8'}, origin)
        kj = json.loads(raw)
        check('case file LIVE: seeded flaw M8 -> PORT_DEFECT', code == 200 and kj['verdict'] == 'PORT_DEFECT')
        check('evidence ledger includes counterfactual audits',
              ej.get('counterfactual_valid') is not None and ej.get('counterfactual_adversarial') is not None)

        code, _, h = call(base, '/api/trace', {'records': ['H']}, origin='http://evil.example')
        check('cross-origin POST refused', code == 403 and 'Access-Control-Allow-Origin' not in h)
        code, _, _ = call(base, '/api/trace', {'records': ['X' * 81]}, origin)
        check('bad record rejected with 400', code == 400)
        code, _, _ = call(base, '/api/counterexample?file=..%2Fserver.py')
        check('path traversal refused', code == 404)

        # Blind Defect Challenge on the real server process: one sealed card, played to the end.
        code, raw, _ = call(base, '/api/challenge/cards')
        cards = json.loads(raw)['cards'] if code == 200 else []
        check('challenge deck: 27 sealed cards', code == 200 and len(cards) == 27, f'{len(cards)} cards')
        code, raw, _ = call(base, '/api/challenge/start', {'card': 'card-01'}, origin)
        run = json.loads(raw).get('run') if code == 200 else None
        check('challenge start accepted', code == 200 and bool(run))
        code, _, _ = call(base, '/api/challenge/start', {'card': 'card-02'}, origin)
        check('second concurrent challenge refused (409)', code == 409)
        leak = re.compile(r'\bM\d{1,2}\b|FIX-|canonical|"patch"|"title"')
        code, raw, _ = call(base, f'/api/challenge/reveal?run={run}')
        check('reveal refused while running (409)', code == 409)
        leaked, state, seen_events, body = False, 'running', 0, {}
        t_end = time.time() + 240
        while time.time() < t_end:
            code, raw, _ = call(base, f'/api/challenge/status?run={run}&since={seen_events}')
            body = json.loads(raw)
            state = body['state']
            if state == 'running':
                leaked |= bool(leak.search(raw.decode('utf-8', 'replace')))
            seen_events = body['next']
            if state != 'running':
                break
            time.sleep(0.7)
        res = body.get('result') or {}
        check('challenge finished with a verdict', state == 'done' and bool(res.get('verdict')),
              f"{state} {res.get('verdict')} after {body.get('seconds')} s, {seen_events} events")
        check('nothing identifying the port sent before the end', not leaked)
        code, raw, _ = call(base, f'/api/challenge/reveal?run={run}')
        rv = json.loads(raw) if code == 200 else {}
        check('reveal after the run names the port and an outcome',
              code == 200 and bool(rv.get('port')) and bool(rv.get('outcome')),
              f"{rv.get('port')}: {rv.get('outcome')}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()

    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    rep = {'tool': 'scripts/e2e_check.py', 'observed': True, 'utc': utc, 'port': port, 'checks': checks,
           'all_passed': all(c['pass'] for c in checks)}
    out = os.path.join(ROOT, 'evidence', f'e2e-{utc}.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(rep, f, indent=2)
    print('evidence:', os.path.relpath(out, ROOT))
    return 0 if rep['all_passed'] else 1


if __name__ == '__main__':
    from fuzz.console import utf8_console
    utf8_console()
    sys.exit(main())
