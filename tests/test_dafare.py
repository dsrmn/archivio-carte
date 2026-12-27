import os
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':800}),('tel',{'width':390,'height':800})):
        c=b.new_context(viewport=vp,service_workers='block'); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ev('''(()=>{db.storages=[normStore({id:'r',name:'Raccoglitore prova',type:'binder',pages:10,perPage:9}),normStore({id:'x',name:'Scatola prova',type:'box',capacity:400})];
          const mk=(id,o)=>normCard({id,game:'ygo',name:'Carta '+id,set:'Crimson Crisis',code:'CRMS-'+id,rarity:'Rare',qty:1,buy:1,img:'https://img.test/a.png',loc:{s:'x',sl:200},...o});
          db.cards=[mk('a',{loc:{s:'r',p:4,sl:2}}),mk('b',{loc:{s:'r',p:4,sl:2}}),mk('f',{qty:POCKET_MAX+3,loc:{s:'r',p:6,sl:1}}),mk('d1',{code:'D',name:'Doppia',loc:{s:'x',sl:1}}),mk('d2',{code:'D',name:'Doppia',loc:{s:'x',sl:1}}),mk('u',{loc:{}}),mk('n',{img:'',loc:{s:'x',sl:3}}),mk('w',{img:'',status:'wish',loc:{}}),mk('q',{rarity:'',loc:{s:'x',sl:4}})];
          for(let i=0;i<80;i++) db.cards.push(mk('z'+i,{loc:{s:'x',sl:10+i}}));
          save();go('home')})()''')
        g.wait_for_timeout(200); g.screenshot(path=f'{SHOTS}/dafare_{tag}.png',full_page=True)
        def press(title):
            ev("go('home')"); g.click(f'.todo .alert:has-text("{title}") .spacer b'); g.wait_for_timeout(150)
        def seen(i): return ev("i=>{const e=document.getElementById(i),h=document.querySelector('header');if(!e)return false;const r=e.getBoundingClientRect();return r.top>=h.offsetHeight-1&&r.top<innerHeight-60&&e.classList.contains('spot')}",i)
        press('carte diverse'); check(ev("ui.view")=='org' and seen('orgConf'),f'{tag}: conflitto, porta al riquadro giusto')
        g.wait_for_timeout(100); g.screenshot(path=f'{SHOTS}/dafare_conf_{tag}.png')
        g.click('#orgConf .plink'); g.wait_for_timeout(200); check(ev("ui.view+ui.store.id+ui.store.page")=='storer4' and ev("!!$('.slot.hl')"),f'{tag}: dal conflitto alla tasca')
        press('tasca con pi\u00f9 di'); check(seen('orgFull'),f'{tag}: tasca troppo piena'); g.click('#orgFull .plink'); g.wait_for_timeout(200); check(ev("ui.store.page")==6,f'{tag}: apre la tasca piena')
        press('due volte'); check(seen('orgDup'),f'{tag}: doppie')
        press('senza posto'); check(ev("ui.view+ui.f.loc")=='archnone' and ev("filtered().length")==1,f'{tag}: senza posto, elenco delle carte')
        press('senza immagine'); check(ev("ui.f.miss")=='img' and ev("filtered().length")==2 and not ev("ui.imgJob"),f'{tag}: senza immagine, elenco e nessuna ricerca avviata')
        press('senza rarit'); check(ev("ui.f.miss")=='rarity' and ev("filtered().length")==1,f'{tag}: senza rarit\u00e0')
        ev("go('home')"); g.click('.todo .alert:has-text("senza posto") >> text=Sistema'); g.wait_for_timeout(100); check(seen('orgGo'),f'{tag}: Sistema porta ai pulsanti')
        ev("go('home')"); n=ev("$$('.todo .alert').length"); g.click('.todo .hidex >> nth=0'); check(ev("ui.view")=='home' and ev("$$('.todo .alert').length")==n-1,f'{tag}: la × nasconde soltanto')
        ev("go('home')"); g.locator('.todo .alert').first.locator('.btn').first.click(); check(ev("ui.view")!='home',f'{tag}: i pulsanti funzionano')
        check(ev("document.documentElement.scrollWidth-innerWidth")<=0,f'{tag}: non sborda'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
