import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
import json
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':1100,'height':800})
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto(APP)
    pg.click('text=Carica dati di esempio')
    # home stat click -> archive filter none
    pg.click('.cnt:has-text("senza posto")')
    n = pg.evaluate("filtered().length"); exp = pg.evaluate("db.cards.filter(c=>placeable(c)&&!validLoc(c)).length")
    check(n==exp and n>0, f'stat -> unplaced filter {n}/{exp}')
    # network blocked search shows message, no crash
    pg.click('header [data-act=add]'); pg.click('#f_games [data-val=pkm]'); pg.fill('#f_name','pika'); pg.click('#f_sbtn')
    pg.wait_for_selector('#f_results:has-text("non riuscita")', timeout=12000)
    check(not pg.is_disabled('#f_sbtn'), 'search button re-enabled after failure')
    pg.keyboard.press('Escape'); pg.click('.mh [data-act=close]') if pg.query_selector('.mwrap') else None
    # convert binder -> box keeps cards in linear order
    sid = pg.evaluate("db.storages[0].id")
    before = pg.evaluate(f"db.cards.filter(c=>c.loc.s==='{sid}'&&validLoc(c)).map(c=>[c.id,slotIndex(storeById('{sid}'),c.loc)])")
    pg.click('#tabs button[data-v=store]'); pg.click(f'[data-act=storeEdit][data-id="{sid}"]')
    pg.select_option('#s_type','box'); pg.fill('#s_cap','300'); pg.click('[data-act=storeSave]')
    after = pg.evaluate(f"db.cards.filter(c=>c.loc.s==='{sid}'&&validLoc(c)).map(c=>[c.id,slotIndex(storeById('{sid}'),c.loc)])")
    check(sorted(before)==sorted(after), 'binder->box preserves positions')
    # shrink box below occupied -> confirm cancel keeps
    pg.click(f'[data-act=storeEdit][data-id="{sid}"]'); pg.fill('#s_cap','1'); pg.click('[data-act=storeSave]')
    pg.click('[data-r="0"]')
    check(pg.evaluate(f"storeById('{sid}').capacity")==300, 'cancel shrink keeps capacity')
    pg.click('.mh [data-act=close]')
    # delete storage -> cards unplaced, filter cleaned
    cnt = len(after)
    pg.click(f'[data-act=storeEdit][data-id="{sid}"]'); pg.click('[data-act=storeDel]'); pg.click('[data-r="1"]')
    check(pg.evaluate(f"!storeById('{sid}') && db.cards.every(c=>c.loc.s!=='{sid}')"), 'delete storage unplaces cards')
    # plan with no targets
    pg.evaluate("go('org')")
    while pg.query_selector('[data-ot]:checked'):
        pg.click('[data-ot]:checked >> nth=0')
    pg.click('[data-act=plan][data-m=full]')
    check(pg.query_selector('#planErr') is not None, 'plan error with no targets')
    # all storages deleted -> org view shows create prompt
    pg.evaluate("db.storages=[]; save(); render()")
    check('servono dei contenitori' in pg.inner_text('#view'), 'org without storages')
    pg.click('#tabs button[data-v=home]')
    check('Nessun contenitore' in pg.inner_text('#view'), 'home suggests storage')
    # corrupted localStorage
    pg.evaluate("localStorage.setItem('dsrArchive.v2','{garbage')"); pg.wait_for_function('!NAV.busy && NAV.d === navDepth()'); pg.reload()
    check('vuoto' in pg.inner_text('#view'), 'corrupted storage handled')
    pg.evaluate("localStorage.setItem('dsrArchive.v2', JSON.stringify({cards:[{name:'A',qty:-5,cond:'ZZ',loc:null},{nope:1},null], storages:[{name:'S',perPage:7}]}))"); pg.wait_for_function('!NAV.busy && NAV.d === navDepth()'); pg.reload()
    check(pg.evaluate("db.cards.length===1 && db.cards[0].qty===1 && db.cards[0].cond==='NM' && db.storages[0].perPage===9"), 'malformed data normalized')
    # big data performance
    t = pg.evaluate("""(()=>{ const t0=performance.now(); for(let i=0;i<5000;i++) db.cards.push(normCard({name:'Card '+i, game:['ygo','pkm','op'][i%3], set:'Set '+(i%40), code:String(i)})); db.storages.push(normStore({name:'Big',type:'box',capacity:20000})); save(); ui.view='arch'; render(); return performance.now()-t0 })()""")
    check(t < 3000, f'5000 cards render {t:.0f}ms')
    t = pg.evaluate("""(()=>{ const t0=performance.now(); ui.plan=computePlan('full'); render(); return performance.now()-t0 })()""")
    check(t < 3000, f'plan 5000 cards {t:.0f}ms')
    t = pg.evaluate("""(()=>{ const t0=performance.now(); ui.view='home'; render(); return performance.now()-t0 })()""")
    check(t < 3000, f'home 5000 cards {t:.0f}ms')
    print('errors', errs); print('FAILS', len(fails), fails)
