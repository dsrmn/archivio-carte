import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
import json, os
from playwright.sync_api import sync_playwright
from cloudmock import Cloud
APP = os.environ.get('APP_URL', APP)
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cloud = Cloud()
def router(r):
    if r.request.url.startswith('file:'): return r.continue_()
    if '/rest/v1/cards' in r.request.url: return r.fulfill(status=200, content_type='application/json', body='[{"id":1}]')  # vecchio archivio presente
    if cloud.handle(r) is None and not r.request.url.startswith('file:'):
        try: r.abort()
        except Exception: pass
with sync_playwright() as p:
    b = p.chromium.launch()
    def device(tag, vp):
        ctx = b.new_context(viewport=vp, is_mobile=vp['width']<500, has_touch=vp['width']<500)
        pg = ctx.new_page(); pg.set_default_timeout(8000)
        pg.on('pageerror', lambda e: errs.append(f'{tag} {e}'))
        ctx.route('**/*', router); pg.goto(APP); return pg
    A = device('PC', {'width':1280,'height':850})
    check(A.evaluate("sync.status") == 'off', 'A: not logged -> local only')
    A.click('text=Carica dati di esempio')
    check(cloud.row is None, 'A: nothing sent before login')
    A.click('[data-act=sbLoginOpen] >> nth=0'); A.fill('#sb_email','x@y.it'); A.fill('#sb_pw','good'); A.click('#sb_go'); A.wait_for_timeout(400); A.click('.mwrap button:has-text("Caricalo in questo account")') if A.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
    A.wait_for_function("sync.status==='ok'")
    check(cloud.row and len(cloud.row['data']['cards']) == 17 and cloud.row['version'] == 1, 'A: local data uploaded on first login')
    # B: phone, logs in -> pulls
    B = device('phone', {'width':390,'height':844})
    B.click('[data-act=sbLoginOpen] >> nth=0'); B.fill('#sb_email','x@y.it'); B.fill('#sb_pw','good'); B.click('#sb_go'); B.wait_for_timeout(400); B.click('.mwrap button:has-text("Caricalo in questo account")') if B.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
    B.wait_for_function("db.cards.length===17 && sync.status==='ok'")
    check(True, 'B: pulled archive from cloud')
    check(B.evaluate("db.sales.length") == 4 and B.evaluate("db.settings.sale.platforms.length") == 5, 'B: sales & settings came along')
    # B edits -> push
    B.evaluate("db.cards[0].qty += 5; save()")
    B.wait_for_function("sync.status==='ok' && !sync.dirty", timeout=10000)
    check(cloud.row['version'] == 2, 'B: change pushed (version 2)')
    # A comes back to foreground -> pulls
    A.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    A.wait_for_function("sync.version===2", timeout=10000)
    check(A.evaluate("db.cards[0].qty") == B.evaluate("db.cards[0].qty"), 'A: got B change on focus')
    # rapid edits batch into one push
    before = cloud.patches
    A.evaluate("for(let i=0;i<5;i++){ db.cards[1].qty += 1; save(); }")
    A.wait_for_function("sync.status==='ok' && !sync.dirty", timeout=10000)
    check(cloud.patches - before == 1, f'A: 5 quick edits -> 1 upload ({cloud.patches - before})')
    # conflict: B offline edits while A also edits
    cloud.fail = True
    B.evaluate("db.cards[2].notes='dal telefono'; save()")
    B.wait_for_function("sync.status==='error' || sync.status==='offline'", timeout=10000)
    check(B.evaluate("sync.dirty"), 'B: offline edit kept as pending')
    cloud.fail = False
    A.evaluate("db.cards[3].notes='dal pc'; save()")
    A.wait_for_function("sync.status==='ok' && !sync.dirty", timeout=10000)
    B.evaluate("syncPush(); 0")
    B.wait_for_selector('[data-c]', timeout=10000)
    check('altro dispositivo' in B.inner_text('.mwrap'), 'B: conflict question shown')
    B.click('[data-c="2"]')  # usa cloud
    B.wait_for_function("sync.status==='ok' && !sync.dirty", timeout=10000)
    check(B.evaluate("db.cards[3].notes") == 'dal pc', 'B: took cloud version')
    # reload keeps sync state
    B.wait_for_function('!NAV.busy && NAV.d === navDepth()'); B.reload(); B.wait_for_function("sync.status==='ok'", timeout=10000)
    check(B.evaluate("db.cards.length") == 17, 'B: data after reload')
    # wipe on A propagates
    A.click('#tabs button[data-v=data]'); A.click('[data-act=wipe]')
    check('anche nel cloud' in A.inner_text('.mwrap'), 'A: wipe warns about cloud'); A.click('[data-r="0"]')
    # logout
    A.click('[data-act=sbLogout]'); A.click('.mwrap button:has-text("lascia i dati")'); A.wait_for_timeout(200)
    check(A.evaluate("sync.status") == 'off' and A.evaluate("db.cards.length") == 17, 'A: logout keeps local data, stops sync')
    # empty cloud -> offer old import
    cloud.row = None
    C = device('new', {'width':1280,'height':850})
    C.click('[data-act=sbLoginOpen] >> nth=0'); C.fill('#sb_email','x@y.it'); C.fill('#sb_pw','good'); C.click('#sb_go'); C.wait_for_timeout(400); C.click('.mwrap button:has-text("Caricalo in questo account")') if C.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
    C.wait_for_selector('text=vecchio DSR Archive', timeout=10000)
    check(True, 'C: empty archive offers old import')
    # a different account never gets this device's data
    cloud.row = None; C.evaluate("while(modals.length) closeModal()")
    check(C.evaluate("sync.owner") == 'user-1', 'C: device data owned by the account')
    print('errors', errs); print('FAILS', len(fails), fails)
    b.close()
