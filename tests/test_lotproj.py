import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.lots=[];
  db.settings.platforms=[{id:'p1', name:'Cardmarket', pct:5, fix:0, ship:0}];
  const L=normLot({desc:'Lotto Fiera', date:'2026-10-01', total:30}); db.lots.push(L); window._L=L.id;
  const a=normCard({game:'ygo', name:'Kalut', set:'RA', rarity:'C', qty:2, lot:L.id, status:'sale', sell:10, plat:'Cardmarket'});
  const b=normCard({game:'ygo', name:'Ash', set:'RA', rarity:'C', qty:1, lot:L.id, status:'coll'});
  db.cards.push(a,b);
  db.sales.push(normSale({cardId:a.id, date:'2026-11-01', qty:1, unit:8, platform:'Altro', fee:0, lot:L.id, snap:snapOf(a)}));
  ui.view='sales'; ui.reg.page='lots'; ui.lotId=null; save(); render(); })()"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag, vp in [('desktop', {'width':1280,'height':900}), ('phone', {'width':390,'height':844})]:
        ctx=b.new_context(viewport=vp); pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(APP); pg.wait_for_timeout(400); ev=pg.evaluate
        ev(SETUP); pg.wait_for_timeout(150)
        st = ev("(()=>{const s=lotStats(lotById(_L)); return [s.pot, s.proj, s.priced, s.unpriced]})()")
        # 2 copie a 10 € meno 5% = 19; incassato 8; pagato 30 -> -3
        check(st == [19, -3, 2, 1], f'{tag}: projection math {st}')
        t = pg.inner_text('.lotcard').replace('\u00a0', ' ')
        check('Guadagno previsto' in t and '-3,00 €' in t, f'{tag}: lot card shows projected gain')
        check('1 copia senza prezzo' in t, f'{tag}: lot card warns about unpriced copies')
        check('Guadagno previsto ai prezzi impostati' in pg.inner_text('#view'), f'{tag}: total projected gain on lots page')
        pg.click('.lotcard'); pg.wait_for_timeout(150)
        t = pg.inner_text('.lotcalc').replace('\u00a0', ' ')
        check('8,00 €' in t and '+19,00 €' in t and '−30,00 €' in t and '-3,00 €' in t, f'{tag}: breakdown on lot page')
        check('senza prezzo' in t, f'{tag}: unpriced warning on lot page')
        ev("db.cards.find(c=>c.name==='Ash').sell=12; save(); render()"); pg.wait_for_timeout(100)
        t = pg.inner_text('.lotcalc').replace('\u00a0', ' ')
        # Ash non ha piattaforma: vale quella predefinita (Cardmarket, 5%) -> 12 - 0,60 = 11,40; 19 + 11,40 = 30,40; 30,40 + 8 - 30 = 8,40
        check('+30,40 €' in t and '+8,40 €' in t and 'senza prezzo' not in t, f'{tag}: updates when a price is set')
        # no prices at all: no misleading number, quick editor instead
        ev("db.cards.forEach(c=>c.sell=null); save(); ui.lotId=null; render()"); pg.wait_for_timeout(100)
        t = pg.inner_text('.lotcard')
        check('imposta i prezzi' in t and 'Guadagno previsto ai prezzi impostati' not in pg.inner_text('#view'), f'{tag}: no projection without prices')
        pg.click('.lotcard'); pg.wait_for_timeout(100)
        pg.click('[data-act=lotPrices]'); pg.wait_for_timeout(150)
        rows = pg.query_selector_all('.mwrap .lprow'); check(len(rows) == 2, f'{tag}: prices editor lists remaining cards')
        pg.fill('.mwrap .lprow >> nth=0 >> .lp_sell', 'abc'); pg.click('[data-act=lotPricesSave]'); pg.wait_for_timeout(100)
        check(pg.query_selector('.mwrap .lprow') is not None, f'{tag}: invalid price refused')
        pg.fill('.mwrap .lprow >> nth=0 >> .lp_sell', '12'); pg.fill('.mwrap .lprow >> nth=1 >> .lp_sell', '10'); pg.select_option('.mwrap .lprow >> nth=1 >> .lp_plat', 'Cardmarket')
        pg.click('[data-act=lotPricesSave]'); pg.wait_for_timeout(150)
        st = ev("(()=>{const s=lotStats(lotById(_L)); return [s.pot, s.proj]})()")
        check(st == [30.4, 8.4], f'{tag}: prices saved and projection updated {st}')
        check('Guadagno previsto' in pg.inner_text('.lotcalc'), f'{tag}: breakdown shown after setting prices')
        ow = ev("document.documentElement.scrollWidth - document.documentElement.clientWidth"); check(ow <= 0, f'{tag}: no overflow')
        # salvare senza toccare nulla non cambia le piattaforme: una tolta dalle impostazioni resta, una carta senza prezzo non ne riceve una
        ev("(()=>{const [k,a]=db.cards.filter(c=>c.lot===_L); k.plat='Pippo'; k.sell=5; a.sell=null; a.plat=''; save(); render();})()"); pg.wait_for_timeout(100)
        pg.click('[data-act=lotPrices]'); pg.wait_for_timeout(150)
        pg.click('[data-act=lotPricesSave]'); pg.wait_for_timeout(150)
        pl = ev("db.cards.filter(c=>c.lot===_L).map(c=>[c.plat, c.sell])")
        check(pl == [['Pippo', 5], ['', None]], f'{tag}: unchanged save keeps platforms {pl}')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
