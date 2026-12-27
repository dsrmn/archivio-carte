import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':850},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio')
        ev("""(()=>{ db.cards=[]; db.sales=[]; db.storages=[normStore({name:'Raccoglitore', type:'binder', pages:2, perPage:9}), normStore({name:'Scatola', type:'box', capacity:50})];
          const B=db.storages[0].id, X=db.storages[1].id;
          const k={game:'ygo', name:'Blackwing - Kalut the Moon Shadow', set:'Raging Battle', rarity:'Common', lang:'EN', cond:'NM'};
          db.cards.push(normCard({...k, qty:10, buy:0.2, buyDate:'2026-10-01', loc:{s:B,p:1,sl:1}}), normCard({...k, qty:12, buy:0.3, buyDate:'2026-11-01', loc:{s:B,p:1,sl:1}}),
            normCard({...k, cond:'EX', qty:8, buy:0.1, buyDate:'2026-11-05', loc:{s:B,p:1,sl:1}}),
            normCard({game:'ygo', name:'Dark Magician', set:'LOB', rarity:'Ultra Rare', qty:1, loc:{s:B,p:1,sl:2}}), normCard({game:'ygo', name:'Ash Blossom', set:'MACR', rarity:'Secret Rare', qty:1, loc:{s:B,p:1,sl:2}}),
            normCard({...k, qty:4, buy:0.25, buyDate:'2026-12-01'}), normCard({game:'ygo', name:'Pot of Greed', set:'LOB', rarity:'Rare', qty:2, loc:{s:X,p:null,sl:3}}), normCard({game:'ygo', name:'Pot of Greed', set:'LOB', rarity:'Rare', qty:1, buy:1, loc:{s:X,p:null,sl:3}}));
          ui.group=false; save(); window._B=B; window._X=X; })()""")
        c = ev("conflicts().map(x=>x.list.map(c=>c.name).sort().join('+'))")
        check(c == ['Ash Blossom+Dark Magician'], f'{tag}: only different cards conflict {c}')
        ev("ui.view='home'; render()")
        check('1 tasca con più carte diverse' in pg.inner_text('#view'), f'{tag}: home shows 1 real conflict')
        # binder slot shows total and opens group
        ev("ui.view='store'; ui.store.id=_B; ui.store.page=1; render()"); pg.wait_for_timeout(150)
        s1 = pg.query_selector('.slot.full[data-act=grp]')
        check(s1 is not None and '×30' in s1.inner_text() and 'conflitto' not in s1.inner_text(), f'{tag}: Kalut pocket shows ×30, no conflict badge')
        s2 = pg.query_selector_all('.slot.full')[1].inner_text()
        check('+1 in conflitto' in s2, f'{tag}: real conflict still flagged')
        s1.click(); pg.wait_for_timeout(150)
        check('Blackwing - Kalut' in pg.inner_text('.mwrap h2') and len(pg.query_selector_all('.mwrap .srow:not(.hrow)')) == 4, f'{tag}: pocket opens all Kalut versions')
        ev("while(modals.length) closeModal()")
        # box row
        ev("ui.store.id=_X; render()"); pg.wait_for_timeout(150)
        t = pg.inner_text('#view')
        check('2 versioni' in t and '×3' in t and 'conflitto' not in t, f'{tag}: box row merges same card')
        # first free slot suggests twin pocket
        ev("formCard(null, {game:'ygo', set:'Raging Battle', rarity:'Common'})"); pg.wait_for_timeout(150)
        pg.fill('#f_name', 'Blackwing - Kalut the Moon Shadow'); ev("$('#f_store').value=''"); pg.click('[data-act=fFree]'); pg.wait_for_timeout(100)
        check(pg.input_value('#f_store') == ev("_B") and pg.input_value('#f_page') == '1' and pg.input_value('#f_slot') == '3', f'{tag}: Kalut pocket full, first free = nearest empty pocket')
        pg.fill('#f_qty', '2') if pg.query_selector('#f_qty') else None
        pg.click('[data-act=fSave]'); pg.wait_for_timeout(250)
        check('già occupato' not in (pg.inner_text('body')) and ev("db.cards.filter(c=>c.name.startsWith('Blackwing') && c.loc.sl===3 && c.loc.p===1).length") == 1, f'{tag}: saved next to the others without warning')
        ev("while(modals.length) closeModal()")
        # fixConf moves only the other card
        ev("ui.view='org'; render()"); pg.wait_for_timeout(150)
        pg.click('[data-act=fixConf]'); pg.wait_for_timeout(150)
        check(ev("conflicts().length") == 0 and ev("db.cards.filter(c=>c.name.startsWith('Blackwing') && c.loc.p===1 && c.loc.sl===1).length") == 3, f'{tag}: resolve keeps Kalut together')
        # Riordina keeps copies together
        ev("db.cards.forEach(c=>c.loc={s:null,p:null,sl:null}); ui.org.targets=[_B]; ui.org.coll=true; ui.org.sale=true; ui.org.unplaced=true; ui.plan=computePlan('full'); applyPlan()")
        per = ev("(()=>{ const m={}; db.cards.filter(c=>c.name.startsWith('Blackwing')).forEach(c=>{ const k=c.loc.p+':'+c.loc.sl; m[k]=(m[k]||0)+c.qty; }); return m; })()")
        idx = sorted((int(k.split(':')[0])-1)*9+int(k.split(':')[1]) for k in per)
        pots = ev("[...new Set(db.cards.filter(c=>c.name==='Pot of Greed').map(c=>c.loc.p+':'+c.loc.sl))]")
        check('null:null' not in per and max(per.values()) <= 3 and sum(per.values()) == ev("db.cards.filter(c=>c.name.startsWith('Blackwing')).reduce((t,c)=>t+c.qty,0)") and idx == list(range(idx[0], idx[0]+len(idx))), f'{tag}: Riordina: Kalut max 3 per pocket, in a row ({per})')
        check(len(pots) == 1 and ev("conflicts().length") == 0 and ev("overfull().length") == 0, f'{tag}: Riordina: other cards one pocket, no conflicts or overfull')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
