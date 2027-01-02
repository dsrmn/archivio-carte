# Vendite di persona: contanti e PayPal separati per quelle nuove; quelle già registrate restano “Di persona”, senza richieste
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
        # quelle vecchie restano come sono: nessuna richiesta, in nessuna pagina
        for v in ('home','sales'):
            ev(f"go('{v}')"); g.wait_for_timeout(100); t=g.inner_text('#view'); check('non dicono' not in t and 'contanti o PayPal' not in t and g.locator('#view [data-act=handSplit]').count()==0,f'{tag}: {v}, non chiede contanti o PayPal')
        g.click('[data-more=tables] > summary') if not ev("$('[data-more=tables]').open") else None; t=g.inner_text('#view'); check('Di persona' in t,f'{tag}: nella tabella restano “Di persona”'); check(ev("document.documentElement.scrollWidth-innerWidth")<=0,f'{tag}: non sborda'); g.screenshot(path=f'{SHOTS}/irl_{tag}.png')
        ev("sellForm(null,'s1')"); eq(ev("$('#x_plat').value"),'Di persona',f'{tag}: aprendo una vendita vecchia resta “Di persona”'); g.fill('#x_unit','11'); g.click('[data-act=sellSave]'); g.wait_for_timeout(100); x=ev("db.sales.find(x=>x.id==='s1')"); eq([x['platform'],x['unit'],ev("modals.length")],['Di persona',11,0],f'{tag}: correggo il prezzo e salva senza chiedere altro')
        ev("sellForm(null,'s4')"); g.select_option('#x_plat','IRL contanti'); g.click('[data-act=sellSave]'); g.wait_for_timeout(100); eq(ev("db.sales.find(x=>x.id==='s4').platform"),'IRL contanti',f'{tag}: volendo si cambia a mano dalla singola vendita'); t=g.inner_text('#view'); check('IRL in tutto: 6 vendite' in t,f'{tag}: totale di tutte le vendite di persona')
        ev("ui.reg.page='ord';render()"); check(ev("$$('#view .list .srow').length")==0,f'{tag}: ordini IRL consegnati nascosti')
        # carta ancora segnata “In vendita su: Di persona”: il modulo propone una voce IRL vera, non quella vecchia da dividere
        ev("closeAll();db.cards[1].plat='Di persona';db.cards[0].plat='Vinted';sellForm('b')"); eq(ev("[$('#x_plat').value,[...$('#x_plat').options].map(o=>o.text).includes('Di persona')]"),['IRL PayPal',False],f'{tag}: carta “Di persona” → ultima voce IRL usata')
        ev("closeAll();PREF.plat='Vinted';sellForm('b')"); eq(ev("$('#x_plat').value"),'IRL contanti',f'{tag}: senza una voce IRL usata di recente → la prima')
        ev("closeAll();sellForm('a')"); eq(ev("$('#x_plat').value"),'Vinted',f'{tag}: le altre piattaforme della carta restano'); ev("closeAll()"); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
