"""Uso di tutti i giorni in pochi tocchi: Vendi sempre a portata, solo i campi che servono, il resto a richiesta."""
import os
from playwright.sync_api import sync_playwright
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
DATI='''(()=>{const C=(id,n,o)=>normCard({id,game:'ygo',name:n,set:'Crimson Crisis',rarity:'Rare',qty:3,buy:1,status:'coll',lang:'IT',cond:'NM',...o});
 db.cards=[C('a','Gigaplant'),C('b','Copy Plant',{qty:1}),C('c','Lonefire Blossom',{game:'pkm',lang:'JP',added:Date.now()+9})];
 db.sales=[normSale({id:'s1',cardId:'a',date:addDays(-1),unit:7,qty:2,cost:1,platform:'IRL contanti',snap:snapOf(db.cards[0])})];save();go('home')})()'''
# orologio della pagina fisso a metà mattina: un giro partito poco prima di mezzanotte faceva diventare "Ieri" "2 giorni fa" a metà test
GIORNO="window.addDays=n=>{const d=new Date();d.setDate(d.getDate()+n);return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')};0"
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag,vp in (('pc',{'width':1280,'height':850}),('tel',{'width':390,'height':844}),('mini',{'width':320,'height':568})):
        tel=tag!='pc'; c=b.new_context(viewport=vp,service_workers='block',is_mobile=tel,has_touch=tel,timezone_id='Europe/Rome'); c.clock.install(time='2026-12-15T10:00:00+01:00'); c.route('http**',lambda r:r.abort()); g=c.new_page(); g.set_default_timeout(6000); g.on('pageerror',lambda e:errs.append(str(e))); g.goto(APP); ev=g.evaluate; ev(GIORNO); ev(DATI)
        txt=lambda q='#view': g.inner_text(q).replace('\xa0',' ')
        fuori=lambda: ev("document.documentElement.scrollWidth-innerWidth")
        # Home: la giornata in una frase
        check('Ieri hai venduto 2 carte per 14,00 €' in txt().replace('\n',' '),f'{tag}: la Home racconta l\'ultima giornata'); check(fuori()<=0,f'{tag}: Home non sborda')
        # barra: Vendi c'è sempre, Backup sul telefono sta nella nuvoletta
        check(g.is_visible('#tabs .navsell')==tel and g.is_visible('.sellbtn')!=tel and g.is_visible('#tabs [data-v=data]')!=tel,f'{tag}: barra giusta'); check(g.locator('#tabs button:visible').count()==5,f'{tag}: cinque voci')
        # vendita: si apre da qualsiasi sezione, pochi campi
        ev("go('store')"); g.click('#tabs .navsell' if tel else '.sellbtn'); t=txt('.mwrap'); check('Vendute di recente' in t and t.index('Gigaplant')<t.index('Copy Plant'),f'{tag}: prima le carte vendute da poco')
        g.click('#unlist .lrow:has-text("Gigaplant")'); check(not g.is_visible('#x_date') and not g.is_visible('#x_fees') and g.is_visible('#x_unit') and g.is_visible('.pchip >> nth=0'),f'{tag}: solo prezzo, copie e dove')
        check(g.is_visible('[data-act=xLast]') and '7,00' in txt('[data-act=xLast]'),f'{tag}: ricorda l\'ultimo prezzo'); g.click('[data-act=xLast]'); check(g.input_value('#x_unit').replace('.',',') in ('7','7,00'),f'{tag}: un tocco e lo riempie')
        g.click('.pchip:has-text("IRL PayPal")'); check(ev("$('#x_plat').value")=='IRL PayPal' and g.get_attribute('.pchip:has-text("IRL PayPal")','aria-pressed')=='true',f'{tag}: piattaforma con un tocco')
        g.click('[data-act=xQty][data-d="1"]'); check(ev("$('#x_qty').value")=='2',f'{tag}: due copie'); check('+12,00 €' in txt('#x_sum'),f'{tag}: guadagno in una riga')
        ev("$('#x_date').value=addDays(-3)"); g.screenshot(path=f'{SHOTS}/facile_vendi_{tag}.png'); g.click('[data-act=sellAgain]'); g.wait_for_selector('#unq')
        s=ev("db.sales[db.sales.length-1]"); check(s['platform']=='IRL PayPal' and s['qty']==2 and s['unit']==7 and s['date']==ev("addDays(-3)") and ev("db.cards[0].qty")==1,f'{tag}: vendita registrata')
        g.click('#unlist .lrow:has-text("Copy Plant")'); check(ev("$('#x_date').value")==ev("addDays(-3)") and ev("$('#x_plat').value")=='IRL PayPal',f'{tag}: la carta dopo parte da stessa data e piattaforma'); check(not g.is_visible('[data-act=xQty] >> nth=0'),f'{tag}: con una copia sola non chiede quante')
        g.wait_for_timeout(260); r=ev("(()=>{const t=$('#toast').getBoundingClientRect(),f=$('.mwrap .mf').getBoundingClientRect();return [$('#toast').children.length,t.bottom<f.top]})()"); check(r[0]>0 and r[1],f'{tag}: l\'avviso non copre i pulsanti {r}')
        g.fill('#x_unit','3,5'); g.click('[data-act=sellSave]'); g.wait_for_timeout(120); check(ev("db.sales.length")==3 and ev("modals.length")==0,f'{tag}: seconda vendita, finestra chiusa')
        # troppe copie: ancora bloccato; in modifica i dettagli sono aperti
        ev("sellForm('a');$('#x_qty').value='9';$('#x_unit').value='1'"); g.click('[data-act=sellSave]'); check(ev("db.sales.length")==3,f'{tag}: più copie di quelle che hai, bloccata'); ev("closeAll();sellForm(null,db.sales[1].id)"); check(g.is_visible('#x_date') and g.locator('[data-act=sellAgain]').count()==0,f'{tag}: modificando si vede tutto'); ev("closeAll()")
        # riquadri: il sito ricorda se li tieni aperti
        ev("sellForm('a')"); g.click('.mwrap details.dmore > summary'); check(g.is_visible('#x_date'),f'{tag}: altri dettagli si aprono'); ev("closeAll();sellForm('a')"); check(g.is_visible('#x_date'),f'{tag}: e restano aperti'); g.click('.mwrap details.dmore > summary'); ev("closeAll()")
        # aggiungere: gioco e lingua dell'ultima carta, campi rari nascosti ma mai persi
        ev("formCard(null)"); check(ev("$('#f_lang').value")=='JP' and not g.is_visible('#f_notes') and g.is_visible('#f_qty'),f'{tag}: modulo corto, parte dall\'ultima lingua'); ev("closeAll();db.cards[2].notes='firmata';formCard(db.cards[2])"); check(ev("$('#f_notes').value")=='firmata',f'{tag}: le note ci sono anche a riquadro chiuso'); g.click('.mf [data-act=fSave]'); g.wait_for_timeout(120); check(ev("db.cards[2].notes")=='firmata',f'{tag}: e restano dopo il salvataggio'); ev("closeAll()")
        # scheda: Vendi in evidenza, Elimina dentro Altro
        ev("go('arch');showCard('a')"); check(g.is_visible('.mf [data-act=sell]') and not g.is_visible('.mf [data-act=del]'),f'{tag}: elimina non è a un tocco'); g.wait_for_timeout(260); g.click('.mf details.menu > summary'); check(g.is_visible('.mf [data-act=del]') and g.is_visible('.mf [data-act=dupCard]'),f'{tag}: Altro'); q=ev("(()=>{const r=$('.mpop').getBoundingClientRect();return [r.left>=0,r.right<=innerWidth,r.top>=0]})()"); check(all(q),f'{tag}: menu tutto dentro lo schermo {q}')
        g.click('.mwrap .mh h2'); check(not g.is_visible('.mf [data-act=del]') and ev("modals.length")==1,f'{tag}: un tocco fuori chiude solo il menu'); ev("closeAll()")
        # contenitori e riordino insieme
        g.click('#tabs button[data-v=store]'); g.click('.subnav [data-act=go][data-v=org]'); check(ev("ui.view")=='org' and 'on' in g.get_attribute('#tabs button[data-v=store]','class'),f'{tag}: Riordina dentro Contenitori')
        # vendite: prima l'elenco per giorni, tabelle a richiesta
        g.click('#tabs button[data-v=sales]'); t=txt(); check('Ieri' in t and '2 carte · 14,00 €' in t and not g.is_visible('.bars'),f'{tag}: giorni con il totale, tabelle chiuse'); g.click('[data-more=tables] > summary'); check(g.is_visible('#view .bars') and g.locator('[data-more=tables] .tbl >> nth=0 >> tr.click').count()<12,f'{tag}: grafico, senza mesi vuoti'); check(fuori()<=0,f'{tag}: Vendite non sborda'); ev("render()"); check(g.is_visible('#view .bars'),f'{tag}: tabelle ancora aperte'); g.screenshot(path=f'{SHOTS}/facile_vendite_{tag}.png')
        # niente vendite: nessuna frase inventata
        ev("db.sales=[];save();go('home')"); check('hai venduto' not in txt(),f'{tag}: senza vendite nessuna frase'); c.close()
    b.close()
print('errors',errs); print('FAILS',len(fails)+len(errs),fails)
