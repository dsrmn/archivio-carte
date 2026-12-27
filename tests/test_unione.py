import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
from cloudmock import Cloud
# Unione delle modifiche fatte su due dispositivi, copie automatiche, Annulla, salvataggio leggero
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cloud = Cloud()
def router(r):
    if r.request.url.startswith('file:'): return r.continue_()
    if cloud.handle(r) is None:
        try: r.abort()
        except Exception: pass
MK = '''(() => { window.C = (id, o={}) => ({id, game:'ygo', name:'Carta '+id, set:'Set', code:'', rarity:'Rare', lang:'EN', cond:'NM', qty:1, status:'coll', loc:{}, added:1, updated:1, ...o});
window.S = (id, cardId, qty, o={}) => ({id, cardId, date:'2026-12-01', qty, unit:5, platform:'Cardmarket', created:1, snap:{name:'Carta '+cardId, game:'ygo', set:'Set', rarity:'Rare', lang:'EN', cond:'NM'}, ...o});
window.D = (cards, o={}) => normDb({cards, ...o}); window.M = (b,l,r) => { const m = mergeDb(b,l,r); m.g = id => m.db.cards.find(c => c.id === id); m.av = m.db.cards.reduce((t,c) => t+(placeable(c)?c.qty:0),0); return m; }; })()'''
with sync_playwright() as p:
    b = p.chromium.launch()
    def device(vp):
        ctx = b.new_context(viewport=vp, is_mobile=vp['width']<500, has_touch=vp['width']<500, accept_downloads=True)
        ctx.route('**/*', router); return ctx
    def page(ctx):
        pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); return pg
    ctx = device({'width':1280,'height':850}); g = page(ctx); g.evaluate(MK); E = g.evaluate
    # ---- regole di unione
    check(E("(()=>{const m=M(D([C('a',{qty:5})]),D([C('a',{qty:4,updated:2})],{sales:[S('s1','a',1)]}),D([C('a',{qty:4,updated:3})],{sales:[S('s2','a',1)]}));return m.g('a').qty===3&&m.db.sales.length===2&&m.check.length===1})()"), 'due vendite della stessa carta: 5 -1 -1 = 3, con avviso')
    check(E("(()=>{const m=M(D([C('a',{qty:2})]),D([C('a',{qty:1,updated:2})]),D([C('a',{qty:1,updated:3})]));return m.g('a').status==='sold'&&!m.g('a').loc.s})()"), 'ultime due copie vendute una per parte: carta esaurita')
    check(E("(()=>{const m=M(D([C('a',{qty:1})]),D([C('a',{status:'sold',updated:2})]),D([C('a',{status:'sold',updated:3})]));return m.g('a').status==='sold'&&/in più/.test(m.check[0].text)})()"), 'la stessa unica copia venduta due volte: avviso')
    check(E("(()=>{const m=M(D([C('a',{qty:3,notes:'x'})]),D([C('a',{qty:2,updated:2})]),D([C('a',{qty:3,notes:'nuova',sell:9,updated:5})]));const a=m.g('a');return a.qty===2&&a.notes==='nuova'&&a.sell===9&&!m.check.length})()"), 'campi diversi: si tengono tutti e due i cambiamenti')
    check(E("(()=>{const m=M(D([C('a',{sell:1})]),D([C('a',{sell:2,updated:9})]),D([C('a',{sell:3,updated:5})]));return m.g('a').sell===2})()"), 'stesso campo: vale il più recente')
    check(E("(()=>{const m=M(D([C('a'),C('b')]),D([C('b')]),D([C('a'),C('b'),C('c')]));return !m.g('a')&&m.g('c')&&m.db.cards.length===2})()"), 'eliminata qui, aggiunta di là')
    check(E("(()=>{const m=M(D([C('a',{qty:1})]),D([]),D([C('a',{qty:3,updated:5})]));return m.g('a').qty===2&&m.check.length===1})()"), 'eliminata qui ma con 2 copie aggiunte di là: restano le 2 nuove')
    check(E("(()=>{const m=M(D([C('a',{qty:1}),C('b',{name:'Carta a',qty:2})]),D([C('a',{qty:3,updated:4})]),D([C('a'),C('b',{name:'Carta a',qty:1,updated:5})],{sales:[S('s','b',1)]}));return m.g('a').qty===2&&!m.g('b')&&!m.check.length})()"), 'voci unite qui, una copia venduta di là: il totale torna')
    check(E("(()=>{const b=D([C('a',{qty:1})],{sales:[S('s','a',1)]}),x=D([C('a',{qty:2,updated:3})]);const m=M(b,x,D([C('a',{qty:2,updated:4})]));return m.g('a').qty===2&&!m.db.sales.length})()"), 'stessa vendita annullata da tutti e due: la copia torna una volta sola')
    check(E("(()=>{const m=M(D([C('a',{status:'wish'})]),D([C('a',{status:'coll',updated:3})]),D([C('a',{status:'wish',notes:'cerco',updated:4})]));return m.g('a').status==='coll'&&m.g('a').notes==='cerco'})()"), 'carta cercata e trovata su un dispositivo')
    check(E("(()=>{const st={id:'k',name:'Album',type:'binder',pages:2,perPage:9};const m=M(D([C('a')],{storages:[st]}),D([C('a')]),D([C('a',{loc:{s:'k',p:1,sl:1},updated:4})],{storages:[st]}));return m.db.storages.length===1&&m.g('a').loc.s==='k'})()"), 'album eliminato qui ma usato di là: resta')
    check(E("(()=>{const st={id:'k',name:'Album',type:'binder',pages:2,perPage:9};const m=M(D([C('a',{loc:{s:'k',p:1,sl:1}})],{storages:[st]}),D([C('a',{updated:3})]),D([C('a',{loc:{s:'k',p:1,sl:1},notes:'n',updated:4})],{storages:[st]}));return !m.db.storages.length&&!m.g('a').loc.s&&m.g('a').notes==='n'})()"), 'album eliminato: le carte restano senza posto')
    check(E("(()=>{const o={id:'o1',code:'1',platform:'Cardmarket',date:'2026-12-01',status:'da_spedire'};const m=M(D([],{sales:[S('s','x',1,{order:'o1'})],orders:[o]}),D([]),D([],{sales:[S('s','x',1,{order:'o1'}),S('t','y',1,{order:'o1'})],orders:[{...o,status:'spedito'}]}));return m.db.orders.length===1&&m.db.sales.length===1&&m.db.sales[0].order==='o1'})()"), 'ordine tolto qui ma con una vendita nuova di là: resta')
    check(E("(()=>{const P=(n,x)=>({id:n,name:n,pct:x,fix:0,ship:0}),s=(...p)=>({sale:{platforms:p,def:'A',margin:0}});const m=M(D([],{settings:s(P('A',5))}),D([],{settings:s(P('A',6))}),D([],{settings:s(P('A',5),P('B',3))}));const q=m.db.settings.sale.platforms;return q.length===2&&q[0].pct===6})()"), 'piattaforme: commissione cambiata qui e piattaforma nuova di là')
    # simulazione: operazioni a caso sui due lati, i conti devono sempre tornare
    r = E('''(() => { let bad = [], seed = 7; let tick = 100; const R = n => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) % n; };
      const tot = d => d.cards.reduce((t,c) => t + (placeable(c) ? c.qty : 0), 0), clone = d => normDb(JSON.parse(JSON.stringify(d)));
      const ops = (d, tag) => { const mv = {add:0, sold:0}; for(let i = 0; i < 1 + R(5); i++){ const live = d.cards.filter(placeable), c = live[R(live.length)]; if(!c) continue; c.updated = tick++;
        switch(R(7)){ case 0: case 1: { const q = 1 + R(c.qty); d.sales.push(normSale(S(tag+i+R(1e6), c.id, q))); mv.sold += q; if(q >= c.qty){ c.status='sold'; c.loc={s:null,p:null,sl:null}; } else c.qty -= q; break; }
          case 2: { const q = 1 + R(3); c.qty += q; mv.add += q; break; } case 3: c.notes = tag + R(99); break; case 4: { const q = 1 + R(4); d.cards.push(normCard(C(tag+'n'+i+R(1e6), {qty:q, updated:20}))); mv.add += q; break; }
          case 5: if(c.qty > 1){ d.cards.push(normCard({...c, id:tag+'s'+R(1e6), qty:1})); c.qty--; } break; case 6: c.sell = R(50); break; } } return mv; };
      for(let t = 0; t < 1500; t++){ const n = 1 + R(5), B = D(Array.from({length:n}, (_, i) => C('c'+i, {name:'N'+R(2), qty:1+R(5)}))), L = clone(B), Q = clone(B), a = ops(L,'l'), z = ops(Q,'r'); const m = M(B, L, Q), exp = tot(B) + a.add + z.add - a.sold - z.sold;
        const over = m.check.some(x => /in più/.test(x.text)); if(m.db.sales.length !== L.sales.length + Q.sales.length) bad.push('vendite'); else if(!over && m.av !== exp) bad.push([t, m.av, exp]); else if(over && m.av < exp) bad.push(['over', t, m.av, exp]);
        const m2 = M(B, Q, L); if(m2.av !== m.av) bad.push(['simm', t, m.av, m2.av]); }
      return bad.slice(0, 5).concat(bad.length > 5 ? [bad.length] : []); })()''')
    check(r == [], f'1500 simulazioni: copie e vendite tornano sempre {r}')
    # ---- due dispositivi veri
    def login(pg):
        pg.evaluate("go('data')"); pg.click('[data-act=sbLoginOpen] >> nth=0'); pg.fill('#sb_email','x@y.it'); pg.fill('#sb_pw','good'); pg.click('#sb_go'); pg.wait_for_timeout(300)
        if pg.is_visible('.mwrap button:has-text("Caricalo in questo account")'): pg.click('.mwrap button:has-text("Caricalo in questo account")')
        pg.wait_for_function("sync.status==='ok' && !sync.dirty", timeout=10000)
    idle = "sync.status==='ok' && !sync.dirty && !sync.busy"
    A = g; A.click('#tabs button[data-v=home]'); A.click('text=Carica dati di esempio'); login(A)
    ctxB = device({'width':390,'height':844}); B = page(ctxB); login(B)
    check(B.evaluate('db.cards.length') == 17, 'B: archivio scaricato')
    B.evaluate("db.cards[0].qty = 5; db.cards[0].updated = Date.now(); save()"); B.wait_for_function(idle, timeout=10000)
    A.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); A.wait_for_function("db.cards[0].qty===5 && "+idle, timeout=10000)
    cloud.fail = True
    B.evaluate("window.keep = db.cards[0]; formCard(db.cards[5]); db.cards[0].qty -= 1; db.cards[0].updated = Date.now(); db.cards[2].notes='dal telefono'; db.cards[2].updated = Date.now(); save()"); B.wait_for_function("sync.status==='error'", timeout=10000)
    cloud.fail = False
    A.evaluate("db.cards[0].qty -= 2; db.cards[0].updated = Date.now(); db.cards[3].notes='dal pc'; db.cards[3].updated = Date.now(); save()"); A.wait_for_function(idle, timeout=10000)
    B.evaluate("syncPush(); 0"); B.wait_for_function("db.cards.find(c=>c.notes==='dal pc') && "+idle, timeout=10000)
    check(B.evaluate("db.cards[0].qty") == 2 and cloud.row['data']['cards'][0]['qty'] == 2, 'conflitto vero: 5 -1 -2 = 2, anche nel cloud')
    check(any(c['notes'] == 'dal telefono' for c in cloud.row['data']['cards']) and any(c['notes'] == 'dal pc' for c in cloud.row['data']['cards']), 'le note di tutti e due i dispositivi ci sono')
    check(B.evaluate("modals.length") == 1 and B.evaluate("db.cards.includes(keep)"), 'la finestra aperta resta aperta e lavora sulla stessa carta')
    check('unito le modifiche' in B.inner_text('#toast'), 'messaggio chiaro invece della domanda')
    B.evaluate("closeAll(); go('home')")
    check('ricontrollare' in B.inner_text('#view'), 'la Home segnala la voce cambiata da tutte e due le parti')
    B.click('[data-act=checkView]'); check('erano 5' in B.inner_text('.mwrap'), 'elenco delle voci da ricontrollare'); B.screenshot(path=SHOTS+'/unione_controllo.png')
    B.click('[data-act=checkDone]'); check('ricontrollare' not in B.inner_text('#view'), 'avviso tolto')
    # risposta persa: il cloud ha ricevuto, l'app non lo sa; la vendita non conta due volte
    for light in (False, True):
        cloud.light = light; B.evaluate("LIGHT=null; db.cards[1].qty = 6; save()"); B.wait_for_function(idle, timeout=10000)
        cloud.lose = True; B.evaluate("db.cards[1].qty = 5; db.cards[1].updated = Date.now(); save()"); B.wait_for_function("sync.status==='offline' || sync.status==='error'" if not light else idle, timeout=10000)
        cloud.lose = False; v = cloud.row['version']
        check(cloud.row['data']['cards'][1]['qty'] == 5, f'risposta persa (leggero={light}): il cloud aveva salvato')
        B.wait_for_function('!NAV.busy && NAV.d === navDepth()'); B.reload(); B.evaluate("db.cards[1].qty -= 1; db.cards[1].updated = Date.now(); save()")
        B.wait_for_function(idle+" && sync.version > "+str(v), timeout=10000)
        check(B.evaluate("db.cards[1].qty") == 4 and cloud.row['data']['cards'][1]['qty'] == 4, f'dopo la riapertura i conti tornano (leggero={light})')
    # salvataggio leggero
    cloud.light = True; B.evaluate("LIGHT=null; 0"); cloud.lights = cloud.patches = cloud.bytes = 0
    B.evaluate("db.cards[4].notes='leggero'; db.cards.push(normCard({game:'pkm',name:'Nuova',qty:2})); db.cards.splice(6,1); save()"); B.wait_for_function(idle, timeout=10000)
    full = len(json.dumps(cloud.row['data']))
    check(cloud.lights == 1 and cloud.patches == 0 and cloud.bytes < full / 3, f'salvataggio leggero: {cloud.bytes} byte invece di {full}')
    check(sorted(json.dumps(c, sort_keys=True) for c in cloud.row['data']['cards']) == sorted(json.dumps(c, sort_keys=True) for c in B.evaluate("db.cards")), 'il cloud è identico al dispositivo')
    A.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); A.wait_for_function("db.cards.some(c=>c.name==='Nuova')", timeout=10000)
    check(True, 'l\'altro dispositivo riceve il salvataggio leggero')
    # leggero in conflitto
    A.evaluate("db.cards[7].notes='A7'; save()"); A.wait_for_function(idle, timeout=10000)
    B.evaluate("db.cards[8].notes='B8'; save()"); B.wait_for_function("db.cards.some(c=>c.notes==='A7') && "+idle, timeout=10000)
    check(B.evaluate("db.cards.some(c=>c.notes==='B8')") and any(c['notes']=='B8' for c in cloud.row['data']['cards']), 'conflitto con salvataggio leggero: unito')
    cloud.light = False
    # senza versione di partenza: si sceglie, e “Unisci” tiene tutto
    A.evaluate("db.cards[9].notes='A9'; db.cards[9].updated=Date.now()+5; save()"); A.wait_for_function(idle, timeout=10000)
    cloud.fail = True; B.evaluate("db.cards.push(normCard({game:'op',name:'Solo telefono',qty:1})); save()"); B.wait_for_function("sync.status==='error'", timeout=10000)
    cloud.fail = False; B.evaluate("baseClear(); SENT=null; sync.sentTok=''; syncPush(); 0"); B.wait_for_selector('[data-c="3"]')
    B.click('[data-c="3"]'); B.wait_for_function("db.cards.some(c=>c.notes==='A9') && db.cards.some(c=>c.name==='Solo telefono') && "+idle, timeout=10000)
    check(len({c['id'] for c in cloud.row['data']['cards']}) == len(cloud.row['data']['cards']), 'unione senza partenza: niente doppioni')
    # ---- due schede dello stesso browser
    A2 = ctx.new_page(); A2.set_default_timeout(8000); A2.on('pageerror', lambda e: errs.append(str(e))); A2.goto(APP); A2.wait_for_function(idle, timeout=10000)
    A.evaluate("document.dispatchEvent(new Event('visibilitychange'))"); A.wait_for_function("db.cards.some(c=>c.name==='Solo telefono') && "+idle, timeout=10000)
    A2.evaluate("db.cards[0].notes='scheda due'; save()"); A2.wait_for_function(idle, timeout=10000)
    A.wait_for_function("db.cards[0].notes==='scheda due' && sync.version==="+str(cloud.row['version']), timeout=10000)
    check(True, 'la seconda scheda aggiorna la prima'); A2.close()
    # ---- copie automatiche
    check(A.evaluate("localStorage.getItem(KEY).length") < A.evaluate("JSON.stringify(db).length") and A.evaluate("JSON.stringify(normDb(JSON.parse(localStorage.getItem(KEY))).cards) === JSON.stringify(db.cards)"), 'salvataggio locale più piccolo e identico')
    A.evaluate("SNAP.day=''; snapDaily()"); A.wait_for_function("snapList().then(l=>l.some(x=>x.day===today()))")
    A.evaluate("go('data')"); A.wait_for_selector('#snapBox .snap')
    n0 = A.evaluate('db.cards.length'); A.evaluate("snapTake('Prova')"); A.wait_for_function("snapList().then(l=>l.length>=1)")
    A.click('[data-act=wipe]'); A.click('[data-r="1"]'); A.wait_for_function('db.cards.length===0')
    A.wait_for_timeout(500); A.evaluate("go('data')"); A.wait_for_selector('.snap:has-text("Prima di cancellare")'); A.screenshot(path=SHOTS+'/copie.png')
    A.click('.snap:has-text("Prima di cancellare") [data-act=snapBack]'); A.wait_for_selector('.mwrap:has-text("Nella copia")'); check('nella copia' in A.inner_text('.mwrap').lower(), 'confronto prima di ripristinare'); A.screenshot(path=SHOTS+'/copie_conferma.png'); A.click('[data-r="1"]')
    A.wait_for_function(f'db.cards.length==={n0}'); check(True, 'cancellato tutto e ripristinato'); A.wait_for_function(idle, timeout=10000)
    check(len(cloud.row['data']['cards']) == n0, 'ripristino anche nel cloud')
    with A.expect_download() as dl: A.evaluate("go('data')"); A.wait_for_selector('#snapBox .snap'); A.click('[data-act=snapGet] >> nth=0')
    check(dl.value.suggested_filename.startswith('dsr-archive-copia-'), 'copia scaricabile')
    A.evaluate("(async()=>{ for(let i=0;i<14;i++) await snapTake('', JSON.stringify({...db, cards: db.cards.slice(i)}), '2026-01-'+(10+i)); for(let i=0;i<12;i++) await snapTake('evento '+i, JSON.stringify({...db, cards: db.cards.slice(i%9)})); })()")
    l = A.evaluate("snapList()"); check(len([x for x in l if x['day']]) == 10 and len([x for x in l if not x['day']]) == 8, 'restano le ultime 10 giornaliere e 8 di sicurezza')
    # ---- Annulla
    A.evaluate("go('home')"); n = A.evaluate('db.cards.length'); before = A.evaluate('JSON.stringify(db.cards)')
    A.evaluate("db.cards.splice(0,3); save(); render(); toastU('Eliminate')"); check(A.evaluate('db.cards.length') == n-3, 'eliminate 3')
    A.click('#toast .tact'); check(A.evaluate('JSON.stringify(db.cards)') == before, 'Annulla riporta tutto com\'era')
    A.evaluate("db.cards.splice(0,1); save(); toastU('uno'); db.cards[0].notes='dopo'; save()"); check(A.query_selector('#toast .tact') is None and A.evaluate('undoLast(UNDO.n - 1)') is False and A.evaluate('db.cards.length') == n-1, 'Annulla vale solo per l\'ultima modifica')
    # uscita: le copie dell'account spariscono dal dispositivo
    A.wait_for_function(idle, timeout=10000); A.evaluate("go('data')"); A.click('[data-act=sbLogout]'); A.click('.mwrap button:has-text("togli i dati")'); A.wait_for_function('db.cards.length===0'); A.wait_for_timeout(300)
    check(A.evaluate("idbRun(['snaps'],'readonly',t=>t.objectStore('snaps').getAll())") == [], 'uscendo e togliendo i dati spariscono anche le copie')
    print('errors', errs); print('FAILS', len(fails), fails)
    b.close()
