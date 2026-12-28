# Vendite di persona: contanti e PayPal separati, e divisione di quelle già registrate
import os
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def eq(a,b,m): check(a==b, m if a==b else f'{m} -> {a} invece di {b}')
OLD="{def:'Di persona',margin:30,platforms:[{id:'cm',name:'Cardmarket',pct:5,fix:0,ship:0},{id:'hand',name:'Di persona',pct:0,fix:0,ship:0},{id:'oth',name:'Altro',pct:0,fix:0,ship:0}]}"
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':390,'height':844})):
        c=b.new_context(viewport=vp,service_workers='block',is_mobile=tag=='tel',has_touch=tag=='tel'); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.set_default_timeout(6000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        # impostazioni già salvate
        eq(ev(f"(()=>{{const n=normSaleSettings({OLD});return [n.platforms.map(x=>x.name),n.def,normSaleSettings(n).platforms.length]}})()"),[['Cardmarket','IRL contanti','IRL PayPal','Altro'],'IRL contanti',4],f'{tag}: “Di persona” diventa contanti + PayPal')
        eq(ev("normSaleSettings({platforms:[{id:'hand',name:'Di persona'},{id:'x',name:'IRL contanti',pct:1}]}).platforms.map(x=>x.name+x.pct)"),['IRL contanti1'],f'{tag}: unione con un dispositivo non aggiornato, niente doppioni')
        eq(ev("normSaleSettings({platforms:[{id:'zz',name:'Di persona'}]}).platforms.map(x=>x.name)"),['Di persona'],f'{tag}: una voce scritta a mano resta com\'è')
        eq(ev("['IRL contanti','IRL PayPal','irl','Di persona','Irlanda','A mano - PayPal','Vinted','Manomano'].map(isHand)"),[True,True,True,True,False,True,False,False],f'{tag}: riconosce le vendite di persona')
        ev(f'''(()=>{{db.settings.sale=normSaleSettings({OLD});const C=(id,n)=>normCard({{id,game:'ygo',name:n,set:'Crimson Crisis',rarity:'Rare',qty:3,buy:2,sell:7}});db.cards=[C('a','Gigaplant'),C('b','Copy Plant')];
          db.orders=[normOrder({{id:'o1',platform:'Di persona',date:'2026-11-26',status:'consegnato'}})];const S=(id,d,u,o)=>normSale({{id,date:d,unit:u,qty:1,cost:1,platform:'Di persona',order:o||'',snap:snapOf(db.cards[id.charCodeAt(1)%2])}});
          db.sales=[S('s1','2026-12-27',10),S('s2','2026-12-27',5),S('s3','2026-12-27',4),S('s4','2026-12-25',20),S('s5','2026-11-26',8,'o1'),S('s6','2026-11-26',9,'o1'),normSale({{id:'v',date:'2026-12-20',unit:3,platform:'Vinted',snap:{{name:'X'}}}})];save();ui.reg.year=2026;ui.reg.month=0;ui.reg.plat='';ui.reg.page='reg';go('sales')}})()''')
        # nuova vendita
        ev("sellForm('a')"); eq(g.locator('#x_plat option').all_inner_texts(),['Cardmarket','IRL contanti','IRL PayPal','Altro'],f'{tag}: le due voci nel modulo'); g.select_option('#x_plat','IRL PayPal')
        check(g.is_visible('#x_handnote') and not g.is_visible('#x_shipOut') and not g.is_visible('#x_order'),f'{tag}: IRL PayPal senza spedizione e senza ordine')
        g.click('[data-act=sellSave]'); x=ev("db.sales[db.sales.length-1]"); eq([x['platform'],x['order'],x['shipOut']],['IRL PayPal','',0],f'{tag}: vendita salvata'); ev("db.sales.pop();db.cards[0].qty=3;save();render()")
        # divisione di quelle vecchie
        g.wait_for_timeout(100); check('6 vendite di persona non dicono' in g.inner_text('#view'),f'{tag}: avviso nei registri'); g.click('.alert:has-text("vendite di persona non dicono") b'); g.wait_for_selector('.hsday')
        eq(g.locator('.hsday b').all_inner_texts(),['27/12/2026','25/12/2026','26/11/2026'],f'{tag}: giorni dal più recente'); check(g.is_disabled('#hs_go'),f'{tag}: niente da salvare finché non scegli')
        g.click('.hsday >> nth=0 >> .hsseg button >> nth=0'); g.click('.hsday >> nth=0 >> summary'); g.wait_for_selector('.hsrow'); g.click('.hsrow >> nth=1 >> button:has-text("PayPal")')
        check(ev("!$('.hsday .hsseg .on')") is False and ev("$$('.hsday')[0].querySelector('[data-t=day] .on')")is None,f'{tag}: giornata mista'); g.click('.hsday >> nth=2 >> .hsseg button >> nth=1')
        check('5 su 6' in g.inner_text('#hs_n'),f'{tag}: riepilogo {g.inner_text("#hs_n")}'); check(ev("document.documentElement.scrollWidth-innerWidth")<=0 and ev("$('.modal').scrollWidth-$('.modal').clientWidth")<=0,f'{tag}: non sborda'); g.wait_for_timeout(350); g.screenshot(path=f'{SHOTS}/irl_{tag}.png')
        g.click('#hs_go'); g.wait_for_timeout(100); m=ev("Object.fromEntries(db.sales.map(x=>[x.id,x.platform]))")
        eq([m['s4'],m['s5'],m['s6'],m['v'],ev("orderById('o1').platform")],['Di persona','IRL PayPal','IRL PayPal','Vinted','IRL PayPal'],f'{tag}: ordine diviso tutto insieme, il resto fermo'); eq(sorted([m['s1'],m['s2'],m['s3']]),['IRL PayPal','IRL contanti','IRL contanti'],f'{tag}: eccezione rispettata')
        t=g.inner_text('#view'); check('1 vendita di persona non dice' in t and 'IRL contanti' in t and 'IRL PayPal' in t and 'IRL in tutto: 6 vendite' in t,f'{tag}: registro separato con totale IRL'); g.wait_for_timeout(200); g.evaluate("[...document.querySelectorAll('h2')].find(h=>h.textContent.startsWith('Per piattaforma')).scrollIntoView();scrollBy(0,-90)"); g.wait_for_timeout(200); g.screenshot(path=f'{SHOTS}/irl_reg_{tag}.png')
        ev("undoLast()"); g.wait_for_timeout(100); eq(ev("db.sales.filter(x=>x.platform==='Di persona').length"),6,f'{tag}: si può annullare')
        ev("ui.reg.page='ord';render()"); check(ev("$$('#view .list .srow').length")==0,f'{tag}: ordini IRL consegnati nascosti')
        # carta ancora segnata “In vendita su: Di persona”: il modulo propone una voce IRL vera, non quella vecchia da dividere
        ev("closeAll();db.cards[1].plat='Di persona';db.cards[0].plat='Vinted';sellForm('b')"); eq(ev("[$('#x_plat').value,[...$('#x_plat').options].map(o=>o.text).includes('Di persona')]"),['IRL PayPal',False],f'{tag}: carta “Di persona” → ultima voce IRL usata')
        ev("closeAll();PREF.plat='Vinted';sellForm('b')"); eq(ev("$('#x_plat').value"),'IRL contanti',f'{tag}: senza una voce IRL usata di recente → la prima')
        ev("closeAll();sellForm('a')"); eq(ev("$('#x_plat').value"),'Vinted',f'{tag}: le altre piattaforme della carta restano'); ev("closeAll()"); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
