import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.storages=[normStore({name:'Album', type:'binder', pages:3, perPage:9})]; const B=db.storages[0].id; window._B=B;
  const K={game:'ygo', name:'Kalut', set:'RA', rarity:'C', buy:0.2, buyDate:'2026-10-01'};
  db.cards.push(normCard({...K, qty:3, loc:{s:B,p:1,sl:1}}), normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:1, loc:{s:B,p:1,sl:2}}),
    normCard({game:'ygo', name:'Pot', set:'LOB', rarity:'R', qty:2, buy:1, loc:{s:B,p:1,sl:3}}), normCard({game:'ygo', name:'Pot', set:'LOB', rarity:'R', qty:2, buy:2, loc:{s:B,p:1,sl:4}}));
  ui.lastMove=null; save(); ui.view='store'; ui.store.id=B; ui.store.page=1; render(); scrollTo(0,0); })()"""
WHERE = "(()=>{ const m={}; db.cards.forEach(c=>{ if(c.loc.s){ const k=c.loc.p+':'+c.loc.sl; (m[k]=m[k]||[]).push(c.name+'x'+c.qty); } }); Object.keys(m).forEach(k=>m[k]=m[k].sort().join('+')); return m; })()"
def center(pg, sel):
    b = pg.query_selector(sel).bounding_box(); return b['x'] + b['width']/2, b['y'] + b['height']/2
def mdrag(pg, a, b):
    x0,y0 = center(pg, a); x1,y1 = center(pg, b)
    pg.mouse.move(x0,y0); pg.mouse.down(); pg.mouse.move(x0+10,y0+10, steps=3); pg.mouse.move(x1,y1, steps=8); pg.mouse.up(); pg.wait_for_timeout(150)
TOUCH = """([x0,y0,x1,y1,hold])=>new Promise(res=>{ const el=document.elementFromPoint(x0,y0); const mk=(x,y)=>new Touch({identifier:7,target:el,clientX:x,clientY:y});
  const fire=(type,x,y)=>{ const t=mk(x,y); el.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true})); };
  fire('touchstart',x0,y0); setTimeout(()=>{ for(let i=1;i<=8;i++) fire('touchmove',x0+(x1-x0)*i/8,y0+(y1-y0)*i/8); fire('touchend',x1,y1); res(); }, hold); })"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        S = lambda i: f'#dbinder .dslot[data-i="{i}"]'
        def drag(a, bsel, hold=450):
            if tag == 'desk': mdrag(pg, a, bsel)
            else:
                x0,y0 = center(pg, a); x1,y1 = center(pg, bsel); ev(TOUCH, [x0,y0,x1,y1,hold]); pg.wait_for_timeout(200)
        drag(S(0), S(4))
        check(ev(WHERE) == {'1:1':'Kalutx2','1:5':'Kalutx1','1:2':'Dark Magicianx1','1:3':'Potx2','1:4':'Potx2'}, f'{tag}: drag moves only one copy {ev(WHERE)}')
        check(pg.query_selector('[data-act=moveUndo]') is not None and pg.query_selector('.mwrap') is None, f'{tag}: undo shown, no dialog opened')
        drag(S(0), S(4))
        check(ev(WHERE)['1:5'] == 'Kalutx2' and ev(WHERE)['1:1'] == 'Kalutx1' and ev("db.cards.filter(c=>c.name==='Kalut').length") == 2, f'{tag}: same purchase merges into one entry {ev(WHERE)}')
        drag(S(4), S(1))
        check(ev(WHERE)['1:5'] == 'Kalutx2' and ev(WHERE)['1:2'] == 'Dark Magicianx1', f'{tag}: 2 copies onto another card: not moved {ev(WHERE)}')
        drag(S(1), S(0))
        check(ev(WHERE)['1:1'] == 'Dark Magicianx1' and ev(WHERE)['1:2'] == 'Kalutx1', f'{tag}: single copy onto another card swaps {ev(WHERE)}')
        drag(S(2), S(3))
        w = ev(WHERE)
        check(w.get('1:4') == 'Potx1+Potx2' and w.get('1:3') == 'Potx1', f'{tag}: different purchase joins as its own entry {w}')
        drag(S(2), S(3))
        check(ev(WHERE).get('1:3') == 'Potx1' and ev(WHERE).get('1:4') == 'Potx1+Potx2', f'{tag}: full pocket refuses')
        check(ev("db.cards.filter(c=>c.name==='Pot').reduce((t,c)=>t+c.qty,0)") == 4 and ev("db.cards.filter(c=>c.name==='Kalut').reduce((t,c)=>t+c.qty,0)") == 3, f'{tag}: no copies lost')
        pg.click('[data-act=moveUndo]'); pg.wait_for_timeout(100)
        check(ev(WHERE).get('1:3') == 'Potx2' and ev(WHERE).get('1:4') == 'Potx2' and ev("db.cards.filter(c=>c.name==='Pot').length") == 2, f'{tag}: undo restores {ev(WHERE)}')
        ev("(()=>{ const k=db.cards.filter(c=>c.name==='Kalut'); })()")
        # flip page while dragging
        if tag == 'desk':
            x0,y0 = center(pg, S(1)); xa,ya = center(pg, '[data-act=pg][data-d="1"]')
            pg.mouse.move(x0,y0); pg.mouse.down(); pg.mouse.move(x0+10,y0+10, steps=3); pg.mouse.move(xa,ya, steps=6); pg.wait_for_timeout(900)
            x1,y1 = center(pg, S(13)); pg.mouse.move(x1,y1, steps=6); pg.mouse.up(); pg.wait_for_timeout(150)
        else:
            x0,y0 = center(pg, S(1)); xa,ya = center(pg, '[data-act=pg][data-d="1"]')
            ev("""([x0,y0,xa,ya])=>new Promise(res=>{ const el=document.elementFromPoint(x0,y0); const mk=(x,y)=>new Touch({identifier:8,target:el,clientX:x,clientY:y});
              const fire=(type,x,y)=>{ const t=mk(x,y); el.dispatchEvent(new TouchEvent(type,{touches:type==='touchend'?[]:[t],changedTouches:[t],bubbles:true,cancelable:true})); };
              fire('touchstart',x0,y0); setTimeout(()=>{ for(let i=1;i<=6;i++) fire('touchmove',x0+(xa-x0)*i/6,y0+(ya-y0)*i/6); setTimeout(()=>{ const s=document.querySelector('#dbinder .dslot[data-i="13"]').getBoundingClientRect(); const x1=s.left+s.width/2, y1=s.top+s.height/2; for(let i=1;i<=6;i++) fire('touchmove',xa+(x1-xa)*i/6,ya+(y1-ya)*i/6); fire('touchend',x1,y1); res(); }, 900); }, 450); })""", [x0,y0,xa,ya]); pg.wait_for_timeout(200)
        check(ev(WHERE).get('2:5') == 'Kalutx1' and '1:2' not in ev(WHERE) and ev("ui.store.page") == 2, f'{tag}: hold on arrow turns page, drop on page 2 {ev(WHERE)}')
        # tap still opens
        ev("ui.store.page=1; render()"); pg.click(S(0)); pg.wait_for_timeout(150)
        check(pg.query_selector('.mwrap') is not None and 'Dark Magician' in pg.inner_text('.mwrap h2'), f'{tag}: tap still opens the card')
        ev("while(modals.length) closeModal()")
        if tag == 'mob':
            before = ev(WHERE); x0,y0 = center(pg, S(4)); x1,y1 = center(pg, S(8))
            ev(TOUCH, [x0,y0,x1,y1,60]); pg.wait_for_timeout(200)
            check(ev(WHERE) == before, f'{tag}: quick swipe scrolls, does not drag')
        check(ev("document.querySelector('.dghost')") is None and not ev("document.body.classList.contains('dragging')"), f'{tag}: drag state cleaned up')
        pg.screenshot(path=f'/tmp/drag_{tag}.png')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
