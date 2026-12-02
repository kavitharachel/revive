"""
Real-browser usability check of the REVIVE Command Center.

Drives a real Microsoft Edge (headless) through the Chrome DevTools Protocol with a minimal standard-library WebSocket client:
real mouse clicks, real key events, a 360 px mobile viewport, offline and slow-network emulation. Nothing is mocked: it talks to
the running REVIVE server (default http://127.0.0.1:7878). Writes evidence/browser-check-<UTC>.json and screenshots.

  python scripts\\browser_check.py [--base http://127.0.0.1:7878] [--live]

--live also plays one Blind Challenge card (real COBOL run, up to ~2 min) and checks the LIVE result appears in the Command Center.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
SHOTS = os.path.join(ROOT, 'docs', 'screenshots')
RUN = 'case-mut-M8-s2026-M8-49aadef61c87'


class WS:
    def __init__(self, url: str):
        assert url.startswith('ws://')
        host, rest = url[5:].split('/', 1)
        h, p = host.split(':')
        self.s = socket.create_connection((h, int(p)), timeout=60)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f'GET /{rest} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n'
                        f'Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n').encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            buf += self.s.recv(4096)
        assert b' 101 ' in buf.split(b'\r\n')[0], buf[:200]
        self.rest = buf.split(b'\r\n\r\n', 1)[1]

    def _read(self, n: int) -> bytes:
        while len(self.rest) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise ConnectionError('closed')
            self.rest += chunk
        out, self.rest = self.rest[:n], self.rest[n:]
        return out

    def send(self, text: str) -> None:
        data = text.encode('utf-8')
        head = bytes([0x81])
        n = len(data)
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack('>H', n)
        else:
            head += bytes([0x80 | 127]) + struct.pack('>Q', n)
        mask = os.urandom(4)
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self) -> str:
        msg = b''
        while True:
            b1, b2 = self._read(2)
            fin, op, ln = b1 & 0x80, b1 & 0x0F, b2 & 0x7F
            if ln == 126:
                ln = struct.unpack('>H', self._read(2))[0]
            elif ln == 127:
                ln = struct.unpack('>Q', self._read(8))[0]
            payload = self._read(ln)
            if op == 0x9:
                continue
            if op == 0x8:
                raise ConnectionError('closed by peer')
            msg += payload
            if fin:
                return msg.decode('utf-8')


class Browser:
    def __init__(self, port: int = 9333):
        self.port = port
        self.udd = tempfile.mkdtemp(prefix='revive-edge-')
        self.proc = subprocess.Popen([EDGE, '--headless=new', '--disable-gpu', '--no-first-run', f'--remote-debugging-port={port}',
                                      f'--user-data-dir={self.udd}', '--window-size=1440,900', 'about:blank'],
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        url = None
        for _ in range(60):
            try:
                targets = json.load(urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=2))
                url = next(t['webSocketDebuggerUrl'] for t in targets if t.get('type') == 'page')
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        if not url:
            raise RuntimeError('Edge did not start')
        self.ws, self.n, self.events, self.errors = WS(url), 0, [], []
        for d in ('Page', 'Runtime', 'Network', 'Log'):
            self.call(f'{d}.enable')

    def call(self, method: str, **params):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({'id': mid, 'method': method, 'params': params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get('id') == mid:
                if 'error' in m:
                    raise RuntimeError(f'{method}: {m["error"]}')
                return m.get('result', {})
            if m.get('method') == 'Runtime.exceptionThrown':
                self.errors.append(m['params']['exceptionDetails'].get('exception', {}).get('description', 'exception')[:300])
            elif m.get('method') == 'Log.entryAdded' and m['params']['entry'].get('level') == 'error':
                self.events.append(m['params']['entry'].get('text', '')[:200])

    def js(self, expr: str):
        r = self.call('Runtime.evaluate', expression=expr, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in r:
            raise RuntimeError(r['exceptionDetails'].get('exception', {}).get('description', 'js error')[:300])
        return r['result'].get('value')

    def wait(self, expr: str, timeout: float = 25.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                v = self.js(expr)
                if v:
                    return v
            except RuntimeError:
                pass
            time.sleep(0.3)
        return None

    def goto(self, url: str, fresh: bool = True) -> None:
        if fresh:                      # a pasted link opens a new page: leave the old one first
            self.call('Page.navigate', url='about:blank')
            self.wait('location.href === "about:blank"')
        self.call('Page.navigate', url=url)
        self.wait('document.readyState === "complete"')

    def viewport(self, w: int, h: int, mobile: bool = False) -> None:
        self.call('Emulation.setDeviceMetricsOverride', width=w, height=h, deviceScaleFactor=1, mobile=mobile)

    def click(self, selector: str) -> bool:
        box = self.js(f'(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return null; '
                      f'e.scrollIntoView({{block:"center"}}); const r = e.getBoundingClientRect(); '
                      f'return [r.left + r.width/2, r.top + r.height/2]; }})()')
        if not box:
            return False
        for t in ('mousePressed', 'mouseReleased'):
            self.call('Input.dispatchMouseEvent', type=t, x=box[0], y=box[1], button='left', clickCount=1)
        return True

    def key(self, key: str, code: str, vk: int, text: str | None = None) -> None:
        for t in ('keyDown', 'keyUp'):
            extra = {'text': text} if (text and t == 'keyDown') else {}
            self.call('Input.dispatchKeyEvent', type=t, key=key, code=code, windowsVirtualKeyCode=vk, **extra)

    def shot(self, name: str, selector: str | None = None) -> str:
        clip = None
        # sticky bars would be drawn over the middle of a full-page capture: un-stick them for the picture only
        self.js('document.querySelectorAll(".app-nav, #bc-session").forEach(e => e.style.position = "static"); 1')
        if selector:
            r = self.js(f'(() => {{ const e = document.querySelector({json.dumps(selector)}); const b = e.getBoundingClientRect(); '
                        f'return [b.left + scrollX, b.top + scrollY, b.width, b.height]; }})()')
            clip = {'x': r[0], 'y': r[1], 'width': r[2], 'height': r[3], 'scale': 1}
        args = {'format': 'png', 'captureBeyondViewport': True}
        if clip:
            args['clip'] = clip
        data = self.call('Page.captureScreenshot', **args)['data']
        path = os.path.join(SHOTS, name)
        with open(path, 'wb') as f:
            f.write(base64.b64decode(data))
        return os.path.relpath(path, ROOT).replace('\\', '/')

    def close(self) -> None:
        try:
            self.call('Browser.close')
        except Exception:  # noqa: BLE001
            pass
        self.proc.terminate()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default='http://127.0.0.1:7878')
    ap.add_argument('--live', action='store_true')
    a = ap.parse_args(argv)
    base = a.base.rstrip('/')
    checks: list[dict] = []
    shots: list[str] = []

    def check(name, ok, detail=''):
        checks.append({'name': name, 'pass': bool(ok), 'detail': str(detail)[:400]})
        print(('PASS ' if ok else 'FAIL ') + name + (f' -- {detail}' if detail and not ok else ''), flush=True)

    b = Browser()
    try:
        # ── desktop ────────────────────────────────────────────────────────────
        b.viewport(1440, 900)
        b.goto(f'{base}/#command-center?run={RUN}&tab=money')
        ok = b.wait('document.querySelector("#release-decision .big") && document.querySelector("#release-decision .big").textContent.includes("RELEASE BLOCKED")')
        check('desktop: decision banner shows RELEASE BLOCKED for the M8 case', ok)
        check('desktop: money headline is read from the report', '-1156068.82' in (b.js('document.querySelector("#impact") && document.querySelector("#impact").textContent') or ''))
        check('desktop: human-decision line is visible', 'A person decides' in (b.js('document.querySelector("#release-decision").textContent') or ''))
        check('desktop: court docket shows prosecution, defence and bench',
              all(w in (b.js('document.querySelector("#court").textContent') or '') for w in ('PROSECUTION', 'Prosecution', 'Defence', 'Bench')) or
              all(w.lower() in (b.js('document.querySelector("#court").textContent.toLowerCase()') or '') for w in ('prosecution', 'defence', 'bench')))
        check('desktop: no horizontal overflow', b.js('document.documentElement.scrollWidth <= window.innerWidth + 1'),
              b.js('document.documentElement.scrollWidth + " > " + window.innerWidth'))
        shots.append(b.shot('final-desktop-command-center.png', '#command-center'))

        for tab, needle in (('evidence', 'Provenance'), ('assurance', 'Open printable report'), ('repair', 'regression cards'), ('money', 'Read from the two real outputs')):
            clicked = b.click(f'#cc-tab-{tab}')
            ok = b.wait(f'document.querySelector("#cc-pane").textContent.includes({json.dumps(needle)})')
            check(f'desktop: click tab "{tab}" shows its content', clicked and ok, 'not found' if not clicked else '')
            if tab == 'repair':
                txt = b.js('document.querySelector("#cc-pane").textContent') or ''
                check('repair tab: shows recorded tallies and says a person decides', 'Repair proposed' in txt and 'awaiting human approval' in txt.lower())
                shots.append(b.shot('final-desktop-repair.png', '#command-center'))
            if tab == 'assurance':
                link = b.js('document.querySelector("#cc-pane .cc-links a").href')
                check('assurance tab: report link points at the server', bool(link) and '/api/assurance?run=' in link, link)
                shots.append(b.shot('final-desktop-assurance.png', '#command-center'))
            if tab == 'evidence':
                shots.append(b.shot('final-desktop-evidence.png', '#command-center'))

        # Copilot: chip, typed text, unmatched text
        b.click('#cc-chips [data-q="Q3"]')
        ok = b.wait('document.querySelector("#cc-chat").textContent.includes("Money differences read from")')
        chat = b.js('document.querySelector("#cc-chat").textContent') or ''
        check('copilot: chip Q3 answers with money rows, NO AI label and the run id', ok and 'NO AI' in chat and RUN in chat)
        b.js('document.getElementById("cc-text").focus()')
        b.call('Input.insertText', text='why was this blocked?')
        b.key('Enter', 'Enter', 13, '\r')
        ok = b.wait('document.querySelector("#cc-chat").textContent.includes("ruled PORT_DEFECT")')
        check('copilot: typed question + Enter key is answered from evidence', ok)
        b.js('document.getElementById("cc-text").value = ""; document.getElementById("cc-text").focus()')
        b.call('Input.insertText', text='sing me a song')
        b.key('Enter', 'Enter', 13, '\r')
        ok = b.wait('document.querySelector("#cc-chat").textContent.includes("five fixed questions")')
        check('copilot: an unmatched question is refused, not guessed', ok)
        shots.append(b.shot('final-desktop-copilot.png', '#command-center'))

        # keyboard navigation
        b.click('#cc-tab-money')
        b.js('document.getElementById("cc-tab-money").focus()')
        b.key('ArrowRight', 'ArrowRight', 39)
        sel = b.js('document.querySelector(".cc-tab[aria-selected=true]").dataset.tab')
        check('keyboard: ArrowRight moves to the next tab', sel == 'evidence', sel)
        b.key('ArrowLeft', 'ArrowLeft', 37)
        check('keyboard: ArrowLeft moves back', b.js('document.querySelector(".cc-tab[aria-selected=true]").dataset.tab') == 'money')
        b.js('document.getElementById("cc-tab-money").focus()')
        seen = []
        for _ in range(12):
            b.key('Tab', 'Tab', 9)
            seen.append(b.js('(document.activeElement.id || document.activeElement.className || document.activeElement.tagName)'))
        check('keyboard: Tab reaches the Copilot question buttons and the input', 'cc-text' in seen or 'cc-chip' in ' '.join(map(str, seen)), seen)
        check('keyboard: tabs and buttons show a focus outline',
              b.js('(() => { const s = [...document.styleSheets].map(x => { try { return [...x.cssRules].map(r => r.cssText).join("") } catch (e) { return "" } }).join(""); return /cc-chip:focus-visible/.test(s) && /cc-tab:focus-visible/.test(s); })()'))

        # deep links and bad links
        b.goto(f'{base}/#command-center?run={RUN}&tab=repair&q=Q4')
        ok = b.wait('document.querySelector(".cc-tab[aria-selected=true]") && document.querySelector(".cc-tab[aria-selected=true]").dataset.tab === "repair" && document.querySelector("#cc-chat").textContent.includes("UNRESOLVED")')
        check('deep link: run + tab + question restores the view and asks', ok)
        b.goto(f'{base}/#command-center?run=../../etc/passwd&tab=nonsense&q=Q9')
        ok = b.wait('document.querySelector("#release-decision").textContent.includes("A person decides")')
        txt = b.js('document.querySelector("#release-decision").textContent') or ''
        check('deep link: a hostile or unknown link falls back to the default candidate', ok and 'Select a release candidate' not in txt and 'Loading' not in txt, txt[:120])

        # changing only the hash of the open page (back/forward, pasted into the same tab) updates the view too
        b.wait('document.querySelector("#release-decision").textContent.includes("A person decides")')
        b.js(f'location.hash = "#command-center?run={RUN}&tab=evidence"')
        check('deep link: changing the hash of the open page switches tab without a reload',
              bool(b.wait('document.querySelector(".cc-tab[aria-selected=true]").dataset.tab === "evidence"', 15)))

        # loading and error states
        b.goto(f'{base}/#command-center?run={RUN}&tab=money')
        b.wait('document.querySelector("#impact")')
        b.call('Network.emulateNetworkConditions', offline=False, latency=1800, downloadThroughput=-1, uploadThroughput=-1)
        b.js('window.__t = ccSelect(cc.items[0].id); 1')
        time.sleep(0.4)
        loading = b.js('document.querySelector("#release-decision").textContent') or ''
        check('loading state: the banner says Loading while evidence is fetched on a slow connection', 'Loading' in loading, loading[:80])
        b.js('window.__t')
        b.call('Network.emulateNetworkConditions', offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        b.wait('!document.querySelector("#release-decision").textContent.includes("Loading")')
        b.call('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
        b.click('#cc-chips [data-q="Q1"]')
        ok = b.wait('document.querySelector("#cc-chat").textContent.includes("refused")', 30)
        check('error state: offline question shows a refusal message instead of hanging', ok)
        b.call('Network.emulateNetworkConditions', offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        check('error state: the Ask button is usable again', b.js('!document.getElementById("cc-send").disabled'))

        # assurance report page in the browser (CSP, no script)
        b.goto(f'{base}/api/assurance?run={RUN}&format=html')
        title = b.js('document.title') or ''
        check('assurance report page opens in the browser, printable HTML without scripts',
              'assurance report' in title.lower() and b.js('document.scripts.length === 0'), title)
        shots.append(b.shot('final-desktop-assurance-report.png'))

        # ── mobile 360 px ──────────────────────────────────────────────────────
        b.viewport(360, 800, mobile=True)
        b.goto(f'{base}/#command-center?run={RUN}&tab=money&q=Q1')
        b.wait('document.querySelector("#impact")')
        b.wait('document.querySelector("#cc-chat").textContent.includes("Blocked")')
        over = b.js('document.documentElement.scrollWidth <= 361')
        check('mobile 360: page has no horizontal scroll', over, b.js('document.documentElement.scrollWidth'))
        offenders = b.js('''[...document.querySelectorAll("#command-center *")].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.right > 362 && getComputedStyle(e).position !== "fixed"; }).slice(0, 5).map(e => (e.id || e.className || e.tagName) + ":" + Math.round(e.getBoundingClientRect().right))''')
        check('mobile 360: nothing inside the Command Center is wider than the screen', not offenders, offenders)
        check('mobile 360: banner, court and copilot are all present', b.js('!!document.querySelector("#release-decision .big") && !!document.querySelector("#court .cc-card") && !!document.querySelector("#cc-chat")'))
        shots.append(b.shot('final-mobile-command-center.png', '#command-center'))
        b.click('#cc-tab-repair')
        b.wait('document.querySelector("#cc-pane").textContent.includes("regression cards")')
        check('mobile 360: repair tab usable', b.js('document.documentElement.scrollWidth <= 361'), b.js('document.documentElement.scrollWidth'))
        shots.append(b.shot('final-mobile-repair.png', '#command-center'))

        # ── live play (optional, real engine) ──────────────────────────────────
        if a.live:
            b.viewport(1440, 900)
            b.goto(f'{base}/#command-center')
            b.wait('document.querySelectorAll(".bc-card").length > 0')
            b.click('.bc-card')
            ok = b.wait('[...document.querySelectorAll(".cc-item")].some(e => e.textContent.includes("LIVE"))', 180)
            check('live: playing one card adds a LIVE result to the Command Center', ok)
            if ok:
                b.click('.cc-item')
                b.wait('document.querySelector("#release-decision").textContent.includes("A person decides")', 60)
                txt = b.js('document.querySelector("#release-decision").textContent') or ''
                check('live: the banner for the live result shows a ruling and the human-decision line', 'A person decides' in txt, txt[:100])
                b.click('#cc-chips [data-q="Q3"]')
                check('live: the Copilot answers from the live session', bool(b.wait('document.querySelector("#cc-chat").textContent.includes("LIVE")', 20)))
                shots.append(b.shot('final-desktop-live-result.png', '#command-center'))

        check('no uncaught JavaScript exception in the whole session', not b.errors, b.errors[:3])
    finally:
        b.close()
    utc = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    doc = {'schema': 'revive.browser-check/1', 'tool': 'scripts/browser_check.py', 'observed': True, 'utc': utc,
           'browser': 'Microsoft Edge headless via Chrome DevTools Protocol (real clicks and key events)', 'base': base,
           'live_played': a.live, 'passed': sum(c['pass'] for c in checks), 'total': len(checks),
           'all_passed': all(c['pass'] for c in checks), 'checks': checks, 'screenshots': shots,
           'not_covered': ['screen reader output', 'Firefox and Safari', 'a physical phone (360 px is emulated)']}
    path = os.path.join(ROOT, 'evidence', f'browser-check-{utc}.json')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    print(f"{doc['passed']}/{doc['total']} checks passed; evidence: {os.path.relpath(path, ROOT)}")
    return 0 if doc['all_passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
