import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.orders=[];
  const c=normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:3, buy:2, plat:'Cardmarket', sell:10}); db.cards.push(c); window._C=c.id;
  db.orders.push(normOrder({platform:'Di persona', date:'2026-11-01', status:'consegnato'}), normOrder({platform:'Di persona', date:'2026-11-02', status:'da_pagare', buyer:'Luca'}),
    normOrder({platform:'Vinted', date:'2026-11-03', status:'da_spedire'}), normOrder({platform:'Di persona', date:'2026-11-04', status:'da_spedire'}));
  save(); })()"""
vis = lambda pg, sel: pg.evaluate(f"(()=>{{ const e=document.querySelector('{sel}'); return !!e && e.offsetParent !== null; }})()")
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        check(ev("db.orders[3].status") == 'consegnato', f'{tag}: in-person order is never "to ship"')
        ev("sellForm(_C)"); pg.wait_for_selector('#x_plat')
        check(not vis(pg, '#x_shipIn') and vis(pg, '#x_order') and vis(pg, '#x_status') and not vis(pg, '#x_handnote'), f'{tag}: Cardmarket hides shipping, keeps order')
        pg.select_option('#x_plat', 'IRL contanti')
        check(not vis(pg, '#x_shipIn') and not vis(pg, '#x_shipOut') and not vis(pg, '#x_order') and not vis(pg, '#x_status') and vis(pg, '#x_handnote') and vis(pg, '#x_buyer'), f'{tag}: in person hides shipping, order and status')
        check('facoltativo' in pg.inner_text('#x_buylbl').lower(), f'{tag}: buyer optional')
        pg.select_option('#x_plat', 'Vinted'); check(vis(pg, '#x_shipIn') and vis(pg, '#x_order'), f'{tag}: back to Vinted shows them again')
        pg.select_option('#x_plat', 'IRL contanti'); pg.fill('#x_unit', '12'); pg.fill('#x_buyer', 'Mario')
        n0 = ev("db.orders.length"); pg.click('[data-act=sellSave]'); pg.wait_for_timeout(200)
        s = ev("db.sales[db.sales.length-1]")
        check(s['order'] == '' and s['shipIn'] == 0 and s['shipOut'] == 0 and s['platform'] == 'IRL contanti' and 'Acquirente: Mario' in s['notes'] and ev("db.orders.length") == n0, f'{tag}: in-person sale has no order and no shipping')
        check(ev("db.cards[0].qty") == 2, f'{tag}: copy sold')
        # edit sale keeps shipping hidden
        ev(f"sellForm(null, '{s['id']}')"); pg.wait_for_selector('#x_plat')
        check(not vis(pg, '#x_shipIn') and vis(pg, '#x_handnote'), f'{tag}: editing an in-person sale hides shipping')
        ev("while(modals.length) closeModal()")
        # normal sale still creates an order
        ev("sellForm(_C)"); pg.wait_for_selector('#x_plat'); pg.select_option('#x_plat', 'Vinted'); pg.fill('#x_unit', '15'); pg.click('[data-act=sellSave]'); pg.wait_for_timeout(200)
        s2 = ev("db.sales[db.sales.length-1]"); o = ev(f"orderById('{s2['order']}')")
        check(o and o['status'] == 'da_spedire' and o['platform'] == 'Vinted', f'{tag}: Vinted sale still creates an order to ship')
        # orders page
        ev("ui.reg.page='ord'; ui.reg.ost=''; go('sales')"); pg.wait_for_timeout(150)
        t = pg.inner_text('#view')
        check('Luca' in t and 'vendite di persona non compaiono' in t and len(pg.query_selector_all('#view .list .srow')) == 3, f'{tag}: delivered in-person orders hidden, unpaid one shown')
        check('Tutti (3)' in t, f'{tag}: counts exclude hidden orders')
        check(ev("document.documentElement.scrollWidth <= innerWidth"), f'{tag}: no overflow')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
