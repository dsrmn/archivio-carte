import os
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':1100}),('tel',{'width':390,'height':1500})):
        c=b.new_context(viewport=vp); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ev('''(()=>{const C=(id,o)=>normCard({id,game:'ygo',name:id,set:'S',qty:1,...o});db.lots=[normLot({id:'L',desc:'L',date:'2026-12-01',total:5})];db.settings.sale=defaultSaleSettings();db.settings.sale.platforms=[{id:'p',name:'Prova',pct:10,fix:0,ship:0}];
        db.cards=[C('a',{status:'sale',sell:10,qty:2,buy:4,plat:'Prova'}),C('b',{status:'sale',sell:5,game:'pkm',lot:'L'}),C('c',{status:'sale',qty:3}),C('d',{status:'coll',sell:99}),C('e',{status:'sold',sell:50}),C('f',{status:'wish',sell:70})];save();go('home')})()''')
        v=ev("saleValue()"); check([v[k] for k in ('gross','net','gain','gainQ','qty','priced','miss')]==[25,23,10,2,6,3,3],f'{tag}: conti giusti {v}')
        t=g.inner_text('section.panel:has-text("Valore in vendita")').replace('\xa0',' '); check('25,00 €' in t and '3 copie in vendita sono senza prezzo' in t and '6 copie su 7' in t,f'{tag}: testo'); check(ev("document.documentElement.scrollWidth-innerWidth")<=0,f'{tag}: non sborda')
        # carta senza piattaforma ("—"): commissione della piattaforma predefinita, come quando la vendi
        ev("db.settings.sale.def='Prova'; save(); go('home')"); v=ev("saleValue()"); check(v['net']==22.5 and ev("cardFee(db.cards.find(c=>c.id==='b'),5)")==0.5,f'{tag}: senza piattaforma vale la predefinita {v}')
        ev("db.settings.sale.def=defaultSaleSettings().def; save(); go('home')")
        g.screenshot(path=f'{SHOTS}/valore_{tag}.png'); g.click('text=Vedi le carte'); check(ev("filtered().length")==3,f'{tag}: apre le carte in vendita')
        ev("db.cards=[normCard({id:'u',game:'ygo',name:'u',set:'S',qty:1,status:'sale',sell:2})].concat(db.cards.filter(c=>c.status!=='sale'));save();go('home')"); check('1 copia su ' in g.inner_text('#view'),f'{tag}: singolare')
        ev("db.cards=db.cards.filter(c=>c.status!=='sale');save();go('home')"); check('Valore in vendita' not in g.inner_text('#view'),f'{tag}: niente in vendita, il riquadro non occupa posto'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails),fails)
