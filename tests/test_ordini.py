import os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
# ordini e vendite: carta aggiunta a un ordine già spedito o IRL, ordine passato a IRL,
# data della vendita di più carte, impostazioni CardTrader nella sincronizzazione
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(viewport={'width':390,'height':900}); c.route('http**',lambda r:r.abort())
    g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
    base='''db.cards=[normCard({id:'k1',game:'ygo',name:'Carta Uno',set:'S',qty:3,status:'sale',sell:4})];db.sales=[];'''
    # 1) "Aggiungi carta all'ordine" su un ordine già spedito: la carta va in quell'ordine, non in uno nuovo
    for st,plat in [('spedito','Vinted'),('consegnato','IRL contanti')]:
        ev('''(()=>{'''+base+'''db.orders=[normOrder({id:'O1',platform:'%s',date:'2026-12-20',buyer:'Mario',status:'%s'})];save();sellForm('k1',null,'O1')})()'''%(plat,st))
        g.wait_for_timeout(200)
        check(ev("document.querySelector('#x_order').value")=='O1',f'ordine {st} ({plat}) già scelto nel modulo')
        g.fill('#x_unit','2'); g.click('[data-act=sellSave]'); g.wait_for_timeout(200)
        r=ev("({n:db.orders.length, o:db.sales.map(s=>s.order)})")
        check(r['n']==1 and r['o']==['O1'],f'vendita nell\'ordine {st} esistente, nessun ordine nuovo: {r}')
        ev("closeAll()")
    # anche un ordine aperto oltre i primi 30
    ev('''(()=>{'''+base+'''db.orders=Array.from({length:35},(_,i)=>normOrder({id:'P'+i,platform:'Vinted',date:'2026-12-'+String(i%28+1).padStart(2,'0'),status:'da_spedire'}));save();sellForm('k1',null,'P34')})()''')
    g.wait_for_timeout(200)
    check(ev("document.querySelector('#x_order').value")=='P34','ordine aperto oltre i primi 30 già scelto')
    ev("closeAll()")
    # 3) ordine con spedizione passato a IRL: le sue vendite perdono la spedizione
    ev('''(()=>{'''+base+'''db.orders=[normOrder({id:'O2',platform:'Vinted',date:'2026-12-20',status:'da_spedire'})];
      db.sales=[normSale({id:'s1',cardId:'k1',date:'2026-12-20',qty:1,unit:5,platform:'Vinted',shipIn:2,shipOut:1.2,fee:0,order:'O2',snap:{name:'Carta Uno',game:'ygo',set:'S'}})];save();orderView('O2')})()''')
    g.wait_for_timeout(200)
    if ev("!!document.querySelector('#o_plat')"):
        ev("(()=>{const s=document.querySelector('#o_plat'); s.value='IRL contanti'; s.dispatchEvent(new Event('change',{bubbles:true}))})()")
        g.click('[data-act=ordSave]'); g.wait_for_timeout(200)
        r=ev("(()=>{const s=db.sales[0]; return {p:s.platform, i:s.shipIn, o:s.shipOut}})()")
        check(r=={'p':'IRL contanti','i':0,'o':0},f'ordine passato a IRL: vendite senza spedizione {r}')
    else:
        check(False,'finestra ordine non aperta')
    ev("closeAll()")
    # 4) vendita di più carte: chiusa senza registrare, il giorno dopo propone la data di oggi
    ev("(()=>{mcReset(); MC.date='2026-01-01'; MC.dateSet=false; mcOpen()})()"); g.wait_for_timeout(200)
    check(ev("MC.date")==ev("today()"),f'data proposta aggiornata a oggi: {ev("MC.date")}')
    ev("closeAll()")
    ev("(()=>{MC.date='2026-01-02'; MC.dateSet=true; mcOpen()})()"); g.wait_for_timeout(200)
    check(ev("MC.date")=='2026-01-02','data scelta a mano non cambia')
    ev("closeAll(); mcReset()")
    check(ev("MC.dateSet")==False,'mcReset azzera la scelta della data')
    # 2) sincronizzazione: una spedizione CardTrader scartata qui (solo impostazioni) non si perde se il cloud è cambiato
    r=ev('''(async()=>{
      '''+base+'''db.orders=[];db.settings.ctIn=[];delete db.settings.ctPart;save();
      const B=JSON.stringify({...cloudPayload()});
      const R=normDb(JSON.parse(B)); R.cards=[...R.cards, normCard({id:'k2',game:'ygo',name:'Carta Due',set:'S',qty:1,status:'coll'})];
      db.settings.ctIn=['777'];
      let adopted=0, pushed=0; const oa=window.adoptRemote, op=window.syncPush;
      window.adoptRemote=()=>{adopted++}; window.syncPush=async()=>{pushed++};
      try{ await mergeRemote({s:B}, R, 9, JSON.stringify(R)); } finally { window.adoptRemote=oa; window.syncPush=op; }
      return {adopted, ctIn:db.settings.ctIn, cards:db.cards.map(c=>c.id).sort()};
    })()''')
    check(r['adopted']==0 and r['ctIn']==['777'] and r['cards']==['k1','k2'],f'spedizione scartata qui resta dopo l\'unione: {r}')
    # al contrario: il cloud ha segnato una spedizione, qui nessuna modifica alle carte → non si sovrascrive il cloud
    r=ev('''(async()=>{
      '''+base+'''db.orders=[];db.settings.ctIn=[];delete db.settings.ctPart;save();
      const B=JSON.stringify({...cloudPayload()});
      const R=normDb(JSON.parse(B)); R.settings={...R.settings, ctIn:['888']};
      db.cards[0].notes='nota qui'; db.cards[0].updated=Date.now();
      let adopted=0, pushed=0; const oa=window.adoptRemote, op=window.syncPush;
      window.adoptRemote=()=>{adopted++}; window.syncPush=async()=>{pushed++};
      try{ await mergeRemote({s:B}, R, 9, JSON.stringify(R)); } finally { window.adoptRemote=oa; window.syncPush=op; }
      return {adopted, ctIn:db.settings.ctIn||[], note:db.cards[0].notes};
    })()''')
    check(r['ctIn']==['888'] and r['note']=='nota qui',f'spedizione segnata sull\'altro dispositivo resta, con la modifica di qui: {r}')
    c.close(); b.close()
errs=[e for e in errs if 'syncPush' not in e]
print('errors',errs); print('FAILS',len(fails),fails)
