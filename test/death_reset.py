# Death cam -> GO AGAIN / start over must leave no frozen replay frame (owner: "trying to reset to a new game at the end just leaves me on a frozen last still of the death cam").
# Usage: npm run build && python3 test/death_reset.py dist ["#lot"]. On a GPU Chrome over CDP: CDP=http://127.0.0.1:9224 BASE=<url serving dist> python3 test/death_reset.py x. Exit 0 = pass.
import sys, time, subprocess, socket, hashlib
from playwright.sync_api import sync_playwright
D, hashv = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else '')
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
import os
BASE = os.environ.get('BASE')
srv = None if BASE else subprocess.Popen(['python3', '-m', 'http.server', str(PORT), '-b', '127.0.0.1', '-d', D], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
BASE = BASE or f'http://127.0.0.1:{PORT}'
time.sleep(0.7)
fails = []
def check(n, ok, info=''):
  print(('PASS ' if ok else 'FAIL ') + n + ('  ' + str(info) if info else '')); (fails.append(n) if not ok else None)
ST = "(() => { const S = window.__rex.S, b = document.body.classList; return { replay: !!S.replay, hold: !!S.replayHold, dead: !!S.dead, mode: S.mode, started: !!S.started, cls: ['dead','replay','hold','started'].filter(c => b.contains(c)).join(',') }; })()"
KILL = "(() => { const V = window.__rex.arena.victims.get('you'); V.dead = true; V.cause = 'bite'; })()"
def shot(pg): return hashlib.md5(pg.screenshot()).hexdigest()
def moving(pg):
  a = shot(pg); time.sleep(2.5); b = shot(pg); return a != b
def go_foot(pg):
  pg.evaluate("document.getElementById('startGo').click()"); time.sleep(2)
  pg.evaluate("window.__rex.setMode('foot')"); time.sleep(2)
  pg.keyboard.down('w'); time.sleep(2); pg.keyboard.up('w')
def die(pg, until):
  pg.evaluate(KILL)
  pg.wait_for_function("(() => { const S = window.__rex.S; return " + until + "; })()", timeout=180000)
try:
  with sync_playwright() as p:
    CDP = os.environ.get('CDP')
    if CDP: b = p.chromium.connect_over_cdp(CDP); ctx = b.new_context(viewport={'width': 1280, 'height': 720}); pg = ctx.new_page()
    else: b = p.chromium.launch(args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox']); pg = b.new_page(viewport={'width': 640, 'height': 360})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(f'{BASE}/index.html{hashv}', wait_until='domcontentloaded', timeout=180000)
    pg.wait_for_selector('#startGo', state='visible', timeout=300000)
    pg.wait_for_function('window.__rex && window.__rex.S.clock > 1.5', timeout=120000)
    # 1: death -> replay runs out to the held last frame -> GO AGAIN
    go_foot(pg); die(pg, "S.replay && S.replayHold && document.body.classList.contains('dead')")
    print('held   ', pg.evaluate(ST))
    pg.evaluate("document.getElementById('xAgain').click()"); time.sleep(1.5)
    st = pg.evaluate(ST); print('again  ', st)
    check('go again: replay ended, no death classes', not st['replay'] and not st['hold'] and not st['dead'] and 'hold' not in st['cls'] and 'replay' not in st['cls'] and 'dead' not in st['cls'], st)
    check('go again: picture moves', moving(pg))
    # 2: death -> held frame -> START OVER (pause card's button, the lot end card calls the same function)
    die(pg, "S.replay && S.replayHold && document.body.classList.contains('dead')")
    pg.evaluate("document.getElementById('pAgain').click()"); time.sleep(3)
    st = pg.evaluate(ST); print('over   ', st)
    check('start over from held frame: clean', not st['replay'] and not st['hold'] and not st['dead'] and st['cls'] == '', st)
    check('start over from held frame: picture moves', moving(pg))
    # 3: death -> START OVER while the death cam is still playing
    go_foot(pg); die(pg, "S.replay && !S.replayHold")
    pg.evaluate("document.getElementById('pAgain').click()"); time.sleep(3)
    st = pg.evaluate(ST); print('over2  ', st)
    check('start over mid death cam: clean', not st['replay'] and not st['hold'] and not st['dead'] and st['cls'] == '', st)
    check('start over mid death cam: picture moves', moving(pg))
    check('no page errors', not errs, errs[:3])
    print('backend', pg.evaluate('window.__rex.backend'))
    (ctx.close() if CDP else b.close())
finally:
  srv and srv.terminate()
print('RESULT', 'FAIL ' + str(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
