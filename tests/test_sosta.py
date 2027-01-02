import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
from cloudmock import Cloud
# Vendite in sosta: arrivano dai siti, entrano in archivio solo con la conferma
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def voce(**k): return {'nome':'Gigaplant','espansione':'Crimson Crisis','qta':1,'prezzo':7,'ct':11,'ctp':900,'cond':'NM','lingua':'EN','prima':False,'speciale':False, **k}
def riga(i, sito, voci, **k): return {'id':i,'sito':sito,'ext':k.pop('ext', i),'data':'2026-12-20','stato':'attesa','dati':{'codice':'C'+i,'acquirente':'luca','stato':'da_spedire','spedizione':1.5,'commissione':0.6,'voci':voci, **k}}
def J(r, code, body): return r.fulfill(status=code, content_type='application/json', body=json.dumps(body))
def run(p, b, tag, vp):
    cloud = Cloud(); S = {'rows': [], 'new': [], 'ct': [], 'gone': [], 'failpatch': False}
    def router(r):
        u = r.request.url; m = r.request.method
        if u.startswith('file:'): return r.continue_()
        if '/functions/v1/ct-archivio' in u:
            S['ct'].append(json.loads(r.request.post_data)); n = S['new']; S['rows'] += n; S['new'] = []
            return J(r, 200, {'ok':True,'added':len(n),'changes':0,'items':[],'annullati':S['gone'],'summary':''})
        if '/functions/v1/email-vendite' in u: S['mail'] = json.loads(r.request.post_data); return J(r, 200, {'ok':True,'programma':'const X = "<b>";'})
        if '/rest/v1/vendite_sosta' in u:
            q = parse_qs(urlparse(u).query)
            if m == 'GET': return J(r, 200, [x for x in S['rows'] if x['stato'] == 'attesa'])
            if S['failpatch']: return J(r, 503, {})
            b_ = json.loads(r.request.post_data); [x.update(b_) for x in S['rows'] if x['id'] == q['id'][0][3:]]; return J(r, 200, [])
        if '/rest/v1/share_links' in u or '/rest/v1/vetrina_requests' in u: return J(r, 200, [])
        if '/auth/v1/token' in u or '/rest/v1/archivio' in u: return cloud.handle(r)
        r.abort()
    c = b.new_context(viewport=vp, service_workers='block'); c.route('**/*', router); g = c.new_page(); g.set_default_timeout(8000); g.on('pageerror', lambda e: errs.append(str(e)))
    g.goto(APP); ev = g.evaluate; st = lambda i: next(x['stato'] for x in S['rows'] if x['id'] == i)
    ev('''(()=>{ const C=o=>normCard({game:'ygo',name:'Gigaplant',set:'Crimson Crisis',rarity:'Rare',ct:11,cond:'NM',lang:'EN',status:'coll',...o});
      db.cards=[C({id:'a',qty:1,buy:2,buyDate:'2026-01-01'}), C({id:'b',qty:3,buy:3,buyDate:'2026-02-01'}), C({id:'fr',qty:1,lang:'FR',buy:1}), C({id:'z',name:'Goyo Guardian',set:'Promo',ct:22,qty:2,buy:5,sell:9})]; save(); render() })()''')
    S['new'] = [riga('1','CardTrader',[voce(qta=2)]), riga('2','Vinted',[{'nome':'Lotto carte Yu-Gi-Oh','qta':1,'prezzo':12}]), riga('3','CardTrader',[voce(lingua='DE')])]
    ev("sbLoginForm()"); g.fill('#sb_email','x@y.it'); g.fill('#sb_pw','good'); g.click('#sb_go')
    g.click('.mwrap button:has-text("Caricalo in questo account")')
    g.wait_for_function("SO.loaded && SO.rows.length===3 && !modals.length")
    qty = lambda: ev("db.cards.filter(placeable).reduce((t,c)=>t+c.qty,0)")
    check(S['ct'] and S['ct'][0] == {'action':'vendite','dry':False}, f'{tag}: orders read at start'); check(ev('db.sales.length')==0 and qty()==7, f'{tag}: nothing registered without confirmation')
    ev("go('home')"); check('3 vendite da confermare' in g.inner_text('#view'), f'{tag}: home alert'); g.click('[data-act=goSosta]')
    t = g.inner_text('#view'); check('carte trovate' in t and '1 carta da scegliere' in t, f'{tag}: list says what is matched')
    g.screenshot(path=f'{SHOTS}/sosta_lista_{tag}.png', full_page=True)
    # abbinata da sola, divisa su due voci
    g.click('.srow[data-id="1"] button'); g.wait_for_selector('#so_ok')
    check(ev("topModal()._so.lines.map(l=>l.id+l.q).join()")=='a1,b1' and g.is_enabled('#so_ok'), f'{tag}: oldest copies first, split')
    g.wait_for_timeout(500); g.screenshot(path=f'{SHOTS}/sosta_conferma_{tag}.png'); g.click('[data-act=soOk]'); g.wait_for_function("!modals.length"); g.wait_for_timeout(150)
    o = ev("db.orders[0]"); s = ev("db.sales")
    check(len(s)==2 and [x['cost'] for x in s]==[2,3] and [x['fee'] for x in s]==[0.6,0] and s[0]['shipIn']==1.5 and o['ext']=='1' and o['status']=='da_spedire' and o['buyer']=='luca' and qty()==5, f'{tag}: confirmed into order and sales')
    check(st('1')=='confermata', f'{tag}: marked confirmed')
    g.click('#toast .tact'); g.wait_for_function("SO.rows.length===3"); check(ev('db.sales.length')==0 and qty()==7 and st('1')=='attesa', f'{tag}: undo puts it back')
    # conferma salvata qui ma non segnata sul server: non si registra due volte
    S['failpatch']=True; g.click('.srow[data-id="1"] button'); g.click('[data-act=soOk]'); g.wait_for_timeout(200); S['failpatch']=False
    ev("soLoad()"); g.wait_for_timeout(300); check(ev('SO.rows.length')==2 and st('1')=='confermata' and ev('db.sales.length')==2, f'{tag}: lost mark recovered, no double sale')
    # lingua diversa: non indovina, scelta a mano
    g.click('.srow[data-id="3"] button'); check(g.is_disabled('#so_ok') and 'condizione, lingua o edizione diverse' in g.inner_text('#so_l'), f'{tag}: other language not guessed')
    g.click('[data-act=soPick]'); g.fill('#unq','giga'); g.click('#unlist [data-act=sellPick][data-id=fr]'); check(g.is_enabled('#so_ok'), f'{tag}: card picked by hand')
    g.fill('[data-k=q]','2'); check(g.is_disabled('#so_ok') and 'ne hai solo 1' in g.inner_text('#so_sum'), f'{tag}: not more than owned'); g.fill('[data-k=q]','1')
    g.click('[data-act=soOk]'); g.wait_for_function("!modals.length"); check(ev("db.cards.find(c=>c.id==='fr').status")=='sold', f'{tag}: chosen card sold')
    # lotto Vinted: più carte al posto di una voce
    g.click('.srow[data-id="2"] button'); g.click('[data-act=soPick]'); g.click('#unlist [data-act=sellPick][data-id=z] >> nth=0'); g.click('[data-act=soAdd]'); g.click('#unlist [data-act=sellPick][data-id=b] >> nth=0')
    g.fill('[data-sol="0"][data-k=unit]','8'); g.fill('[data-sol="1"][data-k=unit]','3,5'); check('il sito dice' in g.inner_text('#so_sum'), f'{tag}: different total shown'); g.fill('[data-sol="1"][data-k=unit]','4'); check('il sito dice' not in g.inner_text('#so_sum'), f'{tag}: total matches')
    g.click('[data-act=soOk]'); g.wait_for_function("!modals.length"); check(ev("db.sales.filter(x=>x.platform==='Vinted').length")==2, f'{tag}: lot split on two cards')
    # già scritta a mano: agganciata, non doppia; poi scarto
    ev("db.sales.push(normSale({cardId:'z',date:'2026-12-19',qty:1,unit:9,platform:'CardTrader',cost:5,snap:snapOf(db.cards.find(c=>c.id==='z'))})); save()")
    S['new'] = [riga('4','CardTrader',[voce(nome='Goyo Guardian',ct=22,ctp=901,prezzo=9)]), riga('5','Cardmarket',[voce(ct=None,ctp=None)])]
    n, q0 = ev('db.sales.length'), qty(); g.click('[data-act=soPull]'); g.wait_for_function("SO.rows.length===2")
    g.click('.srow[data-id="4"] button'); check('Già registrata a mano' in g.inner_text('#so_l'), f'{tag}: hand-made sale recognised'); g.click('[data-act=soOk]'); g.wait_for_function("!modals.length")
    check(ev('db.sales.length')==n and qty()==q0 and ev("db.orders.some(o=>o.ext==='4')"), f'{tag}: linked, not duplicated')
    g.click('.srow[data-id="5"] button'); check(ev("topModal()._so.lines[0].id")=='b' and not g.locator('#so_ship').count(), f'{tag}: Cardmarket matched by name and set, no shipping')
    g.click('[data-act=soDrop]'); g.click('[data-r="1"]'); g.wait_for_function("!modals.length"); check(st('5')=='scartata' and ev('db.sales.length')==n and 'Nessuna vendita da confermare' in g.inner_text('#view'), f'{tag}: discarded, archive untouched')
    # annullata dopo la conferma: solo avviso
    S['gone']=['4']; g.click('[data-act=soPull]'); g.wait_for_selector('text=Ordine annullato su CardTrader'); check(ev('db.sales.length')==n, f'{tag}: cancelled later, only reported')
    # titolo Vinted
    ev('''(()=>{ const C=o=>normCard({game:'ygo',name:'Pyramid Turtle',set:'Pharaonic Guardian',rarity:'Rare',lang:'EN',cond:'EX',qty:2,status:'coll',...o});
      db.cards.push(C({id:'p1'}), C({id:'p2',edition:'1st'}), C({id:'p3',set:'Battles of Legend: Glorious Gallery',rarity:'Ultra Rare',cond:'NM',edition:'1st'}), C({id:'t',name:'Turtle'})); save(); })()''')
    G = lambda s: ev("t=>soGuess(t).xs.map(c=>c.id).join()", s)
    check(G('Pyramid Turtle Ultra Rare BLGG 1st Edition')=='p3' and G('Pyramid Turtle Rare 1st')=='p2' and G('Pyramid Turtle Rare Unlimited')=='p1', f'{tag}: card found from title')
    check(G('Pyramid Turtle')=='' and G('Pyramid Turtle Secret Rare')=='' and G('Lotto carte')=='' and ev("soGuess('Pyramid Turtle').name")=='Pyramid Turtle', f'{tag}: unclear title not guessed')
    S['new'] = [riga('6','Vinted',[{'nome':'Pyramid Turtle Ultra Rare BLGG 1st Edition','titolo':True,'qta':1,'prezzo':2}]), riga('7','Vinted',[{'nome':'Pyramid Turtle','titolo':True,'qta':1,'prezzo':1}])]
    g.click('[data-act=soPull]'); g.wait_for_function("SO.rows.length===2"); check('trovata dal titolo' in g.inner_text('#view'), f'{tag}: list flags guessed card')
    g.click('.srow[data-id="7"] button'); g.click('[data-act=soPick]'); check(g.input_value('#unq')=='Pyramid Turtle' and g.locator('#unlist [data-act=sellPick]').count()==3, f'{tag}: picker already filtered'); ev("closeAll()")
    ev("db.cards.push(normCard({...db.cards.find(c=>c.id==='p3'),id:'p4',qty:2,buy:1,buyDate:'2026-03-01'})); save()")
    g.click('.srow[data-id="6"] button'); check('controlla che sia questa' in g.inner_text('#so_l') and g.input_value('[data-k=q]')=='' and g.is_disabled('#so_ok') and 'quante copie' in g.inner_text('#so_sum'), f'{tag}: copies must be written, email does not say')
    g.fill('[data-k=q]','5'); check(g.is_disabled('#so_ok'), f'{tag}: more than owned in all entries'); g.fill('[data-k=q]','3'); check('0,67' in g.inner_text('#so_sum') and '2,00' in g.inner_text('#so_sum'), f'{tag}: total shared among copies')
    g.wait_for_timeout(400); g.screenshot(path=f'{SHOTS}/sosta_vinted_{tag}.png'); g.click('[data-act=soOk]'); g.wait_for_function("!modals.length")
    X = ev("db.sales.filter(x=>x.snap.set.startsWith('Battles'))"); check(sorted(x['qty'] for x in X)==[1,2] and ev("orderSum(db.orders.find(o=>o.ext==='6')).rev")==3.5, f'{tag}: three copies from two entries, total stays 2 euro plus shipping')
    check([ev("t=>soCopies(t)", t) for t in ('Turtle x3','3x Turtle','3 copie Turtle','Number 39 Utopia','Turtle')]==[3,3,3,'',''], f'{tag}: copies written in title')
    ev("go('data')"); g.click('[data-act=soMail]'); g.wait_for_selector('#so_prog'); check(g.input_value('#so_prog')=='const X = "<b>";' and S['mail']=={'action':'programma','nuova':False}, f'{tag}: Gmail program shown'); g.wait_for_timeout(300); g.screenshot(path=f'{SHOTS}/gmail_{tag}.png'); ev("closeAll()")
    check(ev("document.documentElement.scrollWidth<=innerWidth"), f'{tag}: no sideways scroll'); c.close()
with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp in (('pc',{'width':1280,'height':850}),('tel',{'width':390,'height':844})): run(p, b, tag, vp)
    b.close()
print('errors', errs); print('FAILS', len(fails)+len(errs), fails)
