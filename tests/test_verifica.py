"""Pagina “Verifica” (carte Yu-Gi-Oh! a zero o in poche copie, sommando ogni rarità) e scheda “Annuncio Vinted” (selezione, quante copie mettere)."""
import json, os, re, urllib.parse
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def K(n, views=1, t='Effect Monster', tcg='2008-01-01', ocg=None, ed=True): return {'name':n,'type':t,'misc_info':[{'views':views,'tcg_date':tcg,'ocg_date':ocg,'formats':['TCG']+(['Edison'] if ed else [])}]}
LISTA=[K('Goyo Guardian',50),K('Raigeki',90),K('Mirror Force',80),K('Ash Blossom & Joyous Spring',99,ed=False),K('Solo Asia',5,tcg=None,ocg='2010-01-01'),K('Sheep Token',70,'Token'),K('Cyber Style',70,'Skill Card'),K('Carta Futura',70,tcg='2099-01-01'),K('???',70),K('Hero Flash!!',3),K('HERO Flash?',2)]+[K(f'Riempitivo {i}',0,ed=i%2==0) for i in range(1200)]
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':360,'height':700})):
        srv={'n':0,'ok':False}; c=b.new_context(viewport=vp,is_mobile=tag=='tel',has_touch=tag=='tel',service_workers='block',permissions=['clipboard-read','clipboard-write'],timezone_id='Europe/Rome')
        c.route(re.compile(r'^https?://'),lambda r:r.abort())
        def api(r):
            u=urllib.parse.unquote(r.request.url)
            if 'misc=' not in u: return r.fulfill(status=200,content_type='application/json',headers={'Access-Control-Allow-Origin':'*'},body=json.dumps({'data':[{'id':7,'name':'Drago Armato Oscuro','name_en':'Dark Armed Dragon'}] if 'language=it' in u else [{'id':7,'name':'Dark Armed Dragon'}]}))
            srv['n']+=1; r.fulfill(status=200,content_type='application/json',headers={'Access-Control-Allow-Origin':'*'},body=json.dumps({'data':LISTA})) if srv['ok'] else r.abort()
        c.route('https://db.ygoprodeck.com/**',api)
        g=c.new_page(); g.set_default_timeout(8000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate
        ok=lambda x,m: check(x,f'{tag}: {m}'); T=lambda q='#view': g.inner_text(q).replace('\xa0',' '); riga=lambda n: g.locator('#chk .edr',has_text=n)
        ev('''(()=>{const C=(id,n,q,o)=>normCard({id,game:'ygo',name:n,qty:q,status:'coll',lang:'IT',...o});db.cards=[C('a','Goyo Guardian',1,{rarity:'Ultra Rare'}),C('b','Goyo Guardian (©2020)',1,{rarity:'Ghost Rare',status:'sale',sell:2}),C('c','Goyo Guardian',5,{status:'sold'}),C('d','Raigeki',2),C('e','Raigeki',3,{lang:'EN',set:'LOB'}),C('f','Mirror Force',4,{game:'pkm'}),C('g','Carta <b>Scritta</b> Male',1),C('h','Moon Token',2)];save();render()})()''')
        g.evaluate("go('arch')"); g.click('#view [data-p=check]'); g.wait_for_selector('[data-act=chkNow]'); ok('controlla la connessione' in T(),'senza rete lo dice, e si può riprovare')
        srv['ok']=True; g.click('[data-act=chkNow]'); g.wait_for_selector('#chk'); n=ev("CHK.list.map(x=>x[0])")
        ok(len(n)==1206 and n[0]=='Ash Blossom & Joyous Spring' and 'Solo Asia' in n and 'Hero Flash!! / HERO Flash?' in n and not {'Sheep Token','Cyber Style','Carta Futura','???'}&set(n),f'elenco: niente token, Skill Card e carte non uscite {len(n)}')
        ok(riga('Goyo').locator('strong').inner_text().startswith('2') and 'poche copie' in riga('Goyo').inner_text(),'rarità diverse sommate, le vendute no')
        ok(riga('Raigeki').count()==0 and 'da verificare' in riga('Mirror Force').inner_text(),'con abbastanza copie non compare; altri giochi non contano; zero = da verificare')
        ok(g.locator('#chk details',has_text='non riconosciuti').count()==1 and ev("chkUnknown()")==[['Carta <b>Scritta</b> Male',1]],'nomi non riconosciuti segnalati, token esclusi')
        g.screenshot(path=f'{SHOTS}/verifica_{tag}.png'); ok(ev("document.documentElement.scrollWidth<=innerWidth"),'non sborda')
        ev("(()=>{window.R0=0;const f=window.viewCheck;window.viewCheck=()=>{R0++;return f()}})()"); g.wait_for_timeout(300); ok(ev('R0')==0,'ferma, la pagina non si ridisegna da sola')
        g.check('#chkDone'); ok('mancante' in riga('Mirror Force').inner_text() and ev("normDb(JSON.parse(JSON.stringify(db))).settings.chkDone")==True,'inventario finito: mancante, e resta salvato')
        ok(ev("""(()=>{const m=(b,l,r)=>{const d=x=>normDb({settings:x?{chkDone:true}:{}});return !!mergeDb(d(b),d(l),d(r)).db.settings.chkDone};return [m(0,1,0),m(0,0,1),m(1,0,1),m(1,1,0),m(1,1,1)]})()""")==[True,True,False,False,True],'spunta unita fra due dispositivi')
        g.select_option('#chkLow','2'); ok(riga('Goyo').count()==0,'soglia a scelta'); g.select_option('#chkLow','3')
        g.check('#chkEd'); ok(riga('Ash Blossom').count()==0 and riga('Goyo').count()==1,'solo Edison'); g.uncheck('#chkEd')
        g.click('[data-k=few]'); ok(g.locator('#chk .edr').count()==1,'solo poche'); g.click('[data-k=low]'); ok(g.locator('#chk .edr').count()==100,'elenco a pezzi'); g.click('[data-act=chkMore]'); ok(g.locator('#chk .edr').count()==300,'mostra altre')
        g.click('#chkQ'); g.keyboard.type('mirror f'); g.wait_for_function("document.querySelectorAll('#chk .edr').length===1"); ok(ev("document.activeElement.id")=='chkQ','ricerca, il cursore resta nella casella')
        riga('Mirror').locator('[data-act=chkWish]').click(); ok(g.input_value('#f_name')=='Mirror Force','Cerco apre la scheda già con il nome'); ev("closeAll()")
        g.fill('#chkQ','goyo'); g.wait_for_selector('[data-act=chkSee]'); g.click('[data-act=chkSee]'); ok(ev("ui.archPage")=='cards' and '2 copie' in T('#count'),'Vedi mostra le copie in archivio')
        k=srv['n']; g.reload(); ev("ui.archPage='check';go('arch')"); g.wait_for_selector('#chk'); g.wait_for_timeout(200); ok(srv['n']==k,'elenco tenuto sul dispositivo')
        # Annuncio Vinted
        ev("ui.group=false"); g.click('[data-act=adStart]'); ok(g.locator('#adHint').count()==1 and g.is_disabled('.selbar [data-act=adSel]') and g.locator('.selbar button').count()==1,'scheda annuncio: selezione subito attiva')
        g.screenshot(path=f'{SHOTS}/annuncio_{tag}.png'); ok(ev("document.documentElement.scrollWidth<=innerWidth"),'scheda annuncio non sborda')
        tocca=lambda i: ev(f"document.querySelector('#results [data-id={i}]').click()"); val=lambda i: g.input_value(f'[data-adq={i}]')
        tocca('d'); ok(val('d')=='2' and 'Ne hai 2' in T('.modal'),'toccando una carta chiede quante copie'); g.fill('[data-adq=d]','7'); ok('In archivio ne hai 2' in T('.modal .over'),'più copie di quelle che ho: avvisa e basta'); g.screenshot(path=f'{SHOTS}/quantita_{tag}.png'); g.click('[data-act=adPickOk]')
        ok(ev("document.querySelector('#results [data-id=d] .ck').textContent")=='×7' and '1 selezionata · 7 copie' in T('.selbar'),'quantità sulla carta e nel totale'); tocca('d'); ok(val('d')=='7','ritoccandola si cambia'); g.click('[data-d="-1"]'); ok(val('d')=='6','meno uno'); g.click('[data-off]'); ok(ev("ui.sel.size")==0 and g.is_disabled('.selbar [data-act=adSel]'),'Togli')
        tocca('d'); g.click('.modal .x'); ok(ev("ui.sel.size")==0,'chiudendo senza confermare non aggiunge')
        for i in ('d','e'): tocca(i); g.click('[data-act=adPickOk]')
        g.click('.selbar [data-act=adSel]'); ok('Lotto 5 carte' in g.input_value('#ad_title'),'annuncio dalle carte scelte')
        g.click('#ad_qs summary'); g.fill('[data-adq=e]','1'); ok('Lotto 3 carte' in g.input_value('#ad_title') and '• 2× Raigeki' in g.input_value('#ad_body') and '• Raigeki' in g.input_value('#ad_body'),'solo una parte delle copie')
        g.fill('[data-adq=d]','0'); ok('Raigeki LOB EN' in g.input_value('#ad_title') and 'più copie' not in g.input_value('#ad_body'),'zero copie: carta tolta'); g.screenshot(path=f'{SHOTS}/annuncio2_{tag}.png')
        g.fill('[data-adq=e]','9'); ok('Vendibili anche più copie' in g.input_value('#ad_body') and ev("(()=>{const w=topModal(),n=db.cards.length;return [adText(w._ad).n,n]})()")[0]==9,'quantità a piacere anche nell\'annuncio'); g.fill('[data-adq=e]','1')
        g.check('#ad_mark'); g.fill('#ad_price','3'); g.click('.mf [data-act=adCopy]'); g.wait_for_function("db.cards.some(c=>c.plat==='Vinted')")
        ok(ev("db.cards.filter(c=>c.name==='Raigeki').map(c=>[c.qty,c.status,c.sell]).sort()")==[[1,'sale',3],[2,'coll',None],[2,'coll',None]],'in vendita solo la copia scelta, le altre restano in collezione'); ok(g.input_value('#ad_body').startswith('Nome : Raigeki'),'il testo resta quello')
        # testo come lo vuole dsr: nome italiano, lingua con la bandiera, rarità in italiano, frase finale
        ev("closeAll();db.cards.push(normCard({id:'dad',game:'ygo',name:'Dark Armed Dragon (©2020)',lang:'EN-US',rarity:'Ultra Rare',qty:3,sell:9}));adOpen(['dad'])"); g.wait_for_function("$('#ad_body').value.includes('Oscuro')"); t=g.input_value('#ad_body')
        ok(t.startswith('Nome : Drago Armato Oscuro\nLingua : American 🇺🇸\nRarità : Ultra Rara\n') and '\n\nVendibili anche più copie\n\nSe hai necessità di altre carte per Edison, Redu, Hat o Tengu format scrivimi in dm :)' in t,f'annuncio nel formato chiesto {t!r}')
        ok(g.input_value('#ad_title').startswith('Drago Armato Oscuro / Dark Armed Dragon'),'titolo con i due nomi'); g.uncheck('#ad_it'); ok('Nome : Dark Armed Dragon\n' in g.input_value('#ad_body') and ev("PREF.adIt")==False,'nome inglese a scelta'); g.check('#ad_it')
        ev("closeAll();adOpen(['dad','d'])"); ok('• 3× Drago Armato Oscuro · Ultra Rara · EN-US 🇺🇸 · NM' in g.input_value('#ad_body'),'bandiera anche negli annunci di più carte')
        # segnando in vendita più copie di quelle in archivio, l'archivio resta com'è
        ev("closeAll();db.cards.push(normCard({id:'ov',game:'ygo',name:'Sangan',qty:2}));adOpen(['ov'],'',{ov:5})"); g.check('#ad_mark'); g.click('.mf [data-act=adCopy]'); g.wait_for_function("db.cards.find(c=>c.id==='ov').plat==='Vinted'"); ok(ev("db.cards.filter(c=>c.name==='Sangan').map(c=>c.qty)")==[2],'in vendita mai più copie di quelle che ho')
        # caselle raggruppate: una quantità per versione
        ev("closeAll();db.cards.push(normCard({id:'g1',game:'ygo',name:'Gruppo',set:'S',rarity:'Rare',qty:2,lang:'IT',added:9e12}),normCard({id:'g2',game:'ygo',name:'Gruppo',set:'S',rarity:'Rare',qty:1,lang:'EN',added:9e12}));ui.group=true;ui.sel.clear();ui.adQ={};rerenderArch()"); g.locator('#results [data-act=grp]',has_text='Gruppo').click(); ok(g.locator('.modal [data-adq]').count()==2,'gruppo: una riga per versione'); g.fill('[data-adq=g2]','0'); g.click('[data-act=adPickOk]'); ok(ev("[...ui.sel]")==['g1'] and '×2' in g.locator('#results .sel .ck').inner_text(),'gruppo scelto in parte')
        ev("closeAll()"); g.click('[data-act=selMode]'); ok(g.locator('#adHint').count()==0 and g.locator('.selbar').count()==0,'Fine chiude la selezione'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
