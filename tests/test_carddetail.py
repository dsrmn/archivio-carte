import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.lots=[]; db.storages=[normStore({name:'Album Test', type:'binder', pages:2, perPage:9})]; const B=db.storages[0].id;
  const a=normCard({game:'ygo', name:'Blackwing - Kalut the Moon Shadow with a very long name', set:'Raging Battle', code:'RGBT-EN012', rarity:'Common', cond:'NM', lang:'EN', edition:'1st', qty:2, buy:1, sell:5, plat:'Cardmarket', status:'sale', notes:'Nota di prova', loc:{s:B,p:1,sl:2}});
  const n=normCard({game:'pkm', name:'Pikachu', set:'Base', rarity:'C', qty:1, status:'coll'});
  db.cards.push(a,n); window._A=a.id; window._N=n.id; ui.cardTab='info'; save(); render(); })()"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag, vp in [('desktop', {'width':1280,'height':900}), ('phone', {'width':390,'height':844})]:
        ctx=b.new_context(viewport=vp); pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(APP); pg.wait_for_timeout(400); ev=pg.evaluate
        ev(SETUP); ev("showCard(_A)"); pg.wait_for_timeout(200)
        t = pg.inner_text('.mwrap .cd-tiles').replace('\u00a0',' ')
        for s in ['5,00 €','1,00 €','Album Test','Pag. 1','Tasca 2','Guadagno']:
            check(s.lower() in t.lower(), f'{tag}: tiles show "{s}"')
        check('Raging Battle' in pg.inner_text('.mwrap .cd-sub') and 'RGBT-EN012' in pg.inner_text('.mwrap .cd-sub'), f'{tag}: subtitle with set and code')
        check('Nota di prova' in pg.inner_text('.mwrap .cd-note'), f'{tag}: notes highlighted')
        check(pg.is_visible('.mwrap .cd-pane[data-p=info]') and not pg.is_visible('.mwrap .cd-pane[data-p=hist]'), f'{tag}: details tab open first')
        pg.click('.mwrap [data-act=cdTab][data-t=hist]'); pg.wait_for_timeout(100)
        check(pg.is_visible('.mwrap .cd-pane[data-p=hist]') and not pg.is_visible('.mwrap .cd-pane[data-p=info]'), f'{tag}: history tab switches')
        pg.click('.mwrap [data-act=cdTab][data-t=info]')
        pg.click('.mwrap .detail .qbox button >> nth=1'); pg.wait_for_timeout(100)
        check(ev("db.cards.find(c=>c.id===_A).qty") == 3, f'{tag}: copies stepper works')
        ow = ev("(()=>{const m=document.querySelector('.mwrap .modal'); return m.scrollWidth-m.clientWidth})()"); check(ow <= 0, f'{tag}: no sideways overflow')
        for act in ['showInStore','unplaceAsk','edit']:
            check(pg.query_selector(f'.mwrap [data-act={act}]') is not None, f'{tag}: action {act} present')
        ev("while(modals.length) closeModal(); showCard(_N)"); pg.wait_for_timeout(150)
        check('senza posto' in pg.inner_text('.mwrap .cd-tiles').lower() and pg.query_selector('.mwrap .cd-acts [data-act=autoPlace]') is not None, f'{tag}: unplaced card offers a place')
        check(pg.query_selector('.mwrap .cd-note') is None, f'{tag}: no empty notes box')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
