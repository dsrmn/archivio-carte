"""Spesa su CardTrader: riquadro in Home, finestra giorno per giorno, lettura al massimo una volta all'ora, solo per il proprietario."""
import base64, json, os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def jwt(u): return 'x.'+base64.urlsafe_b64encode(json.dumps({'sub':u}).encode()).decode().rstrip('=')+'.y'
H={'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'*'}
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':360,'height':700})):
        tel=tag=='tel'; srv={'n':0,'mode':'ok'}
        c=b.new_context(viewport=vp,service_workers='block',is_mobile=tel,has_touch=tel,timezone_id='Europe/Rome'); c.route('http**',lambda r:r.abort())
        # orologio fermo a metà mese: "ieri" e il mese scorso restano prevedibili
        c.clock.install(time='2026-12-15T10:00:00+01:00')
        DAYS={'2026-12-15':{'e':5934,'n':10,'p':1},'2026-12-14':{'e':7056,'n':19,'p':2,'r':352},'2026-12-01':{'e':0,'n':0,'p':0,'s':1100},'2026-11-30':{'e':631,'n':1,'p':1},'2026-09-02':{'e':100000,'n':3,'p':1},'<img src=x onerror=alert(1)>':{'e':9},'2026-12-03':{'e':'<b>','n':-4}}
        def rt(r):
            if r.request.method!='POST': r.fulfill(status=200,headers=H); return
            srv['n']+=1; srv['auth']=r.request.headers.get('authorization','')
            if srv['mode']=='ok': r.fulfill(status=200,content_type='application/json',headers=H,body=json.dumps({'ok':True,'days':DAYS}))
            elif srv['mode']=='403': r.fulfill(status=403,content_type='application/json',headers=H,body='{"error":"no"}')
            elif srv['mode']=='500': r.fulfill(status=500,content_type='application/json',headers=H,body='{"error":"CardTrader /orders: 503"}')
            else: r.abort()
        c.route('**/functions/v1/ct-spese',rt)
        g=c.new_page(); g.set_default_timeout(6000); g.on('pageerror',lambda e:errs.append(str(e))); g.on('dialog',lambda d:(errs.append('dialog '+d.message),d.dismiss())); g.goto(APP); g.click('text=Carica dati di esempio'); ev=g.evaluate
        T=lambda q: g.inner_text(q).replace('\xa0',' ')
        entra=lambda u: ev("t=>{sbSession={access_token:t,refresh_token:'r'+t,expires_at:Date.now()+36e6,email:'a@b.it'};go('home')}",jwt(u))
        ev("go('home')"); g.wait_for_timeout(100); check(g.locator('#ctsCard').count()==0 and srv['n']==0,f'{tag}: senza accesso niente riquadro e nessuna lettura')
        before=ev("JSON.stringify(db)"); entra('u1'); g.wait_for_function("CTS.at>0 && !CTS.busy"); t=T('#ctsCard')
        check('59,34 €' in t and '70,56 €' in t and '10 carte' in t,f'{tag}: oggi e ieri'); check('140,90 €' in t and '6,31 €' in t and '1 carta' in t and 'Dicembre' in t and 'Novembre' in t,f'{tag}: mese con la spedizione e mese scorso {t!r}'); check(srv['auth']=='Bearer '+jwt('u1'),f'{tag}: chiamata con il proprio accesso')
        check(ev("JSON.stringify(db)")==before,f'{tag}: l\'archivio non cambia'); check('140,90' not in T('.money'),f'{tag}: non si somma a Speso in carte')
        ev("go('arch');go('home')"); g.wait_for_timeout(100); check(srv['n']==1,f'{tag}: letta una volta sola')
        ev("CTS.at=CTS.tried=Date.now()-37e5;render()"); g.wait_for_function("Date.now()-CTS.at<9e5 && !CTS.busy"); check(srv['n']==2,f'{tag}: dopo un\'ora si aggiorna da sola')
        # finestra
        g.click('[data-act=ctsOpen]'); g.wait_for_timeout(260); t=T('#ctsBox'); check('Dicembre 2026' in t and '29 carte in 2 giorni' in t and 'già tolti 3,52 € rimborsati' in t and 'spedizioni comprese (11,00 €)' in t,f'{tag}: totale del mese spiegato'); check(t.index('Oggi')<t.index('Ieri')<t.index('1 dicembre') and '2 pagamenti' in t and 'spedizione 11,00 €' in t,f'{tag}: giorni dal più recente'); check(g.locator('#ctsBox .ctsbars i').count()==31 and g.locator('#ctsBox img').count()==0,f'{tag}: un trattino per giorno, dati strani ignorati')
        check(g.is_disabled('[data-act=ctsMonth][data-d="1"]') and ev("document.documentElement.scrollWidth<=innerWidth"),f'{tag}: non si va nel futuro, niente fuori schermo'); g.screenshot(path=f'{SHOTS}/spesa_{tag}.png')
        g.click('[data-act=ctsMonth][data-d="-1"]'); check('Novembre 2026' in T('#ctsBox') and '1 carta in 1 giorno' in T('#ctsBox'),f'{tag}: mese prima'); g.click('[data-act=ctsMonth][data-d="-1"]'); check('Ottobre 2026' in T('#ctsBox') and 'Nessun acquisto in questo mese' in T('#ctsBox'),f'{tag}: mese vuoto')
        g.click('[data-act=ctsMonth][data-d="-1"]'); check(g.is_disabled('[data-act=ctsMonth][data-d="-1"]'),f'{tag}: si ferma al primo acquisto'); g.click('#ctsBox details.dmore > summary'); g.click('#ctsBox [data-ym="2026-12"]'); r=ev("(()=>{const a=$('.ctsnav').getBoundingClientRect(),h=$('.mwrap .mh').getBoundingClientRect();return a.top>=h.bottom-1&&a.bottom<innerHeight})()"); check('Dicembre 2026' in T('.ctsnav') and r,f'{tag}: salto dal riepilogo dei mesi, e si torna in cima')
        # errori: restano le ultime cifre
        srv['mode']='500'; g.click('#ctsBtn button'); g.wait_for_function("!CTS.busy"); check('Non aggiornata (CardTrader /orders: 503)' in T('#ctsWhen') and '59,34 €' in T('#ctsBox') and srv['n']==3,f'{tag}: errore detto, cifre tenute'); check('Spesa CardTrader' in T('#toast'),f'{tag}: avviso')
        srv['mode']='ok'; g.click('#ctsBtn button'); g.wait_for_function("!CTS.busy"); check('Letta oggi alle 10:0' in T('#ctsWhen'),f'{tag}: poi riparte'); ev("closeAll()")
        # dopo una ricarica ci sono subito le cifre dell'ultima lettura
        check('59,34' in ev("(()=>{CTS.days={};CTS.at=0;CTS.uid='';ctsLoad();return ctsOn()&&ctsCard()})()"),f'{tag}: ultima lettura ricordata sul dispositivo')
        # altro account: niente cifre del primo, e se CardTrader non è suo il riquadro sparisce
        srv['mode']='403'; entra('u2'); check('59,34' not in g.inner_text('#view'),f'{tag}: un altro account non vede le cifre'); g.wait_for_function("CTS.no>0 && !CTS.busy"); check(g.locator('#ctsCard').count()==0,f'{tag}: riquadro solo per il proprietario'); n=srv['n']; ev("go('arch');go('home')"); g.wait_for_timeout(100); check(srv['n']==n and g.locator('#ctsCard').count()==0,f'{tag}: e non riprova ogni volta')
        ev("sbLogout()"); check(ev("localStorage.getItem(CTS_KEY)")is None,f'{tag}: uscendo le cifre si cancellano'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
