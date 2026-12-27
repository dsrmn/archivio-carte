# Errori trovati nella revisione del codice di dicembre 2026: ognuno ha la sua prova.
import os
from playwright.sync_api import sync_playwright
from cloudmock import Cloud
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def eq(a,b,m): check(a==b, m if a==b else f'{m} -> {a} invece di {b}')
SETUP='''()=>{window.R=(cards,o={})=>{closeAll();db=emptyDb();db.storages=[normStore({id:'r',name:'R',type:'binder',pages:5,perPage:9}),normStore({id:'x',name:'X',type:'box',capacity:100})];db.cards=cards.map(c=>normCard({game:'ygo',set:'S',rarity:'Rare',...c}));Object.assign(db,o);ui.plan=null;ui.org.targets=null;save();go('home')};
 window.Q=()=>db.cards.map(c=>[c.id.length>6?'*':c.id,c.qty,c.status,c.loc.s?c.loc.s+(c.loc.p||'')+'.'+c.loc.sl:'']);window.W=ms=>new Promise(r=>setTimeout(r,ms));
 window.SOLD=x=>{db.sales.push(normSale({cardId:x.id,qty:x.qty,unit:1,snap:snapOf(x)}));x.status='sold';x.loc={s:null,p:null,sl:null};save()}}'''
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(viewport={'width':1280,'height':850},service_workers='block',timezone_id='Europe/Rome'); c.route('http**',lambda r:r.abort())
    g=c.new_page(); g.set_default_timeout(8000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate; ev(SETUP)
    # numeri
    eq(ev("[num('1.234,50'),num('1.234'),num('12abc'),num4('0,125'),num('12,5 €'),num('1,5'),num('1.5'),num('0.125'),num('-3'),num(''),num4(1.234),num('1,234.56'),num(',5')]"),[1234.5,1234,None,.125,12.5,1.5,1.5,.13,None,None,1.234,1234.56,.5],'numeri scritti a mano')
    eq(ev("[numAny('0,125'),numAny('3,3333'),numAny('1.234,5'),numAny('1,234.56'),numAny('1,234'),numAny('5 pz'),numAny(2)]"),[.125,3.3333,1234.5,1234.56,1234,5,2],'numeri nei file importati')
    eq(ev("[r2(1.005),r2(-1.005),r2(0),feeFor('Cardmarket',1,20.1)]"),[1.01,-1.01,0,1.01],'arrotondamento al centesimo')
    # tasche da 3 copie
    eq(ev("(async()=>{R([{id:'a',name:'A',qty:3,loc:{s:'r',p:1,sl:1}}]);showCard('a');const k=()=>document.querySelector('[data-act=qty][data-d=\"1\"]').click();k();await W(40);k();await W(40);return Q()})()"),[['a',3,'coll','r1.1'],['*',2,'coll','']],'“+” su tasca piena: le copie in più restano senza posto')
    eq(ev("(()=>{R([{id:'a',name:'A',qty:2,loc:{s:'r',p:1,sl:1}}]);restoreSaleCopies(normSale({cardId:'a',qty:2,unit:1,snap:snapOf(db.cards[0])}));return Q()})()"),[['a',3,'coll','r1.1'],['*',1,'coll','']],'reso: la tasca non supera 3 copie')
    ev("R([{id:'a',name:'A',qty:5,loc:{s:'x',sl:1}},{id:'b',name:'B',qty:1,loc:{s:'x',sl:3}}]);formStore(storeById('x'));$('#s_type').value='binder';saveStore();0"); g.wait_for_selector('text=2 copie in più'); g.click('.mwrap button:has-text("Annulla") >> nth=-1'); g.wait_for_timeout(80)
    eq(ev("[storeById('x').type,...Q()]"),['box',['a',5,'coll','x.1'],['b',1,'coll','x.3']],'da scatola a raccoglitore, annullato: niente cambia')
    ev("saveStore();0"); g.click('.mwrap button:has-text("Continua")'); g.wait_for_timeout(80)
    eq(ev("Q()"),[['a',3,'coll','x1.1'],['*',2,'coll',''],['b',1,'coll','x1.3']],'da scatola a raccoglitore: massimo 3 per tasca')
    # annullare dopo una vendita
    eq(ev("(()=>{R([{id:'a',name:'A',qty:5}]);ui.plan=computePlan('full');applyPlan();SOLD(db.cards[1]);undoPlan();return Q()})()"),[['a',3,'coll',''],['*',2,'sold','']],'annulla riordino: le copie vendute non ricompaiono')
    eq(ev("(()=>{R([{id:'a',name:'A',qty:5}]);ui.plan=computePlan('full');applyPlan();const n=db.cards.length;db=normDb(JSON.parse(JSON.stringify(db)));undoPlan();return [n,...Q()]})()"),[2,['a',5,'coll','']],'annulla riordino: senza vendite torna tutto insieme')
    eq(ev("(()=>{R([{id:'a',name:'A',qty:3,loc:{s:'r',p:1,sl:1}}]);moveSlot(storeById('r'),0,1);SOLD(db.cards[1]);moveUndo();return Q()})()"),[['a',2,'coll','r1.1'],['*',1,'sold','']],'annulla spostamento non vale dopo altre modifiche')
    eq(ev("(()=>{R([{id:'a',name:'A',qty:3,loc:{s:'r',p:1,sl:1}}]);moveSlot(storeById('r'),0,1);ui.store.id='r';go('store');ui.store.id='r';render();const v=!!$('[data-act=moveUndo]');moveUndo();return [v,...Q()]})()"),[True,['a',3,'coll','r1.1']],'annulla spostamento subito dopo')
    eq(ev("(()=>{R([{id:'a',name:'A',buy:2,loc:{s:'r',p:1,sl:1}},{id:'b',name:'A',buy:2,loc:{s:'r',p:1,sl:2}}],{sales:[normSale({cardId:'a',qty:4,unit:5,cost:2,snap:{name:'A'}})]});moveSlot(storeById('r'),0,1);return [purchases().reduce((t,x)=>t+x.amount,0),db.sales[0].cardId]})()"),[12,'b'],'unire trascinando non perde il costo delle copie vendute')
    # vendite e ordini
    eq(ev("(()=>{R([{id:'a',name:'A',qty:3}],{sales:[normSale({id:'s',cardId:'a',qty:3,unit:10/3,cost:.3333,platform:'Vinted',snap:{name:'A'}})]});sellForm(null,'s');sellSave();const s=db.sales[0];return [s.unit,s.cost,saleRev(s)]})()"),[3.3333,.3333,10],'riaprire e salvare una vendita di gruppo non cambia l\'incasso')
    eq(ev("(()=>{R([{id:'a',name:'A',sell:10}],{orders:[normOrder({id:'o',platform:'Vinted',status:'da_spedire'})]});db.settings.sale.platforms.find(x=>x.name==='Vinted').ship=4;sellForm('a',null,'o');const r=[$('#x_plat').value,$('#x_plat').disabled,$('#x_fee').value,$('#x_shipOut').value];const o=$('#x_order');o.value='';o.dispatchEvent(new Event('change',{bubbles:true}));return [...r,$('#x_shipOut').value,$('#x_plat').disabled]})()"),['Vinted',True,'0','0','4',False],'aggiunta a un ordine: commissione della sua piattaforma, spedizione una volta sola')
    eq(ev("(()=>{R([],{orders:[normOrder({id:'o',platform:'Vinted',status:'da_spedire'})]});orderView('o');$('#o_plat').value='IRL contanti';orderSave('o');return db.orders[0].status})()"),'consegnato','ordine passato a “Di persona”: non resta da spedire')
    eq(ev("(()=>{R([],{orders:[normOrder({id:'o',platform:'Vinted',status:'da_spedire'})],sales:[normSale({id:'s',order:'o',platform:'Vinted',unit:2,snap:{name:'A'}})]});sellForm(null,'s');$('#x_plat').value='CardTrader';sellSave();return [db.orders[0].platform,db.sales[0].platform]})()"),['CardTrader','CardTrader'],'cambiare piattaforma alla vendita aggiorna il suo ordine')
    # modulo carta
    eq(ev("(()=>{R([{id:'a',name:'A',loc:{s:'r',p:1,sl:1}}]);formCard(null,{game:'ygo',set:'S',rarity:'Rare',edition:'1st'});$('#f_name').value='A';$('[data-act=fFree]').click();return [$('#f_page').value,$('#f_slot').value]})()"),['1','2'],'primo posto libero: la 1ª edizione non va con le altre')
    eq(ev("(async()=>{R([]);formCard(null,{name:'A',game:'ygo',set:'S',ct:123,cm:45});await saveForm();return [db.cards[0].name,db.cards[0].ct,db.cards[0].cm]})()"),['A',123,45],'carta aggiunta da un\'espansione: resta collegata al catalogo')
    eq(ev("(async()=>{R([]);formCard(null,{});lastResults=[{name:'A',set:'S',rarity:'Rare',code:'S-1',ct:9,cm:8}];formPick(0);await saveForm();formCard(null,{});formPick(0);$('#f_name').value='Altra';await saveForm();return db.cards.map(c=>[c.name,c.ct])})()"),[['A',9],['Altra',None]],'il codice del catalogo vale solo per la stampa scelta')
    ev("closeAll();R([{id:'a',name:'Alfa'},{id:'b',name:'Beta'}]);ui.store.id='r';go('home');ui.store.id='r';go('store');ui.store.id='r';render();slotEmptyMenu(0)"); g.fill('#unq','bet'); g.wait_for_timeout(60)
    eq(ev("$$('#unlist .lrow').filter(x=>x.offsetParent).map(x=>x.dataset.id)"),['b'],'tasca vuota: il filtro delle carte senza posto funziona')
    eq(ev("(()=>{R([{id:'a',name:'A'},{id:'b',name:'B'}]);go('arch');go('home');showCard('a');cardStep(1);const r=topModal()._cardId;closeAll();return r})()"),'a','dalla Home lo scorrimento non apre un\'altra carta')
    ev("R([{id:'a',name:'A'}]);ui.mode='table';go('arch')"); g.click('[data-psell]'); g.wait_for_timeout(60); check(ev("modals.length")==0 and ev("document.activeElement.dataset.psell")=='a','tabella: toccare il prezzo permette di scriverlo'); g.click('.rtab .tn'); check(ev("modals.length")==1,'tabella: toccare il nome apre la scheda'); ev("closeAll();ui.mode='grid'")
    # importazioni
    eq(ev("(()=>{R([{name:'A',edition:'1st'},{name:'B',edition:'unl'},{name:'C',edition:'ltd'},{name:'@Ignister'}]);return csvToData(toCsv()).cards.map(c=>[c.name,c.edition])})()"),[['@Ignister',''],['A','1st'],['B','unl'],['C','ltd']],'CSV: esporta e reimporta senza perdere l\'edizione')
    eq(ev("(async()=>{R([{id:'a',name:'A',qty:2}],{expenses:[normExpense({id:'e',amount:3})]});const j=backupJson();db.cards.push(normCard({name:'Nuova'}));await importData(j,'merge');return [db.cards.length,db.expenses.length]})()"),[2,1],'importare un backup già presente non raddoppia le carte')
    eq(ev("new Set(normDb({expenses:[{id:'e',amount:1},{id:'e',amount:2}]}).expenses.map(x=>x.id)).size"),2,'spese con lo stesso codice: separate')
    eq(ev("whenTxt('2026-12-23T23:30:00Z')"),'24/12/2026 00:30','richieste della vetrina: ora italiana')
    eq(ev("(()=>{R([{id:'a',name:'A'}]);let r;const w1=openModal('<div>uno</div>');confirmBox('due').then(v=>r=v);const w2=topModal(),w3=openModal('<div>tre</div>');$('[data-r=\"0\"]',w2).click();const ok=modals.length===2&&modals[1]===w3;closeAll();return ok})()"),True,'chiudere una finestra non chiude quella sopra')
    c.close()

    # accesso scaduto o uscita: le modifiche fatte nel frattempo si uniscono
    cloud=Cloud()
    def router(r):
        if r.request.url.startswith('file:'): return r.continue_()
        if cloud.handle(r) is None:
            try: r.abort()
            except Exception: pass
    def dev():
        c=b.new_context(service_workers='block'); q=c.new_page(); q.set_default_timeout(10000); q.on('pageerror',lambda e:errs.append(str(e))); c.route('**/*',router); q.goto(APP); return q
    def login(q):
        q.evaluate("sbLoginForm()"); q.fill('#sb_email','x@y.it'); q.fill('#sb_pw','good'); q.click('#sb_go'); q.wait_for_timeout(500)
        if q.is_visible('text=Caricalo in questo account'): q.click('text=Caricalo in questo account')
        q.wait_for_function("sync.status==='ok'&&!sync.dirty")
    done="sync.status==='ok'&&!sync.dirty"
    A=dev(); A.evaluate("db.cards=[1,2,3].map(i=>normCard({id:'c'+i,name:'Carta '+i,qty:5}));save()"); login(A); B=dev(); login(B)
    for n,how in enumerate(('accesso scaduto','uscita tenendo i dati')):
        if n==0: A.evaluate("sbLogout()")
        else: A.evaluate("logoutFlow();0"); A.click('text=Esci e lascia i dati qui'); A.wait_for_timeout(200)
        A.evaluate(f"db.cards[0].qty-=1;db.cards[0].notes='da scollegato {n}';save()"); A.reload()
        B.evaluate("db.cards[1].qty+=1;save()"); B.wait_for_function(done,timeout=10000)
        login(A); q=[(x['qty'],x.get('notes','')) for x in cloud.row['data']['cards']]
        check(q[0]==(4-n,f'da scollegato {n}') and q[1][0]==6+n, f'{how}: modifiche di tutti e due i dispositivi nel cloud {q}')
        B.evaluate("syncPull(false);0"); B.wait_for_function(f"db.cards[0].qty==={4-n}")
    # rinnovo dell'accesso: troppi tentativi non fanno uscire, un'altra scheda può averlo già rinnovato
    eq(A.evaluate("(async()=>{const f=fetchJson;let n=0;const keep={...sbSession};window.__f=[];sbSession.expires_at=0;fetchJson=async()=>{n++;return {ok:false,status:429,data:null}};const t=await sbToken();const still=!!sbSession;const o={...keep,refresh_token:'nuovo',expires_at:Date.now()+3e6};localStorage.setItem(SB_SESSION,JSON.stringify(o));fetchJson=async()=>{n++;return {ok:false,status:400,data:null}};const t2=await sbToken();const r=[t,still,!!t2,sbSession.refresh_token,n];fetchJson=f;return r})()"),[None,True,True,'nuovo',1],'rinnovo dell\'accesso più robusto')
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
