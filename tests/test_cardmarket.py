import os
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':800}),('tel',{'width':390,'height':844})):
        c=b.new_context(viewport=vp,service_workers='block'); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ev('''(()=>{db.settings.sale=normSaleSettings({def:'Cardmarket',margin:30,platforms:[{id:'cm',name:'Cardmarket',pct:5,fix:0,ship:1.2},{id:'v',name:'Vinted',pct:0,fix:0,ship:3}]});
          db.cards=[normCard({id:'a',game:'ygo',name:'Gigaplant',set:'Prova',rarity:'Rare',qty:3,buy:2,sell:7})];
          db.sales=[normSale({id:'old',date:today(),qty:1,unit:3,platform:'Cardmarket',fee:.15,shipOut:1.2,cost:1,snap:snapOf(db.cards[0])})];save();go('sales')})()''')
        check(ev("platByName('Cardmarket').ship")==0 and ev("platByName('Vinted').ship")==3,f'{tag}: impostazioni, spedizione azzerata solo per Cardmarket')
        ev("sellForm('a')"); g.wait_for_selector('#x_plat'); vis=lambda q: g.locator(q).is_visible()
        check(not vis('#x_shipIn') and not vis('#x_shipOut') and vis('#x_cmnote') and vis('#x_status'),f'{tag}: campi spedizione nascosti')
        check('Spedizione pagata' not in g.inner_text('#x_sum') and '4,65' in g.inner_text('#x_sum'),f'{tag}: 7 - 0,35 - 2 = 4,65')
        check(ev("$('#x_buyer').offsetWidth")>120,f'{tag}: campo acquirente leggibile')
        g.wait_for_timeout(500); g.screenshot(path=f'{SHOTS}/cardmarket_{tag}.png')
        g.select_option('#x_plat','Vinted'); check(vis('#x_shipOut') and g.input_value('#x_shipOut')=='3' and not vis('#x_cmnote'),f'{tag}: Vinted come prima')
        g.select_option('#x_plat','Cardmarket'); g.click('[data-act=sellSave]'); x=ev("db.sales[db.sales.length-1]")
        check(x['shipOut']==0 and x['shipIn']==0 and x['fee']==0.35 and ev("db.orders.length")==1 and ev("db.orders[0].status")=='da_spedire',f'{tag}: salvata, ordine da spedire')
        ev("sellForm(null,'old')"); g.wait_for_timeout(100)
        if g.locator('#x_shipOut').count(): check(vis('#x_shipOut') and g.input_value('#x_shipOut')=='1,2',f'{tag}: vendita vecchia, spedizione visibile e non cambiata di nascosto')
        else: check(False,f'{tag}: modulo vecchia vendita non aperto')
        c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
