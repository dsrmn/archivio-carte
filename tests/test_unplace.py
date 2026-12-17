import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.storages=[normStore({name:'Album', type:'binder', pages:2, perPage:9})]; const B=db.storages[0].id; window._B=B;
  const K={game:'ygo', name:'Kalut', set:'RA', rarity:'C', cond:'NM', lang:'EN', buy:0.2, buyDate:'2026-10-01'};
  const a=normCard({...K, qty:3, loc:{s:B,p:1,sl:1}}), t=normCard({...K, qty:1}), dm=normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:1, loc:{s:B,p:1,sl:2}});
  db.cards.push(a,t,dm); window._A=a.id; window._T=t.id; window._DM=dm.id; window._K=grpKey(a); ui.lastMove=null; save();
  ui.view='store'; ui.store.id=B; ui.store.page=1; render(); scrollTo(0,0); })()"""
ST = "(()=>{ const k=db.cards.filter(c=>c.name==='Kalut'); return [k.filter(c=>c.loc.s).reduce((t,c)=>t+c.qty,0), k.filter(c=>!c.loc.s).reduce((t,c)=>t+c.qty,0), k.length]; })()"
def center(pg, sel):
    b = pg.query_selector(sel).bounding_box(); return b['x'] + b['width']/2, b['y'] + b['height']/2
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        # 1 copy from card detail
        ev("showCard(_A)"); pg.click('.mwrap [data-act=unplaceAsk]'); pg.click('.mwrap .btn.pri:has-text("Solo 1 copia")'); pg.wait_for_timeout(150)
        check(ev(ST) == [2, 2, 2], f'{tag}: one copy out, merged with the same unplaced purchase {ev(ST)}')
        check(pg.query_selector('[data-act=moveUndo]') is not None and '×2' in pg.inner_text('#dbinder .dslot[data-i="0"]'), f'{tag}: album shows ×2 and undo')
        pg.click('[data-act=moveUndo]'); pg.wait_for_timeout(100)
        check(ev(ST) == [3, 1, 2], f'{tag}: undo restores {ev(ST)}')
        # all copies
        ev("showCard(_A)"); pg.click('.mwrap [data-act=unplaceAsk]'); pg.click('.mwrap .btn:has-text("Tutte e 3")'); pg.wait_for_timeout(150)
        check(ev(ST) == [0, 4, 1], f'{tag}: all copies out, one entry {ev(ST)}')
        pg.click('[data-act=moveUndo]'); pg.wait_for_timeout(100); check(ev(ST) == [3, 1, 2], f'{tag}: undo again')
        # group view button
        ev("grpView(_K)"); pg.click('.mwrap [data-act=unplaceOne]'); pg.wait_for_timeout(150)
        check(ev(ST) == [2, 2, 2] and pg.query_selector('.mwrap') is not None and 'Kalut' in pg.inner_text('.mwrap h2'), f'{tag}: ⤓ in versions view removes one, view stays open')
        ev("while(modals.length) closeModal()"); pg.click('[data-act=moveUndo]'); pg.wait_for_timeout(100)
        # drag onto the drop zone
        x0,y0 = center(pg, '#dbinder .dslot[data-i="0"]')
        if tag == 'desk':
            pg.mouse.move(x0,y0); pg.mouse.down(); pg.mouse.move(x0+10,y0+10, steps=3)
            check(pg.query_selector('#dropOut') is not None, f'{tag}: drop zone appears while dragging')
            x1,y1 = center(pg, '#dropOut'); pg.mouse.move(x1,y1, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
        else:
            ev("""([x0,y0])=>new Promise(res=>{ const el=document.elementFromPoint(x0,y0); const mk=(x,y)=>new Touch({identifier:9,target:el,clientX:x,clientY:y});
              const fire=(type,x,y)=>{ const t=mk(x,y); el.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true})); };
              fire('touchstart',x0,y0); setTimeout(()=>{ fire('touchmove',x0+5,y0+5); const z=document.querySelector('#dropOut').getBoundingClientRect(); const x1=z.left+z.width/2, y1=z.top+z.height/2; for(let i=1;i<=8;i++) fire('touchmove',x0+(x1-x0)*i/8,y0+(y1-y0)*i/8); fire('touchend',x1,y1); res(); }, 450); })""", [x0,y0]); pg.wait_for_timeout(200)
        check(ev(ST) == [2, 2, 2] and pg.query_selector('#dropOut') is None, f'{tag}: drop on the bar removes one copy {ev(ST)}')
        check(pg.query_selector('.mwrap') is None, f'{tag}: no dialog opened by the drop')
        # single copy: no question
        ev("showCard(_DM)"); pg.click('.mwrap [data-act=unplaceAsk]'); pg.wait_for_timeout(150)
        check(not ev("db.cards.find(c=>c.id===_DM).loc.s") and pg.query_selector('.mwrap') is None, f'{tag}: single copy removed directly')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
