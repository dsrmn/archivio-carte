import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.storages=[normStore({name:'Album', type:'binder', pages:2, perPage:9})]; const B=db.storages[0].id; window._B=B;
  const K={game:'ygo', name:'Kalut', set:'Raging Battle', rarity:'Common'};
  const a=normCard({...K, cond:'NM', lang:'EN', qty:2, buy:0.2, buyDate:'2026-10-01', loc:{s:B,p:1,sl:5}});
  const b2=normCard({...K, cond:'EX', lang:'IT', qty:1, buy:0.3, buyDate:'2026-11-01', loc:{s:B,p:2,sl:3}});
  const c=normCard({...K, cond:'PL', lang:'EN', qty:2, buy:0.1, buyDate:'2026-11-05'});
  const d=normCard({...K, cond:'NM', lang:'EN', qty:1, buy:0.2, buyDate:'2026-10-01'});
  const pot=normCard({game:'ygo', name:'Pot', set:'LOB', rarity:'R', qty:1, loc:{s:B,p:1,sl:6}});
  db.cards.push(a,b2,c,d,pot); db.sales.push(normSale({cardId:d.id, date:'2026-11-10', qty:1, unit:1, platform:'Vinted', cost:0.2, snap:snapOf(d)}));
  window._A=a.id; window._K=grpKey(a); ui.lastMove=null; save(); })()"""
WHERE = "(()=>{ const m={}; db.cards.filter(c=>c.name==='Kalut').forEach(c=>{ const k=c.loc.s? c.loc.p+':'+c.loc.sl : 'none'; (m[k]=m[k]||[]).push(c.cond+c.qty); }); Object.keys(m).forEach(k=>m[k]=m[k].sort().join('+')); return m; })()"
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        before = ev(WHERE)
        ev("ui.view='arch'; render(); grpView(_K)"); pg.wait_for_selector('.mwrap [data-act=gather]')
        check('Riunisci le copie' in pg.inner_text('.mwrap .mf'), f'{tag}: button in versions view')
        pg.click('.mwrap [data-act=gather]'); pg.wait_for_timeout(250)
        w = ev(WHERE)
        check(w == {'1:5':'NM3', '1:7':'EX1+PL2'}, f'{tag}: 6 copies in 2 pockets, Pot pocket skipped {w}')
        check(ev("db.cards.filter(c=>c.name==='Kalut' && c.cond==='NM').length") == 1 and ev("db.sales[0].cardId") == ev("_A"), f'{tag}: same purchase merged, sale relinked')
        check(ev("ui.view") == 'store' and ev("ui.store.page") == 1 and pg.query_selector('[data-act=moveUndo]') is not None and pg.query_selector('.mwrap') is None, f'{tag}: shows the album with undo')
        check(ev("overfull().length") == 0 and ev("conflicts().length") == 0, f'{tag}: no overfull, no conflicts')
        check(not ev("canGather(_K)"), f'{tag}: button gone once gathered')
        ev("showCard(_A)"); check(pg.query_selector('.mwrap [data-act=gather]') is None, f'{tag}: no button on card when already together')
        ev("while(modals.length) closeModal()")
        pg.click('[data-act=moveUndo]'); pg.wait_for_timeout(150)
        check(ev(WHERE) == before and ev("db.cards.filter(c=>c.name==='Kalut').length") == 4, f'{tag}: undo restores {ev(WHERE)}')
        ev("showCard(_A)"); check(pg.query_selector('.mwrap [data-act=gather]') is not None, f'{tag}: button on card when scattered')
        pg.click('.mwrap [data-act=gather]'); pg.wait_for_timeout(200)
        check(ev(WHERE) == {'1:5':'NM3', '1:7':'EX1+PL2'}, f'{tag}: gather from card detail')
        # box: everything in one slot
        ev("""(()=>{ db.storages.push(normStore({name:'Scatola', type:'box', capacity:50})); const X=db.storages[1].id; db.cards.forEach(c=>{ if(c.name==='Kalut') c.loc={s:X,p:null,sl:c.cond==='NM'?4:9}; }); save(); })()""")
        ev("gatherCard(_K)")
        check(len(set(ev("db.cards.filter(c=>c.name==='Kalut').map(c=>c.loc.s+':'+c.loc.sl)"))) == 1, f'{tag}: box keeps all copies in one slot')
        check(ev("document.documentElement.scrollWidth <= innerWidth"), f'{tag}: no overflow')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
