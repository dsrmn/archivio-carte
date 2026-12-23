import os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
# Spostare le carte selezionate dentro un contenitore
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SEED='''(()=>{ db=emptyDb(); const C=(id,name,qty,o={})=>normCard({id,game:'ygo',name,set:'Set A',code:id,rarity:'Rare',lang:'IT',qty,added:1,updated:1,...o});
db.storages=[normStore({id:'b',name:'Album',type:'binder',pages:2,perPage:4,game:'ygo'}),normStore({id:'x',name:'Scatola',type:'box',capacity:300})];
db.cards=[C('a','Alfa',5),C('b1','Beta',1),C('g','Gamma',2),C('p','Pika',1,{game:'pkm'}),C('v','Venduta',1,{status:'sold'}),C('q','Qui',1,{loc:{s:'b',p:1,sl:1}}),C('a2','Alfa',2,{code:'a',loc:{s:'b',p:1,sl:2}})]; save(); ui.group=false; go('arch'); })()'''
INV='''()=>{const o={};db.cards.forEach(c=>{if(placeable(c)&&validLoc(c)){const k=c.loc.s+slotIndex(storeById(c.loc.s),c.loc);(o[k]=o[k]||[]).push(c)}});return Object.entries(o).every(([k,l])=>new Set(l.map(pocketKey)).size===1&&(k[0]!=='b'||l.reduce((t,c)=>t+c.qty,0)<=POCKET_MAX))}'''
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':390,'height':844})):
        c=b.new_context(viewport=vp,is_mobile=tag=='tel',has_touch=tag=='tel'); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.set_default_timeout(8000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate; ok=lambda a,m: check(a,f'{tag}: {m}')
        tot="db.cards.reduce((t,c)=>t+(placeable(c)?c.qty:0),0)"; at="(id)=>db.cards.filter(c=>c.name===id).map(c=>[c.loc.s,c.loc.p,c.loc.sl,c.qty])"
        ev(SEED); n=ev(tot); before=ev("JSON.stringify(db.cards)"); g.click('[data-act=selMode]')
        for i in ('a','b1','g','q'): g.click(f'.tile[data-id={i}]')
        g.wait_for_timeout(100); g.screenshot(path=f'{SHOTS}/barra_{tag}.png'); g.click('[data-act=moveOpen]'); t=g.inner_text('.mwrap'); ok('Album' in t and '8 copie in 5 tasche' in t and 'già' in t, f'anteprima')
        g.wait_for_timeout(500); g.screenshot(path=f'{SHOTS}/sposta_{tag}.png'); ok(ev("JSON.stringify(db.cards)")==before,'niente cambia prima di confermare')
        g.click('#mv_go'); g.wait_for_function('!modals.length'); ok(ev(tot)==n and ev(INV),'copie uguali e tasche in regola')
        ok(sorted(ev(at,'Alfa'))==[['b',1,2,1],['b',1,2,2],['b',1,3,3],['b',1,4,1]],f'carte uguali insieme, max 3 per tasca {ev(at,"Alfa")}'); ok(ev(at,'Qui')==[['b',1,1,1]],'chi era già lì non si muove'); ok(not ev('ui.selMode'),'selezione chiusa')
        g.click('#toast .tact'); ok(ev("JSON.stringify(db.cards)")==before,'Annulla')
        ev("ui.sel=new Set(['b1','p','v']);ui.selMode=true;rerenderArch();moveOpen()"); g.select_option('#mv_s','b'); g.fill('#mv_p','2'); t=g.inner_text('.mwrap'); ok('altro gioco' in t and '1 voce venduta' in t,'avvisi su gioco e vendute'); g.click('#mv_go'); ok(ev(at,'Beta')[0][:2]==['b',2] and ev(at,'Venduta')[0][0] is None,'dalla pagina scelta')
        ev(SEED); ev("db.cards.push(...Array.from({length:12},(_,i)=>normCard({id:'z'+i,game:'ygo',name:'Z'+i,set:'S',qty:1})));ui.sel=new Set(db.cards.map(c=>c.id));moveOpen()"); n=ev(tot); g.select_option('#mv_s','b'); ok('non ci stanno' in g.inner_text('.mwrap'),'avviso se non c\'è posto'); g.click('#mv_go'); ok(ev(tot)==n and ev(INV) and ev("occupancy('b').size")==8,'pieno: il resto non si perde')
        ev("ui.sel=new Set(db.cards.map(c=>c.id));moveOpen()"); g.select_option('#mv_s','x'); g.click('#mv_go'); ok(ev(tot)==n and ev(INV) and ev("db.cards.filter(placeable).every(c=>c.loc.s==='x')"),'da raccoglitore a scatola')
        r=ev('''()=>{let s=5,bad=0;const R=n=>(s=(s*48271)%2147483647)%n;for(let t=0;t<400;t++){db=emptyDb();db.storages=[normStore({id:'b',name:'B',type:'binder',pages:1+R(3),perPage:4}),normStore({id:'x',name:'X',type:'box',capacity:5+R(30)})];for(let i=0;i<3+R(25);i++)db.cards.push(normCard({game:'ygo',name:'N'+R(8),set:'S',lang:R(2)?'IT':'EN',qty:1+R(6)}));const T=()=>db.cards.reduce((a,c)=>a+c.qty,0),n=T();for(let k=0;k<4;k++){ui.sel=new Set(db.cards.filter(()=>R(2)).map(c=>c.id));if(!ui.sel.size)continue;moveOpen();const w=topModal();$('#mv_s',w).value=R(2)?'b':'x';$('#mv_p',w).value=1+R(3);moveGo(w);closeAll();if(T()!==n||!('''+INV+''')())bad++}}return bad}'''); ok(r==0,f'1600 spostamenti a caso: nessuna copia persa, nessuna tasca sbagliata ({r})'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails),fails)
