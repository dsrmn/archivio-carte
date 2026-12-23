import os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
SVG='<svg xmlns="http://www.w3.org/2000/svg" width="60" height="88"><rect width="60" height="88" fill="#d9822b"/><circle cx="30" cy="38" r="18" fill="#fff"/></svg>'
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':700}),('tel',{'width':390,'height':700})):
        c=b.new_context(viewport=vp,service_workers='block'); c.route('http**',lambda r:r.fulfill(content_type='image/svg+xml',body=SVG) if 'img.test' in r.request.url else r.abort()); g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ev('''(()=>{db.storages=[normStore({id:'x',name:'Scatola prova',type:'box',capacity:4000})];db.cards=Array.from({length:70},(_,i)=>normCard({id:'k'+i,game:'ygo',name:'Carta di prova numero '+i,set:'Crimson Crisis',code:'CRMS-0'+i,rarity:'Rare',qty:1+i%3,buy:1,img:i===1?'':'https://img.test/'+i+'.png',loc:{s:'x',sl:i*7+1}}));db.cards.push(normCard({...db.cards[1],id:'t',cond:'EX',img:'https://img.test/t.png'}));save();ui.store.id='x';go('store')})()''')
        g.wait_for_timeout(400); check(ev("$$('.boxr').length")==60 and ev("$$('.boxr .art').length")==60,f'{tag}: ogni posto ha la sua immagine')
        check('/t.png' in ev("viewStoreDetail(storeById('x')).split('lrow boxr')[2]"),f'{tag}: usa l\'immagine di una copia gemella'); check(ev("$$('.boxr')[2].children[0].textContent")=='15',f'{tag}: numero accanto')
        check(ev("(r=>{const b=[...r.children].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect());return b.every((x,i)=>!i||x.left>=b[i-1].right-1)&&b.every(x=>Math.abs((x.top+x.bottom)/2-(b[0].top+b[0].bottom)/2)<6)})($$('.boxr')[2])"),f'{tag}: tutto su una riga'); check(ev("document.documentElement.scrollWidth-innerWidth")<=0,f'{tag}: non sborda')
        g.screenshot(path=f'{SHOTS}/scatola_{tag}.png'); g.click('.boxr >> nth=2'); check(ev("modals.length")==1,f'{tag}: apre la carta'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails),fails)
