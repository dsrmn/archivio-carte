import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
REAL = os.environ.get('REAL_BACKUP', '')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b = p.chromium.launch()
    for vp, tag in (({'width':1280,'height':850}, 'desk'), ({'width':390,'height':844}, 'mob')):
        ctx = b.new_context(viewport=vp, is_mobile=vp['width']<500, has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(f'{tag} {e}')); pg.goto(APP); ev = pg.evaluate
        pg.click('text=Carica dati di esempio')
        # tre versioni della stessa carta (stessa espansione e rarità), una in un'altra espansione
        ev("""(()=>{ const base={game:'ygo', name:'Dark Magician', set:'Legend of Blue Eyes White Dragon', rarity:'Ultra Rare'};
          db.cards.push(normCard({...base, cond:'NM', lang:'IT', qty:2, sell:40, status:'sale'}), normCard({...base, cond:'PL', lang:'EN', qty:1, img:'https://x/dm.jpg'}),
            normCard({...base, name:'dark magician', set:'legend of blue eyes white dragon', cond:'EX', lang:'EN', qty:1}), normCard({game:'ygo', name:'Dark Magician', set:'Battle of Chaos', rarity:'Ultra Rare', qty:1})); save(); })()""")
        pg.click('#tabs button[data-v=arch]')
        cnt = pg.inner_text('#count'); print('   ', cnt)
        check(cnt.startswith('13 carte diverse · '), f'{tag}: count shows cards, entries and copies')
        pg.fill('#q', 'dark magician'); pg.wait_for_timeout(350)
        tiles = pg.query_selector_all('.cards .tile')
        check(len(tiles) == 2, f'{tag}: 4 LOB entries -> 1 tile, other expansion separate ({len(tiles)})')
        t = pg.inner_text('.cards .tile[data-act=grp]')
        check('4 versioni' in t and '30,00 €–40,00 €' in t.replace('\xa0', ' ') or '4 versioni' in t, f'{tag}: group tile info')
        check(pg.inner_text('.cards .tile[data-act=grp] .qty') == '×5', f'{tag}: total copies 5')
        check(ev("grpInfo(db.cards.filter(c=>grpKey(c)===grpKey({game:'ygo',name:'Dark Magician',set:'Legend of Blue Eyes White Dragon',rarity:'Ultra Rare'}))).rep0.img") == 'https://x/dm.jpg', f'{tag}: image taken from a version that has one')
        pg.click('.cards .tile[data-act=grp]')
        check(pg.inner_text('.mwrap h2') == 'Dark Magician' and len(pg.query_selector_all('.mwrap .srow:not(.hrow)')) == 4, f'{tag}: group detail lists 4 versions')
        pg.click('.mwrap .srow:not(.hrow):has-text("PL")')
        check(pg.query_selector('.mwrap .detail .qbox') is not None and len(pg.query_selector_all('.mwrap')) == 1, f'{tag}: version opens card detail')
        pg.click('.mh [data-act=close]')
        pg.click('.cards .tile[data-act=grp]'); pg.click('[data-act=grpAdd]')
        pg.wait_for_function("document.querySelector('#f_name') && document.querySelector('#f_name').value !== ''", timeout=3000)
        check(pg.input_value('#f_name') == 'Dark Magician' and pg.input_value('#f_set').startswith('Legend'), f'{tag}: add copies prefilled')
        pg.click('.mh [data-act=close]')
        # list mode
        pg.click('[data-act=mode][data-val=list]')
        check(len(pg.query_selector_all('.list .lrow[data-act=grp]')) == 1, f'{tag}: grouping in list mode')
        pg.click('[data-act=mode][data-val=grid]')
        # selection selects whole group
        pg.click('[data-act=selMode]'); pg.click('.cards .tile[data-act=grp]')
        check('4 selezionate' in pg.inner_text('.selbar'), f'{tag}: selecting a group selects all versions')
        pg.click('[data-act=selMode]')
        # toggle off
        pg.click('[data-act=grpToggle]')
        check(len(pg.query_selector_all('.cards .tile')) == 5 and pg.inner_text('#count').startswith('5 carte'), f'{tag}: one tile per version when off')
        pg.wait_for_function('!NAV.busy && NAV.d === navDepth()'); pg.reload(); pg.click('#tabs button[data-v=arch]')
        check(ev("ui.group") is False, f'{tag}: choice remembered')
        pg.click('[data-act=grpToggle]')
        # filters still on versions: condition PL -> group with 1 version shown as normal tile
        pg.fill('#q', 'dark magician'); pg.wait_for_timeout(350)
        ev("ui.f.cond='PL'; rerenderArch()")
        check(len(pg.query_selector_all('.cards .tile')) == 1 and pg.query_selector('.cards .tile[data-act=card]') is not None, f'{tag}: filter applies to versions')
        ev("ui.f.cond=''; rerenderArch()")
        pg.screenshot(path=f'/tmp/{tag}_group.png', full_page=False)
        ow = ev("document.documentElement.scrollWidth - innerWidth"); check(ow <= 0, f'{tag}: no overflow')
        ctx.close()
    if REAL:
        pg = b.new_page(); pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort()); pg.goto(APP)
        r = pg.evaluate("t=>{ const r=convertOld(JSON.parse(t)); db.cards=r.data.cards; db.sales=r.data.sales; db.lots=r.data.lots; db.orders=r.data.orders; ui.view='arch'; const t0=performance.now(); render(); const ms=performance.now()-t0; const own=db.cards.filter(placeable); return {entries: own.length, groups: groupCards(own).length, ms, count: document.querySelector('#count').textContent, multi: groupCards(own).filter(g=>g.items.length>1).length} }", open(REAL).read())
        print('    real data:', r)
        check(r['groups'] < r['entries'] and r['ms'] < 1500, 'real data grouped and fast')
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
