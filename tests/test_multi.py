"""Vendita di più carte insieme (prezzo di gruppo), prezzi in blocco, tasto Indietro."""
import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
SEED = """()=>{ db.storages=[]; db.sales=[]; db.orders=[]; db.expenses=[]; db.lots=[normLot({id:'L1',desc:'Lotto prova',date:'2026-01-05',total:100})];
 const C=(id,name,qty,buy,sell,o={})=>normCard({id,game:'ygo',name,set:'Age of Overlord',code:'AGOV-EN00'+id,rarity:'Super Rare',qty,buy,sell,status:sell!=null?'sale':'coll',...o});
 db.cards=[C('1','Snake-Eye Ash',3,2,10),C('2','Élan Vital',1,5,4),C('3','Carta Lotto',2,null,null,{lot:'L1'}),C('4','Senza Prezzo',1,1,null),C('5','Senza Costo',1,null,6)];
 db.sales=[]; ui.group=false; save(); render(); }"""
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':900}),('tel',{'width':390,'height':844})):
        mob=vp['width']<500
        ctx=b.new_context(viewport=vp,is_mobile=mob,has_touch=mob)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(f'{tag} {e}')); ev=pg.evaluate
        pg.goto('about:blank'); pg.goto(APP); ev(SEED)
        # --- divisione al centesimo
        check(ev("centSplit(10,[1,1,1])")==[3.34,3.33,3.33], f'{tag}: 10 € in tre parti torna al centesimo')
        check(ev("(()=>{for(let i=0;i<400;i++){const w=Array.from({length:1+i%9},()=>Math.random()*20),t=Math.round(Math.random()*20000)/100;if(Math.abs(centSplit(t,w).reduce((a,b)=>a+b,0)-t)>1e-6)return false}return true})()"), f'{tag}: la somma delle parti è sempre il totale')
        # --- dalla selezione in archivio al conto
        pg.click('#tabs button[data-v=arch]'); pg.click('[data-act=selMode]')
        for n in ('Snake-Eye Ash','Élan Vital','Carta Lotto'): pg.click(f'.cards .tile:has-text("{n}")')
        pg.click('[data-act=mcFromSel]')
        check(ev("MC.rows.length")==3 and pg.locator('.mcrow').count()==3, f'{tag}: le carte selezionate sono nel conto')
        pg.click('.mcrow:has-text("Snake-Eye") [data-d="1"]')
        k=ev("(()=>{const k=mcCalc();return {rev:k.rev,missing:k.missing,fee:k.fee}})()")
        check(k['rev']==24 and k['missing']==1, f'{tag}: somma dei prezzi 2×10 + 4, una senza prezzo {k}')
        pg.click('[data-act=mcSave]'); check(ev("db.sales.length")==0, f'{tag}: senza un prezzo non registra')
        # ricerca senza accenti e trattini, un tocco = una copia
        pg.fill('#mc_q','elan vital'); check(pg.locator('#mc_res .srow').count()==1, f'{tag}: ricerca senza accenti')
        pg.fill('#mc_q','snake eye agov'); pg.click('#mc_res .srow'); check(ev("MC.rows.find(r=>r.id==='1').q")==3, f'{tag}: un tocco aggiunge una copia')
        pg.click('#mc_res .srow'); check(ev("MC.rows.find(r=>r.id==='1').q")==3, f'{tag}: non oltre le copie che hai')
        pg.fill('#mc_q','')
        # --- prezzo di gruppo: stesso guadagno per copia. costi 3×2 + 5 + lotto 0 = 11; 5 copie; 31 € → +4 a copia
        pg.fill('#mc_total','31')
        L=ev("mcCalc().L.map(x=>x.line)"); check(L==[18,9,4], f'{tag}: stesso guadagno per copia {L}')
        pg.select_option('#mc_split','eq'); L=ev("mcCalc().L.map(x=>x.line)"); check(L==[18.6,6.2,6.2], f'{tag}: parti uguali {L}')
        pg.select_option('#mc_split','prop'); L=ev("mcCalc().L.map(x=>x.line)"); check(abs(sum(L)-31)<1e-6 and L[2]==0, f'{tag}: in proporzione ai prezzi {L}')
        pg.select_option('#mc_split','mar'); pg.fill('#mc_total','5'); L=ev("mcCalc().L.map(x=>x.line)"); check(min(L)>=0 and abs(sum(L)-5)<1e-6, f'{tag}: sotto costo nessun prezzo negativo {L}')
        pg.fill('#mc_total','31'); pg.select_option('#mc_plat','Cardmarket'); check(not pg.is_visible('#mc_shipIn') and not pg.is_visible('#mc_shipOut') and pg.is_visible('#mc_status'), f'{tag}: Cardmarket senza spedizione, con stato ordine'); pg.fill('#mc_buyer','mario88')
        check(ev("mcCalc().fee")==1.55, f'{tag}: commissione 5% una volta sola sul totale')
        net=ev("mcCalc().net"); check(net==18.45, f'{tag}: netto 31−1,55−11 = 18,45 ({net})')
        ov=ev("document.querySelector('.modal').scrollWidth-document.querySelector('.modal').clientWidth"); check(ov<=1, f'{tag}: finestra senza scorrimento laterale {ov}')
        pg.screenshot(path=f'{SHOTS}/multi_{tag}.png')
        # il conto resta se chiudi
        pg.click('.mh [data-act=close]'); check(ev("mcCount()")==5, f'{tag}: chiudendo il conto resta')
        ev("go('sales')"); pg.click('[data-act=mcOpen]'); check(pg.input_value('#mc_total')=='31' and pg.input_value('#mc_buyer')=='mario88', f'{tag}: riaprendo ritrovi tutto')
        pg.click('[data-act=mcSave]')
        r=ev("({n:db.sales.length,o:db.orders.length,rev:r2(db.sales.reduce((t,x)=>t+saleRev(x),0)),net:r2(db.sales.reduce((t,x)=>t+saleNet(x),0)),st:db.cards.filter(c=>['1','2'].includes(c.id)).map(c=>c.status),lot:db.cards.find(c=>c.id==='3').qty,one:new Set(db.sales.map(x=>x.order)).size,fee:r2(db.sales.reduce((t,x)=>t+x.fee,0)),lotnull:db.sales.find(x=>x.lot).cost,ost:db.orders[0].status})")
        check(r['n']==3 and r['o']==1 and r['one']==1 and r['ost']=='da_spedire', f'{tag}: tre vendite in un solo ordine {r}')
        check(r['rev']==31 and r['net']==18.45 and r['fee']==1.55, f'{tag}: registri uguali al riepilogo')
        check(r['st']==['sold','sold'] and r['lot']==1 and r['lotnull'] is None, f'{tag}: copie scalate, carta da lotto senza costo singolo')
        check(ev("MC.rows.length")==0 and ev("ui.sel.size")==0, f'{tag}: conto svuotato')
        # di persona: niente ordine; acquirente già visto riconosciuto
        pg.click('[data-act=mcOpen]'); pg.fill('#mc_q','senza prezzo'); pg.click('#mc_res .srow'); pg.fill('.mcrow input','3'); pg.fill('#mc_buyer','MARIO88')
        check('Ha già comprato' in pg.inner_text('#mc_bh'), f'{tag}: acquirente già visto')
        pg.select_option('#mc_plat','IRL contanti'); check(not pg.is_visible('#mc_shipIn'), f'{tag}: di persona senza spedizione')
        pg.click('[data-act=mcSave]'); x=ev("db.sales[db.sales.length-1]"); check(ev("db.orders.length")==1 and x['order']=='' and x['shipOut']==0 and x['unit']==3, f'{tag}: vendita di persona senza ordine')
        # carta sparita nel frattempo
        ev("mcReset(); mcAdd('5')"); pg.click('[data-act=mcOpen]'); ev("db.cards.find(c=>c.id==='5').status='wish'"); n=ev("db.sales.length"); pg.click('[data-act=mcSave]'); check(ev("db.sales.length")==n, f'{tag}: carta non più disponibile: niente vendita'); ev("closeAll(); mcReset()")
        # --- prezzi in blocco
        ev(SEED); ev("db.sales=[normSale({date:today(),qty:2,unit:7.3,platform:'Vinted',snap:snapOf(db.cards[3])})]; save(); go('arch')")
        check(ev("[roundTo(4.62,'99'),roundTo(4.8,'99'),roundTo(.3,'99'),roundTo(2.34,'10'),roundTo(.2,'1')]")==[4.49,4.99,.49,2.3,1], f'{tag}: arrotondamenti')
        pg.click('[data-act=selMode]'); pg.click('[data-act=selAll]'); pg.click('[data-act=bpOpen]')
        pg.fill('#bp_v','-10'); pg.fill('#bp_min','3,8'); k=ev("bpPlan(topModal()).out.map(x=>[x.c.id,x.nv])")
        check(sorted(k)==[['1',8.99],['2',3.8],['5',5.49]], f'{tag}: −10% arrotondato con minimo {k}')
        pg.screenshot(path=f'{SHOTS}/prezzi_{tag}.png')
        pg.select_option('#bp_base','avg'); pg.fill('#bp_v',''); pg.fill('#bp_min',''); pg.select_option('#bp_r',''); k=ev("bpPlan(topModal()).out.map(x=>[x.c.id,x.nv])"); check(k==[['4',7.3]], f'{tag}: media delle tue vendite {k}')
        pg.select_option('#bp_base','buy'); pg.fill('#bp_v','50'); pg.select_option('#bp_plat','Vinted'); pg.click('[data-act=bpGo]')
        r=ev("db.cards.map(c=>[c.id,c.sell,c.status,c.plat])"); check(r[0][1:]==[3,'sale','Vinted'] and r[3][1:]==[1.5,'sale','Vinted'] and r[2][1] is None and r[2][2]=='coll', f'{tag}: ricarico 50% sul costo, lotti saltati {r}')
        pg.click('[data-act=bpUndo]'); r=ev("db.cards.map(c=>[c.sell,c.status])"); check(r==[[10,'sale'],[4,'sale'],[None,'coll'],[None,'coll'],[6,'sale']], f'{tag}: annulla prezzi {r}')
        # --- tasto Indietro
        W=lambda: pg.wait_for_timeout(120)
        ev("go('home')"); W(); pg.click('#tabs button[data-v=arch]'); W(); pg.click('.cards .tile >> nth=0'); W()
        check(ev("NAV.d")==2, f'{tag}: due livelli aperti')
        ev("history.back()"); W(); check(ev("modals.length")==0 and ev("ui.view")=='arch', f'{tag}: Indietro chiude la scheda e resta in Archivio')
        ev("history.back()"); W(); check(ev("ui.view")=='home', f'{tag}: Indietro torna alla Home'); check(ev("NAV.d")==0, f'{tag}: dalla Home il prossimo Indietro esce')
        pg.click('#tabs button[data-v=arch]'); W(); pg.click('.cards .tile >> nth=0'); W(); pg.click('.mh [data-act=close]'); W(); check(ev("NAV.d")==1 and ev("history.state.dsr")==1, f'{tag}: chiudendo con × la cronologia resta allineata')
        pg.click('.cards .tile >> nth=0'); W(); pg.click('[data-act=sell]'); W(); pg.fill('#x_unit','9'); ev("history.back()"); W()
        check('senza salvare' in pg.inner_text('.mwrap >> nth=-1'), f'{tag}: Indietro con dati scritti chiede conferma')
        pg.click('.mwrap >> nth=-1 >> [data-r="0"]'); W(); check(pg.input_value('#x_unit')=='9', f'{tag}: annullando i dati restano')
        ev("history.back()"); W(); pg.click('.mwrap >> nth=-1 >> [data-r="1"]'); W(); check(ev("modals.length")==0 and ev("NAV.d")==1, f'{tag}: confermando si chiude')
        ev("go('sales')"); W(); ev("lotOpen('L1')"); W(); ev("history.back()"); W(); check(ev("ui.view")=='sales' and ev("ui.lotId") is None, f'{tag}: dal lotto si torna all\'elenco dei lotti')
        # telefono lento: il riallineamento della cronologia arriva tardi e non deve chiudere la finestra aperta nel frattempo
        ev("closeAll(); go('arch')"); W(); ev("window._go=history.go.bind(history); history.go=n=>setTimeout(()=>_go(n),1500); 0")
        pg.click('.cards .tile >> nth=0'); W(); pg.click('.mh [data-act=close]'); pg.wait_for_timeout(900)
        pg.click('.cards .tile >> nth=0'); pg.wait_for_timeout(1600)
        check(ev("modals.length")==1, f'{tag}: cronologia lenta: la finestra aperta resta aperta'); ev("history.go=_go; 0"); W()
        check(ev("NAV.d")==ev("navDepth()") and not ev("NAV.busy"), f'{tag}: cronologia lenta: poi si riallinea')
        ev("history.back()"); pg.wait_for_timeout(300); check(ev("modals.length")==0 and ev("ui.view")=='arch', f'{tag}: cronologia lenta: Indietro funziona ancora')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails) + len(errs), fails)
