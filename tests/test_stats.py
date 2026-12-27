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
        # dati controllati: una carta comprata 400 giorni fa e venduta 10 giorni fa, costo 4, venduta a 10 con 1 di commissione
        ev("""(()=>{ const c=db.cards.find(c=>c.name==='Dark Magician'); c.buyDate=daysAgo(400); c.sell=12;
            const m=db.cards.find(c=>c.name==='Mew ex'); m.buyDate=daysAgo(200);
            const p=db.cards.find(c=>c.name==='Pikachu'); p.buyDate=daysAgo(100);
            db.sales=[]; db.orders=[];
            const z=db.cards.find(c=>c.name==='Roronoa Zoro'); z.buyDate=daysAgo(30); z.buy=4;
            db.sales.push(normSale({cardId:z.id, date:daysAgo(10), qty:1, unit:10, platform:'Cardmarket', fee:1, cost:4, snap:snapOf(z)}));
            db.sales.push(normSale({cardId:p.id, date:daysAgo(5), qty:2, unit:3, platform:'Vinted', fee:0, cost:null, snap:snapOf(p)}));
            save(); render(); })()""")
        st = ev("salesStats('')")
        check(st['qty'] == 3 and st['held'] == [20, 95, 95], f"{tag}: held days per copy {st['held']}")
        check(st['buckets'][0]['n'] == 1 and st['buckets'][1]['n'] == 0 and st['buckets'][2]['n'] == 2, f'{tag}: buckets (20 giorni; 95 giorni = 3-6 mesi)')
        check(st['sQty'] == 1 and abs(st['sNet'] - 9) < 1e-9 and st['sCost'] == 4, f'{tag}: singles margin data')
        pg.click('#tabs button[data-v=sales]'); pg.click('[data-act=regPage][data-p=stat]')
        txt = pg.inner_text('#view')
        check('+5,00' in txt.replace('\xa0', ' ') and '+125%' in txt, f'{tag}: margin per copy +5 and ROI +125%')
        check('Per gioco' in txt and 'Per piattaforma' in txt and 'Lotti a confronto' not in txt, f'{tag}: tables shown')
        pg.select_option('[data-rs=sg]', 'pkm')
        check(ev("salesStats('pkm').qty") == 2 and 'Per gioco' not in pg.inner_text('#view'), f'{tag}: game filter')
        pg.screenshot(path=os.path.join(os.environ.get('SHOTS_DIR', '/tmp'), f'{tag}_stats.png'), full_page=True)
        # giacenze
        pg.click('[data-act=regPage][data-p=stale]')
        names = pg.eval_on_selector_all('#view .srow .nm', 'e=>e.map(x=>x.textContent)')
        check(any('Dark Magician' in n for n in names) and any('Mew ex' in n for n in names) and not any('Pikachu' in n for n in names), f'{tag}: 6 months stale list {names}')
        check(ev("staleList(6,'').find(x=>x.c.name==='Dark Magician').est") == 12, f'{tag}: estimate from asking price')
        pg.click('[data-act=stM][data-v="12"]')
        names = pg.eval_on_selector_all('#view .srow .nm', 'e=>e.map(x=>x.textContent)')
        check(len(names) == 1 and 'Dark Magician' in names[0] and '1 anno' in pg.inner_text('#view'), f'{tag}: 12 months filter')
        pg.click('[data-act=stM][data-v="3"]'); pg.click('[data-act=stSort][data-v=age]')
        names = pg.eval_on_selector_all('#view .srow .nm', 'e=>e.map(x=>x.textContent)')
        check('Dark Magician' in names[0] and any('Pikachu' in n for n in names), f'{tag}: 3 months, oldest first')
        pg.click('#view .srow:has-text("Dark Magician") [data-act=sell]')
        check(pg.query_selector('#x_unit') is not None and pg.input_value('#x_unit') == '12', f'{tag}: sell from stock page prefilled')
        pg.click('.mh [data-act=close]')
        pg.screenshot(path=os.path.join(os.environ.get('SHOTS_DIR', '/tmp'), f'{tag}_stale.png'), full_page=True)
        ow = ev("document.documentElement.scrollWidth - innerWidth"); check(ow <= 0, f'{tag}: no overflow ({ow})')
        pg.click('#tabs button[data-v=home]')
        check('ferme da più di 6 mesi' in pg.inner_text('#view'), f'{tag}: home stale alert')
        pg.click('[data-act=goStale]'); check(ev("ui.reg.page") == 'stale', f'{tag}: alert opens stock page')
        # lotti a confronto
        ev("""(()=>{ const l=normLot({desc:'Lotto X', date:daysAgo(60), total:10}); db.lots.push(l); const c=db.cards.find(c=>c.name==='Bulbasaur'); c.lot=l.id; c.buy=null;
            db.sales.push(normSale({cardId:c.id, date:daysAgo(20), qty:1, unit:12, platform:'Vinted', fee:0, lot:l.id, snap:snapOf(c)})); save(); })()""")
        pg.click('#tabs button[data-v=sales]'); pg.click('[data-act=regPage][data-p=stat]'); pg.select_option('[data-rs=sg]', '')
        t2 = pg.inner_text('#view')
        check('Lotti a confronto' in t2 and '40 giorni' in t2 and '+20%' in t2, f'{tag}: lot payback in 40 days, ROI +20%')
        ctx.close()
    if REAL:
        pg = b.new_page(); pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort()); pg.goto(APP)
        r = pg.evaluate("t=>{ const r=convertOld(JSON.parse(t)); db.cards=r.data.cards; db.sales=r.data.sales; db.lots=r.data.lots; db.orders=r.data.orders; let t0=performance.now(); ui.view='sales'; ui.reg.page='stat'; render(); const a=performance.now()-t0; t0=performance.now(); ui.reg.page='stale'; ui.reg.stM=3; render(); const b=performance.now()-t0; const s=salesStats(''); return {a, b, qty:s.qty, med:s.medHeld, lots:db.lots.length} }", open(REAL).read())
        print('    real data:', r)
        check(r['a'] < 1500 and r['b'] < 1500 and r['qty'] == 793, 'real data stats fast and complete')
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
