"""
Real-browser usability check of the REVIVE app: seven sidebar views (Overview, Migration Court, Blind Challenge, Repair Studio,
Evidence Vault, Assurance, Kiro Integration) and the evidence-assistant drawer. Old #command-center?... links open the court view.

Drives a real Microsoft Edge (headless) through the Chrome DevTools Protocol with a minimal standard-library WebSocket client:
real mouse clicks, real key events, a 360 px mobile viewport, offline and slow-network emulation. Nothing is mocked: it talks to
the running REVIVE server (default http://127.0.0.1:7878). Writes evidence/browser-check-<UTC>.json and screenshots.

  python scripts\\browser_check.py [--base http://127.0.0.1:7878] [--live]

--live also plays one Blind Challenge card (real COBOL run, up to ~2 min) and checks the LIVE result appears in the Migration Court.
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

# ── page probes (null-safe: a missing element makes a check FAIL, it never raises) ──────────────────────────────
BANNER = '(document.querySelector("#release-decision")?.textContent || "")'
BANNER_DONE = f'{BANNER}.includes("A person decides")'
PANE = '(document.querySelector("#cc-pane")?.textContent || "")'
SEL_TAB = '(document.querySelector(".cc-tab[aria-selected=true]")?.dataset.tab || null)'
ACTIVE = ('(document.activeElement ? (document.activeElement.id || String(document.activeElement.className) '
          '|| document.activeElement.tagName) : null)')
DRAWER_OPEN = '(!document.getElementById("copilot").hidden && !!document.querySelector("#cc-chips .cc-chip"))'
DRAWER_CLOSED = 'document.getElementById("copilot").hidden'
SIDEBAR_OPEN = ('(document.getElementById("sidebar").classList.contains("open") '
                '&& Math.abs(document.getElementById("sidebar").getBoundingClientRect().left) < 1)')   # slide-in finished
# closed AND slid fully off-screen: while it slides out (0.2 s) the sidebar (z-index 30) still covers the ☰ button (z-index 25)
SIDEBAR_CLOSED = ('(!document.getElementById("sidebar").classList.contains("open") '
                  '&& document.getElementById("sidebar").getBoundingClientRect().right <= 0)')
_LAST_ANS = '[...document.querySelectorAll("#cc-chat .cc-msg .ans")].pop()'
LAST_MSG = f'({_LAST_ANS}?.closest(".cc-msg")?.textContent || "")'
LAST_HAS_MONEY_TABLE = f'!!{_LAST_ANS}?.querySelector("table.cc-t tr td")'
COURT_STAGES = ('(() => { const st = [...document.querySelectorAll("#court .journey .stage")]; '
                'return {n: st.length, titles: st.map(s => (s.querySelector("h3")?.textContent || "").trim()), '
                'outcomes: st.map(s => (s.querySelector(".out")?.textContent || "").trim()), '
                'visible: st.length > 0 && st.every(s => s.getBoundingClientRect().width > 0)}; })()')
# Stage 1 = prosecution (regression allegation), stage 2 = defence (declared correction), stage 3 = bench (verdict)
STAGE_TITLES = ('Regression allegation', 'Declared correction verification', 'Final verdict')
FOCUS_RING = ('(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e); '
              'return {el: e.id || String(e.className), focusVisible: e.matches(":focus-visible"), style: s.outlineStyle, '
              'width: parseFloat(s.outlineWidth) || 0}; })()')
# Elements wider than the 360 px screen, unless they sit inside a box that the user can scroll sideways and that itself fits
MOBILE_OFFENDERS = '''(() => { const root = document.querySelector("#command-center"); if (!root) return ["#command-center missing"];
  const W = innerWidth + 2;
  const contained = e => { for (let p = e.parentElement; p && p !== root.parentElement; p = p.parentElement) {
      const ox = getComputedStyle(p).overflowX;
      if ((ox === "auto" || ox === "scroll") && p.getBoundingClientRect().right <= W) return true; } return false; };
  return [...root.querySelectorAll("*")].filter(e => { const r = e.getBoundingClientRect();
      return r.width > 0 && r.right > W && getComputedStyle(e).position !== "fixed" && !contained(e); })
    .slice(0, 5).map(e => (e.id || String(e.className) || e.tagName) + ":" + Math.round(e.getBoundingClientRect().right)); })()'''


def view_shown(v: str) -> str:
    """Exactly one of the seven views is shown, and it is view `v`."""
    return (f'(!!document.getElementById("view-{v}") && !document.getElementById("view-{v}").hidden '
            f'&& [...document.querySelectorAll("main > .view")].filter(s => !s.hidden).length === 1)')


def last_answer(needle: str) -> str:
    """The newest Copilot answer has finished (no longer the waiting placeholder) and contains `needle`."""
    return f'(() => {{ const a = {_LAST_ANS}; return !!a && !a.id && a.textContent.includes({json.dumps(needle)}); }})()'


def court_ok(i) -> bool:
    return (bool(i) and i.get('n', 0) >= 3 and tuple(i['titles'][:3]) == STAGE_TITLES and all(i['outcomes'][:3])
            and i['visible'] and 'differ' in i['outcomes'][0] and 'PORT DEFECT' in i['outcomes'][2])


def ring_ok(r) -> bool:
    return bool(r) and r['focusVisible'] and r['style'] != 'none' and r['width'] > 0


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
        # about:blank is already "complete", so wait until the new document has replaced it, then until it has loaded
        self.wait('location.href !== "about:blank" && document.readyState === "complete"')

    def ready(self, timeout: float = 40.0):
        """Bounded wait until the page's first evidence load has finished (set by ccInit in ui/seance.html)."""
        return self.wait('document.documentElement.dataset.ccReady === "true"', timeout)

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

    def shot(self, name: str, selector: str | None = None, full: bool = True) -> str:
        """full=True: whole element/page beyond the viewport. full=False: the viewport as seen (used for the drawer)."""
        clip = None
        if full:   # sticky bars would be drawn over the middle of a full-page capture: un-stick them for the picture only
            self.js('window.__unstick = [...document.querySelectorAll(".topbar, .cc-decision, .cc-side, #bc-session")]'
                    '.map(e => [e, e.style.position]); window.__unstick.forEach(([e]) => e.style.position = "static"); 1')
        try:
            if selector:
                r = self.js(f'(() => {{ const e = document.querySelector({json.dumps(selector)}); if (!e) return null; '
                            f'const b = e.getBoundingClientRect(); return [b.left + scrollX, b.top + scrollY, b.width, b.height]; }})()')
                if r and r[2] > 0 and r[3] > 0:
                    clip = {'x': r[0], 'y': r[1], 'width': r[2], 'height': r[3], 'scale': 1}
            args = {'format': 'png', 'captureBeyondViewport': full}
            if clip:
                args['clip'] = clip
            data = self.call('Page.captureScreenshot', **args)['data']
        finally:
            if full:
                self.js('(window.__unstick || []).forEach(([e, p]) => e.style.position = p); 1')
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
        # ── desktop: Migration Court view, opened by the old Command Center deep link ─────────────
        b.viewport(1440, 900)
        b.goto(f'{base}/#command-center?run={RUN}&tab=money')
        check('desktop: page finished its first evidence load', b.ready())
        ok = b.wait(f'{BANNER}.includes("RELEASE BLOCKED") && {BANNER_DONE}')
        check('desktop: decision banner shows RELEASE BLOCKED for the M8 case', ok, b.js(BANNER)[:120])
        check('desktop: the old #command-center link opens the Migration Court view', b.js(view_shown('court')))
        check('desktop: money headline is read from the report', '-1156068.82' in (b.js('document.querySelector("#impact")?.textContent || ""')))
        check('desktop: human-decision line is visible', 'A person decides' in b.js(BANNER))
        # The court shows three stages: allegation (prosecution), declared-correction check (defence), verdict (bench)
        info = b.wait(f'(() => {{ const i = {COURT_STAGES}; return i.n >= 3 ? i : null; }})()', 15) or b.js(COURT_STAGES)
        check('desktop: court shows the allegation, declared-correction and verdict stages', court_ok(info), info)
        check('desktop: no horizontal overflow', b.js('document.documentElement.scrollWidth <= window.innerWidth + 1'),
              b.js('document.documentElement.scrollWidth + " > " + window.innerWidth'))
        shots.append(b.shot('final-desktop-command-center.png', '#command-center'))

        for tab, needle in (('evidence', 'Provenance'), ('assurance', 'Open printable report'), ('repair', 'regression cards'), ('money', 'Read from the two real outputs')):
            clicked = b.click(f'#cc-tab-{tab}')
            ok = b.wait(f'(document.querySelector("#cc-pane")?.textContent || "").includes({json.dumps(needle)})')
            check(f'desktop: click tab "{tab}" shows its content', clicked and ok, 'not found' if not clicked else '')
            if tab == 'repair':
                txt = b.js(PANE) or ''
                check('repair tab: shows recorded tallies and says a person decides', 'Repair proposed' in txt and 'awaiting human approval' in txt.lower())
                shots.append(b.shot('final-desktop-repair.png', '#command-center'))
            if tab == 'assurance':
                link = b.js('document.querySelector("#cc-pane .cc-links a")?.href || ""')
                check('assurance tab: report link points at the server', bool(link) and '/api/assurance?run=' in link, link)
                shots.append(b.shot('final-desktop-assurance.png', '#command-center'))
            if tab == 'evidence':
                shots.append(b.shot('final-desktop-evidence.png', '#command-center'))

        # Copilot lives in the assistant drawer: open it, then chip, typed text, unmatched text
        b.click('#tb-assistant')
        opened = b.wait(DRAWER_OPEN, 10)
        check('copilot: the assistant button opens the drawer and moves focus into it',
              opened and b.js('!!document.activeElement?.closest("#copilot")'), b.js(ACTIVE))
        b.click('#cc-chips [data-q="Q3"]')
        ok = b.wait(last_answer('Money differences read from'))
        msg = b.js(LAST_MSG) or ''
        check('copilot: chip Q3 answers with money rows, NO AI label and the run id',
              ok and 'NO AI' in msg and RUN in msg and b.js(LAST_HAS_MONEY_TABLE), msg[:200])
        b.js('document.getElementById("cc-text").focus()')
        b.call('Input.insertText', text='why was this blocked?')
        b.key('Enter', 'Enter', 13, '\r')
        ok = b.wait(last_answer('ruled PORT_DEFECT'))
        check('copilot: typed question + Enter key is answered from evidence', ok and 'why was this blocked?' in (b.js(LAST_MSG) or ''), (b.js(LAST_MSG) or '')[:200])
        b.js('document.getElementById("cc-text").value = ""; document.getElementById("cc-text").focus()')
        b.call('Input.insertText', text='sing me a song')
        b.key('Enter', 'Enter', 13, '\r')
        ok = b.wait(last_answer('five fixed questions'))
        check('copilot: an unmatched question is refused, not guessed', ok and 'sing me a song' in (b.js(LAST_MSG) or ''), (b.js(LAST_MSG) or '')[:200])
        shots.append(b.shot('final-desktop-copilot.png', full=False))
        b.key('Escape', 'Escape', 27)
        check('copilot: Escape closes the drawer and returns focus to the assistant button',
              b.wait(f'{DRAWER_CLOSED} && document.activeElement?.id === "tb-assistant"', 5), b.js(ACTIVE))

        # keyboard navigation: case tabs, then the drawer opened from the keyboard
        b.click('#cc-tab-money')
        b.js('document.getElementById("cc-tab-money").focus()')
        b.key('ArrowRight', 'ArrowRight', 39)
        sel = b.js(SEL_TAB)
        tab_ring = b.js(FOCUS_RING)
        check('keyboard: ArrowRight moves to the next tab', sel == 'evidence', sel)
        b.key('ArrowLeft', 'ArrowLeft', 37)
        check('keyboard: ArrowLeft moves back', b.js(SEL_TAB) == 'money')
        b.js('document.getElementById("tb-assistant").focus()')
        b.key('Enter', 'Enter', 13, '\r')
        check('keyboard: Enter on the assistant button opens the drawer with focus on the first question',
              b.wait(f'{DRAWER_OPEN} && document.activeElement === document.querySelector("#cc-chips .cc-chip")', 10), b.js(ACTIVE))
        seen, chip_ring = [], None
        for _ in range(12):
            b.key('Tab', 'Tab', 9)
            seen.append(b.js(ACTIVE))
            if chip_ring is None and b.js('!!document.activeElement?.classList.contains("cc-chip")'):
                chip_ring = b.js(FOCUS_RING)
        check('keyboard: Tab reaches the Copilot question buttons and the input', 'cc-text' in seen and 'cc-chip' in ' '.join(map(str, seen)), seen)
        check('keyboard: tabs and buttons show a focus outline', ring_ok(tab_ring) and ring_ok(chip_ring), {'tab': tab_ring, 'chip': chip_ring})
        b.key('Escape', 'Escape', 27)
        check('keyboard: Escape closes the drawer and focus returns to the assistant button',
              b.wait(f'{DRAWER_CLOSED} && document.activeElement?.id === "tb-assistant"', 5), b.js(ACTIVE))

        # deep links and bad links (old Command Center form)
        b.goto(f'{base}/#command-center?run={RUN}&tab=repair&q=Q4')
        b.ready()
        ok = b.wait(f'{SEL_TAB} === "repair" && {last_answer("UNRESOLVED")} && {view_shown("court")}')
        check('deep link: run + tab + question restores the view and asks', ok)
        b.goto(f'{base}/#command-center?run=../../etc/passwd&tab=nonsense&q=Q9')
        b.ready()
        ok = b.wait(BANNER_DONE)
        txt = b.js(BANNER) or ''
        check('deep link: a hostile or unknown link falls back to the default candidate', ok and 'Select a release candidate' not in txt and 'Loading' not in txt, txt[:120])

        # changing only the hash of the open page (back/forward, pasted into the same tab) updates the view too
        b.js('window.__samePage = 1')
        b.js(f'location.hash = "#command-center?run={RUN}&tab=evidence"')
        ok = b.wait(f'{SEL_TAB} === "evidence" && {view_shown("court")}', 15)
        check('deep link: changing the hash of the open page switches tab without a reload', ok and b.js('window.__samePage === 1'))

        # new sidebar routes: every view opens from the sidebar without a reload, and Back returns
        b.goto(f'{base}/#/overview')
        b.ready()
        b.js('window.__samePage = 1')
        for v in ('court', 'challenge', 'repair', 'vault', 'assurance', 'kiro', 'overview'):
            clicked = b.click(f'.nav button[data-view="{v}"]')
            ok = b.wait(f'location.hash === "#/{v}" && {view_shown(v)} && '
                        f'document.querySelector(".nav button[aria-current=page]")?.dataset.view === "{v}"', 10)
            check(f'route: sidebar "{v}" opens its view without a reload', clicked and ok and b.js('window.__samePage === 1'))
        b.js('history.back(); 1')
        check('route: browser Back returns to the previous view', b.wait(f'location.hash === "#/kiro" && {view_shown("kiro")}', 10))
        for link, v in (('#/assurance', 'assurance'), ('#blind-challenge', 'challenge'), ('#sec-trace', 'vault')):
            b.goto(f'{base}/{link}')
            b.ready()
            check(f'route: pasted link {link} opens the {v} view', b.wait(view_shown(v), 10))

        # loading and error states
        b.goto(f'{base}/#command-center?run={RUN}&tab=money')
        b.ready()
        b.wait(BANNER_DONE)
        b.call('Network.emulateNetworkConditions', offline=False, latency=1800, downloadThroughput=-1, uploadThroughput=-1)
        # a candidate whose evidence is not cached yet, so it really is fetched over the slow connection
        b.js('window.__t = ccSelect((cc.items.find(i => !cc.cache[i.id]) || cc.items[0]).id); 1')
        loading = b.wait(f'{BANNER}.includes("Loading") && {BANNER}', 1.5) or b.js(BANNER) or ''
        check('loading state: the banner says Loading while evidence is fetched on a slow connection', 'Loading' in loading, loading[:80])
        b.js('window.__t')
        b.call('Network.emulateNetworkConditions', offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        b.wait(f'!{BANNER}.includes("Loading")')
        b.click('#tb-assistant')
        b.wait(DRAWER_OPEN, 10)
        b.call('Network.emulateNetworkConditions', offline=True, latency=0, downloadThroughput=0, uploadThroughput=0)
        b.click('#cc-chips [data-q="Q1"]')
        ok = b.wait(last_answer('refused'), 30)
        check('error state: offline question shows a refusal message instead of hanging', ok, (b.js(LAST_MSG) or '')[:160])
        b.call('Network.emulateNetworkConditions', offline=False, latency=0, downloadThroughput=-1, uploadThroughput=-1)
        check('error state: the Ask button is usable again', b.js('!document.getElementById("cc-send").disabled'))
        b.key('Escape', 'Escape', 27)
        b.wait(DRAWER_CLOSED, 5)

        # assurance report page in the browser (CSP, no script)
        b.goto(f'{base}/api/assurance?run={RUN}&format=html')
        title = b.js('document.title') or ''
        check('assurance report page opens in the browser, printable HTML without scripts',
              'assurance report' in title.lower() and b.js('document.scripts.length === 0'), title)
        shots.append(b.shot('final-desktop-assurance-report.png'))

        # ── mobile 360 px ──────────────────────────────────────────────────────
        b.viewport(360, 800, mobile=True)
        b.goto(f'{base}/#command-center?run={RUN}&tab=money&q=Q1')
        b.ready()
        b.wait(BANNER_DONE)
        b.wait(last_answer('Blocked'))
        over = b.js('document.documentElement.scrollWidth <= 361')
        check('mobile 360: page has no horizontal scroll', over, b.js('document.documentElement.scrollWidth'))
        offenders = b.js(MOBILE_OFFENDERS)
        check('mobile 360: nothing inside the Migration Court is wider than the screen (wide tables scroll inside their own box)', not offenders, offenders)
        # navigate on the phone: menu -> Overview, menu -> Migration Court, then the assistant drawer
        b.click('#tb-menu')
        menu1 = b.wait(SIDEBAR_OPEN, 5)
        b.click('.nav button[data-view="overview"]')
        nav1 = b.wait(f'{view_shown("overview")} && {SIDEBAR_CLOSED}', 5)
        b.click('#tb-menu')
        menu_ok = b.wait(SIDEBAR_OPEN, 5)
        b.click('.nav button[data-view="court"]')
        nav_ok = b.wait(f'{view_shown("court")} && {SIDEBAR_CLOSED}', 5)
        check('mobile 360: the menu opens and navigates to the Migration Court', menu1 and nav1 and menu_ok and nav_ok,
              {'menu_to_overview': bool(menu1), 'overview_shown_menu_closed': bool(nav1), 'menu_reopened': bool(menu_ok),
               'court_shown_menu_closed': bool(nav_ok), 'hash': b.js('location.hash')})
        mi = b.js(f'(() => {{ const vis = e => !!e && e.getBoundingClientRect().width > 0 && e.getBoundingClientRect().right <= 361; '
                  f'const big = document.querySelector("#release-decision .big"); const st = {COURT_STAGES}; '
                  f'return {{banner: vis(big) && big.textContent.includes("RELEASE BLOCKED"), stages: st, '
                  f'stagesFit: [...document.querySelectorAll("#court .journey .stage")].slice(0, 3).every(vis)}}; }})()')
        check('mobile 360: banner and the three court stages are visible on the Migration Court',
              bool(mi) and mi['banner'] and court_ok(mi['stages']) and mi['stagesFit'], mi)
        shots.append(b.shot('final-mobile-command-center.png', '#command-center'))
        b.click('#tb-assistant')
        b.wait(DRAWER_OPEN, 10)
        di = b.js('(() => { const d = document.getElementById("copilot").getBoundingClientRect(); const t = document.getElementById("cc-text").getBoundingClientRect(); '
                  'const c = document.querySelector("#cc-chips .cc-chip")?.getBoundingClientRect(); '
                  'return {left: Math.round(d.left), right: Math.round(d.right), input: t.width > 0 && t.right <= 361, chip: !!c && c.width > 0 && c.right <= 361, '
                  'page: document.documentElement.scrollWidth}; })()')
        msg = b.js(LAST_MSG) or ''
        check('mobile 360: the Copilot drawer fits the screen and shows the answer, NO AI label and run id',
              bool(di) and di['left'] >= 0 and di['right'] <= 361 and di['input'] and di['chip'] and di['page'] <= 361
              and 'Blocked' in msg and 'NO AI' in msg and RUN in msg, {'drawer': di, 'answer': msg[:120]})
        shots.append(b.shot('final-mobile-copilot.png', full=False))
        b.key('Escape', 'Escape', 27)
        check('mobile 360: Escape closes the drawer', b.wait(DRAWER_CLOSED, 5))
        b.click('#cc-tab-repair')
        b.wait(f'{PANE}.includes("regression cards")')
        check('mobile 360: repair tab usable', b.js('document.documentElement.scrollWidth <= 361'), b.js('document.documentElement.scrollWidth'))
        shots.append(b.shot('final-mobile-repair.png', '#command-center'))

        # ── live play (optional, real engine) ──────────────────────────────────
        if a.live:
            b.viewport(1440, 900)
            b.goto(f'{base}/#/challenge')
            b.ready()
            b.wait('document.querySelectorAll(".bc-card").length > 0')
            b.click('.bc-card')
            ok = b.wait('[...document.querySelectorAll(".cc-item")].some(e => e.textContent.includes("LIVE"))', 180)
            check('live: playing one card adds a LIVE result to the Migration Court list', ok)
            if ok:
                b.click('.nav button[data-view="court"]')
                b.wait(view_shown('court'), 10)
                b.click('.cc-item')
                b.wait(BANNER_DONE, 60)
                txt = b.js(BANNER) or ''
                check('live: the banner for the live result shows a ruling and the human-decision line', 'A person decides' in txt, txt[:100])
                b.click('#tb-assistant')
                b.wait(DRAWER_OPEN, 10)
                b.click('#cc-chips [data-q="Q3"]')
                check('live: the Copilot answers from the live session', bool(b.wait(last_answer('LIVE'), 20)))
                shots.append(b.shot('final-desktop-live-result.png', full=False))
                b.key('Escape', 'Escape', 27)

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
