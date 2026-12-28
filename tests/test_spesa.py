"""Spesa su CardTrader (prezzo delle carte + 5%): riquadro in Home, finestra giorno per giorno, lettura al massimo una volta all'ora,
solo per il proprietario; carte spedite inserite in archivio con un tocco, una volta sola."""
import base64, json, os, re, urllib.parse
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def jwt(u): return 'x.'+base64.urlsafe_b64encode(json.dumps({'sub':u}).encode()).decode().rstrip('=')+'.y'
H={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*'}
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':360,'height':700})):
        tel=tag=='tel'; srv={'n':0,'mode':'ok'}
        c=b.new_context(viewport=vp,service_workers='block',is_mobile=tel,has_touch=tel,timezone_id='Europe/Rome'); c.route('http**',lambda r:r.abort())
        # orologio fermo a metà mese: "ieri" e il mese scorso restano prevedibili
        c.clock.install(time='2026-12-15T10:00:00+01:00')
        DAYS={'2026-12-15':{'e':5934,'n':10,'p':1},'2026-12-14':{'e':7056,'n':19,'p':2,'r':352},'2026-12-01':{'e':0,'n':0,'p':0,'s':1100},'2026-11-30':{'e':631,'n':1,'p':1},'2026-09-02':{'e':100000,'n':3,'p':1},'<img src=x onerror=alert(1)>':{'e':9},'2026-12-03':{'e':'<b>','n':-4}}
        SHIPS=[{'i':77,'d':'2026-12-14','sent':'2026-12-15','n':5,'e':1500,'s':1100},{'i':78,'d':'2026-12-15','sent':'','n':2,'e':300,'s':0},{'i':50,'d':'2026-10-21','sent':'2026-10-21','n':424,'e':124055,'s':1100},{'i':'<b>','d':'x'}]
        K=lambda b,p,q=1,d='2026-12-02',**pr: {'b':b,'g':4,'c':44,'name':'CT '+str(b),'exp':'Espansione CT','q':q,'p':p,'d':d,'props':{'condition':'Near Mint','yugioh_language':'en','first_edition':False,'collector_number':'001','yugioh_rarity':'Rare',**pr},'graded':False}
        CARDS=[K(11,10),K(11,10),K(11,400,condition='Slightly Played',first_edition=True),K(12,500,yugioh_language='ja',signed=True),K(99,580)]
        CAT=[{'ct_blueprint':11,'game':'Yu-Gi-Oh!','expansion':'Crimson Crisis','expansion_code':'crms','name':'Gigaplant','version':None,'rarity':'Ultra Rare','number':'085','image_url':'https://img.test/g.jpg','cm_ids':[321]},{'ct_blueprint':12,'game':'Pokémon','expansion':'Set P','expansion_code':'p','name':'Mew','version':'Holo','rarity':'','number':'7','image_url':'','cm_ids':[]}]
        def rc(r):
            if r.request.method!='GET': r.fulfill(status=200,headers=H); return
            ids=set(re.search(r'in\.\(([\d,]+)\)',urllib.parse.unquote(r.request.url)).group(1).split(',')); r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps([x for x in CAT if str(x['ct_blueprint']) in ids]))
        c.route('**/rest/v1/catalog?**',rc)
        def rt(r):
            if r.request.method!='POST': r.fulfill(status=200,headers=H); return
            q=json.loads(r.request.post_data or '{}')
            if q.get('order'): srv['ask']=q['order']; r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps({'ok':True,'cards':CARDS})) if srv['mode']=='ok' else r.abort(); return
            srv['n']+=1; srv['auth']=r.request.headers.get('authorization','')
            if srv['mode']=='ok': r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps({'ok':True,'days':DAYS,'ships':SHIPS}))
            elif srv['mode']=='403': r.fulfill(status=403,content_type='application/json',headers=H,body='{"error":"no"}')
            elif srv['mode']=='500': r.fulfill(status=500,content_type='application/json',headers=H,body='{"error":"CardTrader /orders: 503"}')
            else: r.abort()
        c.route('**/functions/v1/ct-spese',rt)
        g=c.new_page(); g.set_default_timeout(6000); g.on('pageerror',lambda e:errs.append(str(e))); g.on('dialog',lambda d:(errs.append('dialog '+d.message),d.dismiss())); g.goto(APP); g.click('text=Carica dati di esempio'); ev=g.evaluate
        T=lambda q: g.inner_text(q).replace('\xa0',' ')
        entra=lambda u: ev("t=>{sbSession={access_token:t,refresh_token:'r'+t,expires_at:Date.now()+36e6,email:'a@b.it'};go('home')}",jwt(u))
        ev("go('home')"); g.wait_for_timeout(100); check(g.locator('#ctsCard').count()==0 and srv['n']==0,f'{tag}: senza accesso niente riquadro e nessuna lettura')
        before=ev("JSON.stringify(db)"); entra('u1'); g.wait_for_function("CTS.at>0 && !CTS.busy"); t=T('#ctsCard')
        check('62,31 €' in t and '74,09 €' in t and '10 carte' in t,f'{tag}: oggi e ieri, con il 5% in più'); check('147,40 €' in t and '6,63 €' in t and '1 carta' in t and 'Dicembre' in t and 'Novembre' in t,f'{tag}: mese (5% sulle carte, non sulla spedizione) e mese scorso {t!r}'); check(srv['auth']=='Bearer '+jwt('u1'),f'{tag}: chiamata con il proprio accesso')
        check(ev("JSON.stringify(db)")==before,f'{tag}: l\'archivio non cambia'); check('147,40' not in T('.money'),f'{tag}: non si somma a Speso in carte')
        ev("go('arch');go('home')"); g.wait_for_timeout(100); check(srv['n']==1,f'{tag}: letta una volta sola')
        ev("CTS.at=CTS.tried=Date.now()-37e5;render()"); g.wait_for_function("Date.now()-CTS.at<9e5 && !CTS.busy"); check(srv['n']==2,f'{tag}: dopo un\'ora si aggiorna da sola')
        # finestra
        g.click('[data-act=ctsOpen]'); g.wait_for_timeout(260); t=T('#ctsBox'); check('Dicembre 2026' in t and '29 carte in 2 giorni' in t and 'già tolti 3,70 € rimborsati' in t and 'spedizioni comprese (11,00 €)' in t,f'{tag}: totale del mese spiegato'); check(t.index('Oggi')<t.index('Ieri')<t.index('1 dicembre') and '2 pagamenti' in t and 'spedizione 11,00 €' in t,f'{tag}: giorni dal più recente'); check(g.locator('#ctsBox .ctsbars i').count()==31 and g.locator('#ctsBox img').count()==0,f'{tag}: un trattino per giorno, dati strani ignorati')
        check(g.is_disabled('[data-act=ctsMonth][data-d="1"]') and ev("document.documentElement.scrollWidth<=innerWidth"),f'{tag}: non si va nel futuro, niente fuori schermo'); g.screenshot(path=f'{SHOTS}/spesa_{tag}.png')
        g.click('[data-act=ctsMonth][data-d="-1"]'); check('Novembre 2026' in T('#ctsBox') and '1 carta in 1 giorno' in T('#ctsBox'),f'{tag}: mese prima'); g.click('[data-act=ctsMonth][data-d="-1"]'); check('Ottobre 2026' in T('#ctsBox') and 'Nessun acquisto in questo mese' in T('#ctsBox'),f'{tag}: mese vuoto')
        g.click('[data-act=ctsMonth][data-d="-1"]'); check(g.is_disabled('[data-act=ctsMonth][data-d="-1"]'),f'{tag}: si ferma al primo acquisto'); g.click('#ctsBox details.dmore > summary'); g.click('#ctsBox [data-ym="2026-12"]'); r=ev("(()=>{const a=$('.ctsnav').getBoundingClientRect(),h=$('.mwrap .mh').getBoundingClientRect();return a.top>=h.bottom-1&&a.bottom<innerHeight})()"); check('Dicembre 2026' in T('.ctsnav') and r,f'{tag}: salto dal riepilogo dei mesi, e si torna in cima')
        # errori: restano le ultime cifre
        srv['mode']='500'; g.click('#ctsBtn button'); g.wait_for_function("!CTS.busy"); check('Non aggiornata (CardTrader /orders: 503)' in T('#ctsWhen') and '62,31 €' in T('#ctsBox') and srv['n']==3,f'{tag}: errore detto, cifre tenute'); check('Spesa CardTrader' in T('#toast'),f'{tag}: avviso')
        srv['mode']='ok'; g.click('#ctsBtn button'); g.wait_for_function("!CTS.busy"); check('Letta oggi alle 10:0' in T('#ctsWhen'),f'{tag}: poi riparte'); ev("closeAll()")
        # dopo una ricarica ci sono subito le cifre dell'ultima lettura
        check('62,31' in ev("(()=>{CTS.days={};CTS.at=0;CTS.uid='';ctsLoad();return ctsOn()&&ctsCard()})()"),f'{tag}: ultima lettura ricordata sul dispositivo')
        # carte spedite: solo quelle partite dopo la nascita dell'archivio, e non ancora inserite
        srv['mode']='ok'; ev("CTS.busy=false;go('home')"); t=T('#ctsCard'); check('5 carte spedite verso casa' in t and '15,75 €' in t and 'Spedizione in preparazione: 2 carte' in t and '424' not in t and g.locator('#ctsCard [data-act=ctsIn]').count()==1,f'{tag}: una da inserire, una in preparazione, quelle vecchie no')
        n0=ev("db.cards.length"); srv['mode']='500'; g.click('#ctsCard [data-act=ctsIn]'); g.wait_for_function("!modals.length"); check('Non riesco a leggere la spedizione' in T('#toast') and ev("db.cards.length")==n0,f'{tag}: senza rete non inserisce niente'); srv['mode']='ok'
        g.click('#ctsCard [data-act=ctsIn]'); g.wait_for_selector('.ctsi'); t=T('.mwrap .mb'); check(srv['ask']==77 and '15,75 € in tutto' in t and '2 × 0,11 €' in t and '1 voce non è nel catalogo' in t and ev("db.cards.length")==n0 and ev("document.documentElement.scrollWidth<=innerWidth"),f'{tag}: prima l\'anteprima {t[:160]!r}'); g.wait_for_timeout(260); g.screenshot(path=f'{SHOTS}/spesa_carte_{tag}.png')
        g.click('[data-act=ctsGo]'); g.wait_for_function("!modals.length"); a=ev("n=>db.cards.slice(n)",n0); by={(x['name'],x['cond']):x for x in a}
        x=by.get(('Gigaplant','NM'),{}); check(len(a)==4 and x.get('qty')==2 and x['buy']==0.105 and x['buyDate']=='2026-12-02' and x['set']=='Crimson Crisis' and x['rarity']=='Ultra Rare' and x['code']=='085' and x['ct']==11 and x['cm']==321 and x['lang']=='EN' and x['edition']=='' and x['status']=='coll' and x['buySrc']=='CardTrader' and x['img'].endswith('g.jpg'),f'{tag}: copie uguali insieme, prezzo + 5%, giorno in cui l\'hai pagata {x}')
        x=by.get(('Gigaplant','EX'),{}); check(x.get('buy')==4.2 and x['edition']=='1st',f'{tag}: condizione ed edizione'); x=by.get(('Mew','NM'),{}); check(x.get('game')=='pkm' and x['lang']=='JP' and x['rarity']=='Holo' and x['notes']=='Firmata',f'{tag}: gioco dal catalogo, lingua, firmata'); x=by.get(('CT 99','NM'),{}); check(x.get('set')=='Espansione CT' and x['rarity']=='Rare' and x['game']=='ygo',f'{tag}: fuori catalogo, dati di CardTrader')
        check(abs(sum(x['buy']*x['qty'] for x in a)-15.75)<1e-9,f'{tag}: totale in archivio = totale speso'); check('5 carte inserite in archivio' in T('#toast') and g.locator('#ctsCard [data-act=ctsIn]').count()==0,f'{tag}: fatta, non la propone più')
        # due dispositivi che inseriscono la stessa spedizione: le carte non raddoppiano
        check(ev("n=>{const B=normDb({...db,cards:db.cards.slice(0,n),settings:{...db.settings,ctIn:[]}}),L=normDb(JSON.parse(JSON.stringify(db))),R=normDb(JSON.parse(JSON.stringify(db)));R.cards.slice(n).forEach(c=>{c.added+=5;c.updated+=5});const m=mergeDb(B,L,R).db;return m.cards.length===db.cards.length&&m.cards.reduce((t,c)=>t+c.qty,0)===db.cards.reduce((t,c)=>t+c.qty,0)&&m.settings.ctIn.join()==='77'}",n0),f'{tag}: inserita da due dispositivi, conta una volta')
        check(ev("normDb(JSON.parse(JSON.stringify(db))).settings.ctIn.join()")=='77',f'{tag}: ricordata nell\'archivio'); g.click('#toast .tact'); g.wait_for_timeout(120); check(ev("db.cards.length")==n0 and g.locator('#ctsCard [data-act=ctsIn]').count()==1,f'{tag}: annulla toglie le carte e la ripropone')
        g.click('#ctsCard [data-act=ctsIn]'); g.click('[data-act=ctsSkip]'); g.click('.mwrap >> nth=-1 >> .btn:has-text("Sì, sono già dentro")'); g.wait_for_function("!modals.length"); check(ev("db.cards.length")==n0 and g.locator('#ctsCard [data-act=ctsIn]').count()==0,f'{tag}: già inserite a mano, niente doppioni')
        g.click('[data-act=ctsOpen]'); g.click('#ctsBox details[data-more=ctss] > summary'); t=T('#ctsBox [data-more=ctss]'); check('in archivio' in t and 'in preparazione' in t and 'prima dell\'archivio' in t,f'{tag}: elenco delle spedizioni'); ev("closeAll()")
        # altro account: niente cifre del primo, e se CardTrader non è suo il riquadro sparisce
        srv['mode']='403'; entra('u2'); check('62,31' not in g.inner_text('#view'),f'{tag}: un altro account non vede le cifre'); g.wait_for_function("CTS.no>0 && !CTS.busy"); check(g.locator('#ctsCard').count()==0,f'{tag}: riquadro solo per il proprietario'); n=srv['n']; ev("go('arch');go('home')"); g.wait_for_timeout(100); check(srv['n']==n and g.locator('#ctsCard').count()==0,f'{tag}: e non riprova ogni volta')
        ev("sbLogout()"); check(ev("localStorage.getItem(CTS_KEY)")is None,f'{tag}: uscendo le cifre si cancellano'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
