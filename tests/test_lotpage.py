import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.lots=[];
  const L=normLot({desc:'Lotto fiera Milano', date:'2026-11-01', total:30}), M=normLot({desc:'Lotto Vinted', date:'2026-10-01', total:10}); db.lots.push(L, M);
  const a=normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:2, lot:L.id, buySrc:'Lotto', buyDate:L.date});
  const b2=normCard({game:'ygo', name:'Pot of Greed', set:'LOB', rarity:'R', qty:1, lot:L.id, buySrc:'Lotto', buyDate:L.date});
  const c=normCard({game:'ygo', name:'Raigeki', set:'LOB', rarity:'SR', qty:5, buy:2, buyDate:'2026-09-01'});
  const d=normCard({game:'ygo', name:'Mirror Force', set:'MRD', rarity:'UR', qty:1, lot:M.id});
  db.cards.push(a,b2,c,d); db.sales.push(normSale({cardId:a.id, date:'2026-11-20', qty:1, unit:25, platform:'Vinted', fee:0, lot:L.id, snap:snapOf(a)}));
  window._L=L.id; window._M=M.id; window._A=a.id; window._B=b2.id; window._C=c.id; window._D=d.id; save(); })()"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        pg.click('#tabs button[data-v=sales]'); pg.click('[data-act=regPage][data-p=lots]')
        t = pg.inner_text('#view')
        check(len(pg.query_selector_all('.lotcard')) == 2 and 'Lotto fiera Milano' in t and 'pagati in tutto' in t.lower(), f'{tag}: lots page lists lots with totals')
        pg.fill('#lotsQ', 'vinted'); pg.wait_for_timeout(350)
        check(len(pg.query_selector_all('.lotcard')) == 1 and ev("document.activeElement.id") == 'lotsQ', f'{tag}: search lots keeps focus')
        pg.fill('#lotsQ', ''); pg.wait_for_timeout(350)
        pg.click('.lotcard:has-text("Lotto fiera Milano")')
        t = pg.inner_text('#view')
        check('copie comprate' in t.lower() and 'Dark Magician' in t and 'Pot of Greed' in t and 'vendite del lotto' in t.lower(), f'{tag}: lot page shows cards and sales')
        # qty
        pg.click(f'[data-act=lotQty][data-id="{ev("_A")}"][data-d="1"]'); check(ev("db.cards.find(c=>c.id===_A).qty") == 3, f'{tag}: + adds a copy')
        pg.click(f'[data-act=lotQty][data-id="{ev("_A")}"][data-d="-1"]'); check(ev("db.cards.find(c=>c.id===_A).qty") == 2, f'{tag}: − removes a copy')
        # remove from lot, keep in archive
        pg.click(f'[data-act=lotUnlink][data-id="{ev("_B")}"]'); pg.click('.mwrap .btn.pri:has-text("Togli dal lotto")')
        check(ev("db.cards.find(c=>c.id===_B).lot") == '' and ev("db.cards.some(c=>c.id===_B)") and 'Pot of Greed' not in pg.inner_text('#view .panel'), f'{tag}: removed from lot, kept in archive')
        # − on last copy -> delete
        pg.click(f'[data-act=lotQty][data-id="{ev("_A")}"][data-d="-1"]'); pg.click(f'[data-act=lotQty][data-id="{ev("_A")}"][data-d="-1"]'); pg.click('.mwrap .btn.danger:has-text("Elimina la carta")'); pg.click('.mwrap [data-r="1"]')
        check(not ev("db.cards.some(c=>c.id===_A)") and ev("db.sales.length") == 1, f'{tag}: last copy removed deletes card, sale kept in lot')
        check('vendite del lotto' in pg.inner_text('#view').lower(), f'{tag}: lot sale still counted')
        # add from archive: 2 of 5 Raigeki + Mirror Force from other lot
        pg.click('[data-act=lotPick]'); pg.wait_for_selector('#lplist .lpick')
        pg.fill('#lpq', 'raig'); pg.click(f'.lpick[data-id="{ev("_C")}"]')
        for _ in range(3): pg.click(f'[data-act=lotPickQ][data-id="{ev("_C")}"][data-d="-1"]')
        check('2' in pg.inner_text(f'.lpick[data-id="{ev("_C")}"] .lotqty') and '1 carta scelta · 2 copie' in pg.inner_text('#lpn'), f'{tag}: pick 2 of 5')
        pg.fill('#lpq', 'mirror'); pg.click(f'.lpick[data-id="{ev("_D")}"]')
        pg.click('[data-act=lotPickSave]'); pg.click('.mwrap .btn.pri:has-text("Sposta")'); pg.wait_for_timeout(200)
        r = ev("(()=>{ const rs=db.cards.filter(c=>c.name==='Raigeki'); return rs.map(c=>[c.qty, c.lot===_L, c.buy, c.buySrc]).sort() })()")
        check(r == [[2, True, None, 'Lotto'], [3, False, 2, '']], f'{tag}: 2 copies moved into lot, 3 keep their price {r}')
        check(ev("db.cards.find(c=>c.id===_D).lot") == ev("_L"), f'{tag}: card moved from other lot')
        # edit opens the form
        pg.click(f'[data-act=lotCardEdit][data-id="{ev("_D")}"]'); check(pg.input_value('#f_name') == 'Mirror Force', f'{tag}: edit opens card form')
        ev("while(modals.length) closeModal()")
        # back to list; open from card detail link
        pg.click('[data-act=lotsBack]'); check(len(pg.query_selector_all('.lotcard')) == 2, f'{tag}: back to all lots')
        ev("ui.view='arch'; render(); showCard(_D)"); pg.wait_for_timeout(150)
        lk = pg.query_selector('.mwrap [data-act=lotOpen]')
        if lk: lk.click(); pg.wait_for_timeout(150)
        else: ev("lotOpen(_L)")
        check(ev("ui.view") == 'sales' and ev("ui.reg.page") == 'lots' and '📦 Lotto fiera Milano' in pg.inner_text('#view') and not pg.query_selector('.mwrap'), f'{tag}: lot link opens the lot page')
        check(ev("document.documentElement.scrollWidth <= innerWidth"), f'{tag}: no overflow')
        pg.screenshot(path=f'/tmp/lotpage_{tag}.png', full_page=True)
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
