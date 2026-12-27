import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.undo=null;
  db.storages=[normStore({name:'Album', type:'binder', pages:3, perPage:9}), normStore({name:'Scatola', type:'box', capacity:50})];
  window._B=db.storages[0].id; window._X=db.storages[1].id;
  const k={game:'ygo', name:'Blackwing - Kalut the Moon Shadow', set:'Raging Battle', rarity:'Common', lang:'EN', cond:'NM', buy:0.2, buyDate:'2026-10-01'};
  const c=normCard({...k, qty:10}); db.cards.push(c); window._K=c.id; ui.group=false; save(); })()"""
POCK = "(()=>{ const m={}; db.cards.filter(c=>c.name.startsWith('Blackwing') && c.status!=='sold').forEach(c=>{ const k=c.loc.s? (c.loc.p+':'+c.loc.sl) : 'none'; m[k]=(m[k]||0)+c.qty; }); return m; })()"
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':850},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); ev(SETUP)
        # 1) metti qui da tasca vuota
        ev("ui.view='store'; ui.store.id=_B; ui.store.page=1; render()")
        pg.click('.slot[data-act=slotEmpty] >> nth=0'); pg.click('.mwrap [data-act=placeHere]')
        check(ev(POCK) == {'1:1':3, 'none':7}, f'{tag}: place here puts 3, 7 left {ev(POCK)}')
        check('×3' in pg.inner_text('.binder .slot.full'), f'{tag}: pocket shows ×3')
        # 2) catena dal modulo: la voce restante
        rest = ev("db.cards.find(c=>c.name.startsWith('Blackwing') && !c.loc.s).id")
        ev(f"formCard(db.cards.find(c=>c.id==='{rest}'))"); pg.wait_for_selector('#f_store')
        pg.click('[data-act=fFree]')
        check(pg.input_value('#f_page') == '1' and pg.input_value('#f_slot') == '2', f'{tag}: first free = next pocket after the full one')
        pg.click('[data-act=fSave]'); pg.wait_for_selector('.mwrap .btn.pri:has-text("Metti 3 qui")'); pg.click('.mwrap .btn.pri:has-text("Metti 3 qui")')
        pg.wait_for_function("document.querySelector('#f_qty') && document.querySelector('#f_qty').value==='4'")
        check(ev(POCK) == {'1:1':3, '1:2':3, 'none':4}, f'{tag}: form split 3 + 4 left, form reopened for the rest')
        pg.click('[data-act=fFree]'); pg.click('[data-act=fSave]'); pg.click('.mwrap .btn.pri:has-text("Metti 3 qui")')
        pg.wait_for_function("document.querySelector('#f_qty') && document.querySelector('#f_qty').value==='1'")
        pg.click('[data-act=fFree]'); pg.click('[data-act=fSave]'); pg.wait_for_timeout(250)
        check(ev(POCK) == {'1:1':3, '1:2':3, '1:3':3, '1:4':1}, f'{tag}: chain ends 3/3/3/1 {ev(POCK)}')
        check(ev("duplicates().length") == 0, f'{tag}: parts in different pockets are not duplicates')
        # 3) tasca piena dal modulo
        ev("while(modals.length) closeModal(); formCard(null,{game:'ygo', set:'Raging Battle', rarity:'Common'})"); pg.wait_for_selector('#f_name')
        pg.fill('#f_name', 'Blackwing - Kalut the Moon Shadow'); ev("$('#f_store').value=_B; formLoc(); $('#f_page').value='1'; $('#f_slot').value='1'")
        pg.click('[data-act=fSave]'); pg.wait_for_selector('.mwrap .btn.pri:has-text("Salva senza posto")')
        check('ha già 3 copie' in pg.inner_text('body'), f'{tag}: full pocket warning')
        pg.click('.mwrap .btn.pri:has-text("Salva senza posto")'); pg.wait_for_timeout(200)
        check(ev(POCK).get('none') == 1 and ev(POCK)['1:1'] == 3, f'{tag}: saved without place')
        # 4) storico: un solo acquisto da 10
        h = ev("(()=>{ const h=cardHistory(grpKey(db.cards.find(c=>c.id===_K))); return h.buys.map(b=>b.qty) })()")
        check(sorted(h) == [1, 10], f'{tag}: history keeps the purchase as one row {h}')
        # 5) scatola senza limite
        ev("(()=>{ const c=normCard({game:'ygo', name:'Pot of Greed', set:'LOB', rarity:'Rare', qty:12}); db.cards.push(c); window._P=c.id; })()")
        r = ev("(()=>{ const c=db.cards.find(x=>x.id===_P); const r=placeCard(c,{s:_X,p:null,sl:5}); return [r.placed, !!r.rest, c.qty] })()")
        check(r == [12, False, 12], f'{tag}: box has no limit')
        # 6) tasca troppo piena (dati vecchi)
        ev("(()=>{ const a=normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:2, buy:1, loc:{s:_B,p:2,sl:1}}), b2=normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'UR', qty:2, buy:2, loc:{s:_B,p:2,sl:1}}); db.cards.push(a,b2); save(); })()")
        check(ev("overfull().length") == 1 and ev("conflicts().length") == 0, f'{tag}: overfull detected, not a conflict')
        ev("ui.view='home'; render()"); check('1 tasca con più di 3 copie' in pg.inner_text('#view'), f'{tag}: home alert')
        ev("ui.view='store'; ui.store.id=_B; ui.store.page=2; render()"); check('4 copie: max 3' in pg.inner_text('.binder'), f'{tag}: pocket badge')
        # 7) Riordina divide e annulla ripristina
        ev("db.cards.forEach(c=>{ if(c.loc.s===_B) c.loc={s:null,p:null,sl:null}; }); db.cards.filter(c=>c.id!==_K && c.name.startsWith('Blackwing')).forEach(c=>{ const k=db.cards.find(x=>x.id===_K); k.qty+=c.qty; db.cards=db.cards.filter(x=>x!==c); }); save()")
        check(ev(POCK) == {'none':11}, f'{tag}: reset to one entry of 11 {ev(POCK)}')
        ev("while(modals.length) closeModal()"); ev("ui.view='org'; ui.org.targets=[_B]; ui.org.coll=true; ui.org.sale=true; ui.org.unplaced=true; ui.org.others=false; render()")
        pg.click('[data-act=plan][data-m=full]'); pg.wait_for_selector('#planBox')
        check('di 11' in pg.inner_text('#planBox'), f'{tag}: plan shows split parts')
        pg.click('#planBox [data-act=apply]'); pg.click('.mwrap .btn.pri:has-text("Applica")'); pg.wait_for_timeout(200)
        pk = ev(POCK); vals = sorted(pk.values())
        check(vals == [2, 3, 3, 3] and 'none' not in pk, f'{tag}: Riordina 3/3/3/2 in a row {pk}')
        check(ev("overfull().length") == 0 and ev("conflicts().length") == 0, f'{tag}: no overfull after reorder')
        ev("undoPlan()")
        check(ev(POCK) == {'none':11} and ev("db.cards.filter(c=>c.name.startsWith('Blackwing')).length") == 1, f'{tag}: undo restores one entry')
        # 8) sync/normalizzazione dell'annulla
        ev("ui.plan=computePlan('full'); applyPlan()"); u = ev("(()=>{ const d=normDb(JSON.parse(JSON.stringify(db))); return [Object.keys(d.undo.qty).length, d.undo.created.length] })()")
        check(u[0] >= 1 and u[1] >= 3, f'{tag}: undo data survives save {u}')
        pg.screenshot(path=f'/tmp/pocket_{tag}.png')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
