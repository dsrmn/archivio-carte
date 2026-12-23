import os, json
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SETUP = """(()=>{ db.cards=[]; db.sales=[]; db.storages=[normStore({name:'Album', type:'binder', pages:2, perPage:9})]; const B=db.storages[0].id; window._B=B;
  const J={game:'ygo', name:'Junk Warrior', set:'Duelist Pack', rarity:'Rare'};
  db.cards.push(normCard({...J, cond:'NM', qty:1, buy:1, loc:{s:B,p:1,sl:3}}), normCard({...J, cond:'NM', qty:1, buy:2, loc:{s:B,p:1,sl:3}}), normCard({...J, edition:'1st', cond:'EX', qty:1, buy:3, loc:{s:B,p:1,sl:3}}),
    normCard({...J, cond:'EX', qty:1, buy:1.5, loc:{s:B,p:1,sl:4}}), normCard({...J, edition:'1st', cond:'EX', qty:1, buy:3.5, loc:{s:B,p:1,sl:4}}),
    normCard({...J, edition:'1st', cond:'NM', qty:2, buy:4, loc:{s:B,p:1,sl:8}}),
    normCard({game:'ygo', name:'Pot', set:'LOB', rarity:'R', qty:1, loc:{s:B,p:1,sl:9}}));
  window._K=grpKey(db.cards[0]); })()"""
WHERE = "(()=>{ const m={}; db.cards.filter(c=>c.name==='Junk Warrior').forEach(c=>{ const k=c.loc.s? c.loc.p+':'+c.loc.sl : 'none'; (m[k]=m[k]||[]).push((c.edition==='1st'?'1st':'x')+c.qty); }); Object.keys(m).forEach(k=>m[k]=m[k].sort().join('+')); return m; })()"
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':900},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.set_default_timeout(6000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(3000); ev(SETUP)
        check(ev("conflicts().length") == 2, f'{tag}: mixed editions in a pocket count as conflict')
        n = ev("fixEditionMix(db)")
        w = ev(WHERE)
        check(n == 5 and w == {'none':'1st1+1st1+x1+x1+x1', '1:8':'1st2'}, f'{tag}: mixed pockets emptied, clean pockets untouched ({n}) {w}')
        check(ev("db.cards.find(c=>c.name==='Pot').loc.sl") == 9, f'{tag}: other cards untouched')
        # load path: mixed data in storage -> cleaned on open, with notice
        ev(SETUP); ev("saveLocal()"); pg.wait_for_function('!NAV.busy && NAV.d === navDepth()'); pg.reload(); pg.wait_for_timeout(900)
        ev("window._B=db.storages[0].id; window._K=grpKey(db.cards.find(c=>c.name==='Junk Warrior'))")
        check(ev(WHERE).get('none') == '1st1+1st1+x1+x1+x1' and 'copie tolte' in pg.inner_text('body'), f'{tag}: cleaned when the app opens, with notice')
        # gather keeps families apart
        ev("gatherCard(_K)"); w = ev(WHERE)
        mixed = [k for k,v in w.items() if '1st' in v and 'x' in v]
        check(not mixed and 'none' not in w and sum(int(x[-1]) for v in w.values() for x in v.split('+')) == 7, f'{tag}: Riunisci keeps 1st editions apart {w}')
        check(w.get('1:8') == '1st2+1st1' or w.get('1:8','').count('1st') == 2, f'{tag}: 1st editions joined the 1st pocket {w}')
        check(ev("conflicts().length") == 0, f'{tag}: no conflicts after gather')
        # Riordina keeps families apart
        ev("db.cards.forEach(c=>c.loc={s:null,p:null,sl:null}); ui.org.targets=[_B]; ui.org.coll=true; ui.org.sale=true; ui.org.unplaced=true; ui.org.others=false; ui.plan=computePlan('full'); applyPlan()")
        w = ev(WHERE); check(not [k for k,v in w.items() if '1st' in v and 'x' in v] and ev("conflicts().length") == 0, f'{tag}: Riordina keeps 1st editions apart {w}')
        # drag: 1st onto non-1st pocket of same card
        ev("""(()=>{ db.cards=db.cards.filter(c=>c.name!=='Junk Warrior'); const J={game:'ygo', name:'Junk Warrior', set:'Duelist Pack', rarity:'Rare'};
          db.cards.push(normCard({...J, edition:'1st', qty:1, loc:{s:_B,p:1,sl:1}}), normCard({...J, qty:2, loc:{s:_B,p:1,sl:2}})); save(); })()""")
        r = ev("(()=>{ const s=storeById(_B); moveSlot(s, 0, 1); return [db.cards.filter(c=>c.name==='Junk Warrior').map(c=>(c.edition==='1st'?'1st':'x')+'@'+c.loc.sl).sort(), conflicts().length]; })()")
        check(r == [['1st@2', 'x@1'], 0], f'{tag}: dragging a 1st onto non-1st swaps, never mixes {r}')
        r = ev("(()=>{ const s=storeById(_B); moveSlot(s, 0, 1); return db.cards.filter(c=>c.name==='Junk Warrior').map(c=>(c.edition==='1st'?'1st':'x')+'@'+c.loc.sl+'x'+c.qty).sort(); })()")
        check(r == ['1st@2x1', 'x@1x2'], f'{tag}: 2 non-1st onto 1st pocket refused {r}')
        # first free slot for a new 1st copy skips the non-1st pocket
        r = ev("(()=>{ const l=sameCardLoc({game:'ygo', name:'Junk Warrior', set:'Duelist Pack', rarity:'Rare', edition:'1st'}); return l && l.sl; })()")
        check(r == 2, f'{tag}: first free for a 1st copy = 1st pocket ({r})')
        r = ev("(()=>{ const l=sameCardLoc({game:'ygo', name:'Junk Warrior', set:'Duelist Pack', rarity:'Rare', edition:'unl'}); return l && l.sl; })()")
        check(r == 1, f'{tag}: first free for an unlimited copy = its own pocket ({r})')
        # form warns when saving 1st into the non-1st pocket
        ev("while(modals.length) closeModal(); formCard(null,{game:'ygo', set:'Duelist Pack', rarity:'Rare', edition:'1st'})"); pg.wait_for_selector('#f_name')
        pg.fill('#f_name', 'Junk Warrior'); ev("$('#f_store').value=_B; formLoc(); $('#f_page').value='1'; $('#f_slot').value='1'")
        if pg.query_selector('#f_ed'): pg.select_option('#f_ed', '1st')
        pg.click('[data-act=fSave]'); pg.wait_for_timeout(250)
        check('già occupato' in pg.inner_text('body'), f'{tag}: form warns 1st into non-1st pocket')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
