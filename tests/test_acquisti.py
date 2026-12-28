"""Pagina “Acquisti CardTrader”: carte comprate giorno per giorno e carte Edison (lista del bot) con zero o poche copie, contando quelle in arrivo."""
import base64, json, os, re, urllib.parse
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
jwt='x.'+base64.urlsafe_b64encode(json.dumps({'sub':'u1'}).encode()).decode().rstrip('=')+'.y'
H={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*'}
RETE=re.compile(r'^https?://')   # niente rete vera: 'http**' non basta con tutte le versioni di Playwright
NOMI=['Heavy Storm','Solemn Judgment','Icarus Attack',"Vanity's Fiend",'Kycoo the Ghost Destroyer']+[f'Riempitivo {i}' for i in range(6,221)]
RANK=[{'name':n,'decks':400-i,'copies':(400-i)*(3 if n=='Icarus Attack' else 1)} for i,n in enumerate(NOMI)]
CAT=[{'ct_blueprint':b,'game':'Yu-Gi-Oh!','expansion':e,'expansion_code':'x','name':n,'version':'','rarity':r,'number':'1','image_url':f'https://img.test/{b}.jpg','cm_ids':[]} for b,n,e,r in ((11,'Solemn Judgment','Magic Force','Ultra Rare'),(12,'Solemn Judgment','Gold Series','Gold Rare'),(13,"Vanity's Fiend",'Strike of Neos','Rare'),(14,'Icarus Attack','Force of the Breaker','Common'))]
BUYS={'prints':{'11':['Solemn Judgment','Magic Force',4],'13':["Vanity's Fiend",'Strike of Neos',4],'14':['Icarus Attack','Force of the Breaker',4],'20':['Mew','Set P',5],'<img src=x onerror=alert(1)>':['a','b',4]},
 'rows':[['2026-12-15',11,2,400,0,'p'],['2026-12-15',20,1,1000,0,'k'],['2026-12-14',14,1,100,0,'k'],['2026-12-14',13,3,200,77,'s'],['2026-10-01',13,9,200,50,'s'],['x',11,1,1,0,'p'],['2026-12-15',999,1,1,0,'p'],'<b>']}
DAYS={'2026-12-15':{'e':1800,'n':3,'p':1},'2026-12-14':{'e':700,'n':4,'p':1},'2026-12-10':{'e':0,'n':0,'p':0,'s':1100},'2026-10-01':{'e':1800,'n':9,'p':1}}
SHIPS=[{'i':77,'d':'2026-12-14','sent':'2026-12-15','n':3,'e':600,'s':0},{'i':50,'d':'2026-10-21','sent':'2026-10-21','n':9,'e':1800,'s':0}]
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':360,'height':700})):
        tel=tag=='tel'; srv={'full':0,'light':0,'ed':'ok','ct':'ok','img':0}
        c=b.new_context(viewport=vp,service_workers='block',is_mobile=tel,has_touch=tel,timezone_id='Europe/Rome'); c.route(RETE,lambda r:r.abort()); c.clock.install(time='2026-12-15T10:00:00+01:00')
        def ct(r):
            if r.request.method!='POST': return r.fulfill(status=200,headers=H)
            full=bool(json.loads(r.request.post_data or '{}').get('buys')); srv['full' if full else 'light']+=1
            if srv['ct']!='ok': return r.fulfill(status=500,content_type='application/json',headers=H,body='{"error":"CardTrader /orders: 503"}')
            r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps({'ok':True,'days':DAYS,'ships':SHIPS,**({'buys':BUYS} if full else {})}))
        def cat(r):
            if r.request.method!='GET': return r.fulfill(status=200,headers=H)
            u=urllib.parse.unquote(r.request.url); m=re.search(r'ct_blueprint=in\.\(([\d,]+)\)',u); n=re.search(r'name=eq\.([^&]+)',u); q=re.search(r'name=in\.\((.*?)\)&',u)
            if q: srv['img']+=1; srv['q']=q.group(1)
            l=[x for x in CAT if (m and str(x['ct_blueprint']) in m.group(1).split(',')) or (n and x['name']==n.group(1)) or (q and '"'+x['name']+'"' in q.group(1))]; r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps(l))
        def ed(r):
            if srv['ed']!='ok': return r.abort()
            srv['edn']=srv.get('edn',0)+1; r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps({'updated_at':'2026-12-14T03:20:00+00:00','formats':{'Edison':{'decks_read':400,'ranking':RANK,'top_n':200},'HAT':{'decks_read':1,'ranking':[]}}}))
        c.route('https://img.test/**',lambda r:r.fulfill(status=200,content_type='image/svg+xml',body='<svg xmlns="http://www.w3.org/2000/svg" width="5" height="7"/>')); c.route('**/functions/v1/ct-spese',ct); c.route('**/rest/v1/catalog?**',cat); c.route('**/format_library_stats.json',ed)
        g=c.new_page(); g.set_default_timeout(6000); g.on('pageerror',lambda e:errs.append(str(e))); g.on('dialog',lambda d:(errs.append('dialog '+d.message),d.dismiss())); g.goto(APP); ev=g.evaluate
        T=lambda q='#view': g.inner_text(q).replace('\xa0',' '); R=lambda n: g.locator('.edr',has_text=n)
        # archivio: 5 Heavy Storm, 1 Solemn (più una venduta), 2 Icarus in due stampe, 1 Vanity's Fiend Pokémon che non conta
        ev('''(()=>{const C=(id,n,q,o)=>normCard({id,game:'ygo',name:n,qty:q,status:'coll',...o});db.cards=[C('a','Heavy Storm',5),C('b','SOLEMN JUDGMENT',1,{img:'https://img.test/mia.jpg'}),C('c','Solemn Judgment',4,{status:'sold'}),C('d','Icarus Attack (©1996 )',1),C('e','Icarus Attack',1,{status:'sale',lang:'JP'}),C('f','Vanity’s Fiend',7,{game:'pkm'})];save()})()''')
        ev("go('cts')"); check(ev("ui.view")=='home',f'{tag}: senza accesso la pagina non si apre')
        ev("t=>{sbSession={access_token:t,refresh_token:'r',expires_at:Date.now()+36e6,email:'a@b.it'};go('home')}",jwt); g.click('#ctsCard .figs' if tel else '#ctsCard [data-act=ctsOpen] >> nth=0'); g.wait_for_function("CTS.buys&&ED.list.length&&!CTS.busy"); g.wait_for_timeout(150)
        check(ev("ui.view")=='cts' and 'on' in g.get_attribute('#tabs button[data-v=home]','class') and srv['full']==1,f'{tag}: un tocco sul riquadro apre la pagina, subito dopo la Home')
        # carte comprate: ultimo giorno già aperto
        t=T('.ctcs'); check(g.locator('.ctc').count()==2 and 'Solemn Judgment' in t and 'Magic Force · Ultra Rare' in t and '2 × 4,20 €' in t and 'in viaggio verso CardTrader · ne hai 1 · Edison n. 2' in t,f'{tag}: carte di oggi, con prezzo + 5%, rarità, copie e posto Edison {t!r}')
        check('Mew' in t and 'pronta da CardTrader' in t and 'ne hai' not in t.split('Mew')[1].split('Solemn')[0],f'{tag}: altri giochi senza conteggio Edison'); check(g.locator('.ctcs img[src*="11.jpg"]').count()==1,f'{tag}: immagine dal catalogo')
        g.click('[data-act=ctsDay][data-k="2026-12-14"]'); t=T('.ctcs'); check(g.locator('.ctcs').count()==1 and 'spedita, da confermare' in t and '3 × 2,10 €' in t and 'non ne hai' in t,f'{tag}: altro giorno, da confermare'); check(ev("document.activeElement.dataset.k")=='2026-12-14',f'{tag}: il fuoco resta sul giorno'); g.screenshot(path=f'{SHOTS}/acquisti_{tag}.png')
        check(g.locator('[data-act=ctsDay]').count()==2 and 'spedizione 11,00 €' in T('#ctsBox'),f'{tag}: un giorno con la sola spedizione non si apre'); check(ev("document.documentElement.scrollWidth<=innerWidth"),f'{tag}: niente fuori schermo')
        # Edison
        check('196' in T('#ctsTabs'),f'{tag}: quante da prendere, già nella scheda {T("#ctsTabs")!r}'); g.click('[data-act=ctsTab][data-k=ed]'); g.wait_for_timeout(150)
        a=ev("edRows().slice(0,5).map(x=>[x.n,x.own,x.inc])"); check(a==[['Heavy Storm',5,0],['Solemn Judgment',1,2],['Icarus Attack',2,1],["Vanity's Fiend",0,3],['Kycoo the Ghost Destroyer',0,0]],f'{tag}: copie in archivio e in arrivo; vendute, altri giochi e spedizioni vecchie non contano {a}')
        # le note di versione in fondo al nome non fanno sembrare mancante una carta: Edison, espansioni, vendite Cardmarket
        check(ev("['Cold Wave (©1996)','Genex Ally Birdman (Alternate Art)','X (Common) (©2020 )','(solo nota)','Cold Wave'].map(bareName)")==['Cold Wave','Genex Ally Birdman','X','(solo nota)','Cold Wave'],f'{tag}: nome senza note di versione')
        check(ev("""[...matchPrints(['coldwave|62','salvage|96','mr1dazbonez|3','mr1|4'],[{name:'Cold Wave (©1996)',code:'062',qty:3},{name:'Salvage (©1996)',code:'',qty:2},{name:'Mr.1 (Daz.Bonez)',code:'3',qty:1}])]""")==[['coldwave|62',3],['salvage|96',2],['mr1dazbonez|3',1]],f'{tag}: espansioni, contata anche con la nota nel nome')
        check(ev("""(()=>{const k=db.cards;db.cards=[['c1','Cold Wave (©1996)'],['c2','Birdman (Alternate Art)']].map(([id,name])=>normCard({id,game:'ygo',name,set:'PSV',rarity:'Common',qty:2,status:'coll'}));const f=n=>{const r=cmAlloc([{id:9,qty:1,p:{name:n,game:'ygo',set:'PSV',rarity:'Common'}}])[0];return [r.alloc.map(a=>a.c.id).join(),r.missing]},o=[f('Cold Wave'),f('Birdman')];db.cards=k;return o})()""")==[['c1',0],['',1]],f'{tag}: vendita Cardmarket trova la carta con l\'anno nel nome, non un\'altra illustrazione')
        check(g.locator('.edr').count()==196 and R('Kycoo').count()==1 and R('Solemn').count()==0 and '196' in T('.stats'),f'{tag}: segnala solo zero e poche'); g.click('[data-k=all]'); check(g.locator('.edr').count()==200 and '+2 in arrivo' in R('Solemn').inner_text() and 'nel 100% dei mazzi, di solito 1 copia' in R('Heavy Storm').inner_text() and 'di solito 3 copie' in R('Icarus').inner_text(),f'{tag}: tutte le 200, con quanto si giocano')
        g.select_option('#edLow','4'); g.click('[data-k=low]'); check(R('Solemn').count()==1 and R('Vanity').count()==1 and 'few' in R('Solemn').get_attribute('class') and 'zero' in R('Kycoo').get_attribute('class') and ev("JSON.parse(localStorage.getItem('dsrArchive.pref')).edLow")==4,f'{tag}: decido io quante sono poche, e se lo ricorda')
        g.wait_for_timeout(100); check(R('Solemn').locator('img[src*="mia.jpg"]').count()==1 and R('Vanity').locator('img[src*="13.jpg"]').count()==1 and srv['img']>=1,f'{tag}: immagine mia, altrimenti dal catalogo'); n=srv['img']; ev("ctsPaint();ctsPaint()"); g.wait_for_timeout(100); check(srv['img']==n,f'{tag}: immagini cercate una volta sola')
        check(ev("""(async()=>{for(let i=0;i<50&&ED.imb;i++)await new Promise(r=>setTimeout(r,20));const s=sbRest;sbRest=async()=>({ok:false,status:503,data:null});try{await edImgs(['Carta Inventata']);return [ED.img[edKey('Carta Inventata')]===undefined,ED.imb]}finally{sbRest=s}})()""")==[True,False],f'{tag}: errore del server: l\'immagine non resta segnata come mancante')
        R('Solemn').click(); g.wait_for_selector('.ctcs a'); check(g.locator('.ctcs a').count()==2 and g.get_attribute('.ctcs a >> nth=0','href')=='https://www.cardtrader.com/en/cards/11' and 'Gold Series' in T('.ctcs'),f'{tag}: stampe con il collegamento a CardTrader'); g.wait_for_timeout(150); check(ev("document.documentElement.scrollWidth<=innerWidth"),f'{tag}: Edison non sborda'); g.screenshot(path=f'{SHOTS}/edison_{tag}.png')
        # confermando una carta della spedizione passa da “in arrivo” ad archivio, senza contarla due volte
        ev("db.cards.push(normCard({id:'ct77-13-NMEN00-261214-200',game:'ygo',name:\"Vanity's Fiend\",qty:2,status:'coll',ct:13}));db.settings.ctPart={77:{'13-NMEN00-261214-200':2}};save();ctsPaint()"); check(ev("edRows()[3]")['own']==2 and ev("edRows()[3]")['inc']==1,f'{tag}: due confermate, una ancora in arrivo'); ev("db.settings.ctIn=['77'];delete db.settings.ctPart;save()"); check(ev("edRows()[3]")['inc']==0,f'{tag}: spedizione finita, niente più in arrivo')
        # senza rete: ultima lettura dal dispositivo
        srv['ct']='500'; srv['ed']='no'; g.reload(); ev("t=>{sbSession={access_token:t,refresh_token:'r',expires_at:Date.now()+36e6,email:'a@b.it'};ctsOn();ctsOpen()}",jwt); g.wait_for_function("CTS.buys&&ED.list.length"); g.wait_for_timeout(150); check('Solemn Judgment' in T('.ctcs') and ev("edRows()[4].tot")==0,f'{tag}: senza rete restano carte e lista dell\'ultima volta')
        g.go_back(); g.wait_for_function("ui.view==='home'"); check(True,f'{tag}: indietro torna in Home'); ev("sbLogout()"); g.wait_for_timeout(150); check(ev("idbRun(['kv'],'readonly',t=>t.objectStore('kv').get('ctsBuys'))")is None and ev("CTS.buys")is None,f'{tag}: uscendo le carte comprate si cancellano'); c.close()
    # lista non raggiungibile la prima volta
    c=b.new_context(service_workers='block'); c.route(RETE,lambda r:r.abort()); g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); g.evaluate("t=>{sbSession={access_token:t,refresh_token:'r',expires_at:Date.now()+36e6};ctsOn();ctsOpen();CTS.tab='ed';ctsPaint()}",jwt); g.wait_for_function("ED.err&&!ED.busy"); check('Non riesco a leggere la lista Edison' in g.inner_text('#ctsBox'),'lista non raggiungibile: detto chiaro'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
