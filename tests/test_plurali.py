import os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
# singolare e plurale nei messaggi: niente "1 copie", "1 giorni", "le sue 1 carte"
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(viewport={'width':390,'height':900}); c.route('http**',lambda r:r.abort())
    g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
    check(ev("ageTxt(1)")=='1 giorno' and ev("ageTxt(5)")=='5 giorni' and ev("ageTxt(0)")=='0 giorni',f'giorni: {ev("[ageTxt(0),ageTxt(1),ageTxt(5)]")}')
    check(ev("ageTxt(400)")=='1 anno e 1 mese' and ev("ageTxt(800)")=='2 anni e 2 mesi' and ev("ageTxt(90)")=='3 mesi',f'anni e mesi: {ev("[ageTxt(90),ageTxt(400),ageTxt(800)]")}')
    # eliminazione di un lotto con una sola carta
    ev('''(()=>{db.lots=[normLot({id:'L',desc:'Lotto prova',date:'2026-12-01',total:5})];db.cards=[normCard({id:'a',game:'ygo',name:'A',set:'S',qty:2,status:'coll',lot:'L'})];save();lotDelete('L')})()''')
    g.wait_for_timeout(200); t=g.inner_text('.mwrap')
    check('La sua carta resta' in t and '1 carte' not in t,f'lotto con una carta: {t[:160]!r}')
    ev("closeAll()")
    ev('''(()=>{db.cards.push(normCard({id:'b',game:'ygo',name:'B',set:'S',qty:1,status:'coll',lot:'L'}));save();lotDelete('L')})()''')
    g.wait_for_timeout(200); t=g.inner_text('.mwrap'); check('Le sue 2 carte restano' in t,f'lotto con due carte: {t[:160]!r}')
    ev("closeAll()")
    # vendita di più copie di quante ne hai, con una sola copia
    ev('''(()=>{db.cards=[normCard({id:'s',game:'ygo',name:'S1',set:'S',qty:1,status:'sale',sell:3})];save();sellForm('s')})()''')
    g.wait_for_timeout(200); ev("document.querySelector('#x_qty').value='3'");  # con una copia sola il campo è nascosto: il controllo resta (es. copie cambiate da un altro dispositivo)
    g.fill('#x_unit','2'); g.click('[data-act=sellSave]'); g.wait_for_timeout(200)
    t=g.inner_text('body'); check('Ne hai solo 1.' in t and '1 copie' not in t,'vendita: "Ne hai solo 1"')
    c.close(); b.close()
print('errors',errs); print('FAILS',len(fails),fails)
