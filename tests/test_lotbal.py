import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.lots=[]; const L=normLot({desc:'Lotto Fiera', date:'2026-10-01', total:30}); db.lots.push(L); window._L=L.id;
  const a=normCard({game:'ygo', name:'Kalut', set:'RA', rarity:'C', qty:2, lot:L.id, status:'sale', sell:5});
  db.cards.push(a); window._A=a.id;
  db.sales.push(normSale({cardId:a.id, date:'2026-11-01', qty:1, unit:10, platform:'Altro', fee:0, lot:L.id, snap:snapOf(a)}));
  ui.cardTab='info'; save(); render(); })()"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag, vp in [('desktop', {'width':1280,'height':900}), ('phone', {'width':390,'height':844})]:
        ctx=b.new_context(viewport=vp); pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(APP); pg.wait_for_timeout(400); ev=pg.evaluate
        ev(SETUP); bal = ev("lotBal(_L)"); check(bal == -20, f'{tag}: balance is -20 ({bal})')
        ev("showCard(_A)"); pg.wait_for_timeout(150)
        t = pg.inner_text('.mwrap .cd-tiles').replace('\u00a0',' ')
        check('saldo del lotto' in t.lower() and '-20,00 €' in t, f'{tag}: card shows lot balance tile')
        check(pg.query_selector('.mwrap .cd-tiles .neg') is not None, f'{tag}: negative balance in red')
        pg.click('.mwrap [data-act=cdTab][data-t=hist]')
        bt = pg.inner_text('.mwrap .hist .lbal').replace('\u00a0',' ')
        check(bt == '-20,00 €', f'{tag}: badge next to lot name in history ({bt})')
        # a new sale updates the badge (cache cleared on save)
        ev("db.sales.push(normSale({cardId:_A, date:'2026-11-05', qty:1, unit:25, platform:'Altro', fee:0, lot:_L, snap:snapOf(db.cards[0])})); save(); while(modals.length) closeModal(); showCard(_A)"); pg.wait_for_timeout(150)
        t = pg.inner_text('.mwrap .cd-tiles').replace('\u00a0',' ')
        check('+5,00 €' in t and pg.query_selector('.mwrap .cd-tiles .pos') is not None, f'{tag}: balance turns positive after a sale')
        ev("while(modals.length) closeModal(); ui.view='arch'; render()")
        opt = ev("(()=>{ const s=document.querySelector('select[data-f=lot]'); return s ? [...s.options].map(o=>o.textContent).join('|') : 'none'; })()").replace('\u00a0',' ')
        check(opt == 'none' or 'saldo +5,00 €' in opt, f'{tag}: lot filter lists balance ({opt})')
        ev("formCard(db.cards[0])"); pg.wait_for_timeout(150)
        o2 = pg.inner_text('#f_lot').replace('\u00a0',' ')
        check('saldo +5,00 €' in o2, f'{tag}: lot select in card form shows balance')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
