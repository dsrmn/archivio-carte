import os, sys, json, re
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
from cloudmock import Cloud
# Home, archivio (tabella, filtri, scorrimento), annunci, acquirenti, cerco, espansioni, ricerca tollerante, tastiera
fails=[]; errs=[]; cq=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def B(i, exp, code, name, num, rar, ver=''):
    return {'ct_blueprint': i, 'game': 'Yu-Gi-Oh!', 'category': 'Yu-Gi-Oh! Singles', 'expansion': exp, 'expansion_code': code, 'name': name, 'version': ver, 'rarity': rar, 'number': num, 'image_url': '', 'cm_ids': [i + 5000]}
CAT = [B(1,'Structure Deck: Albaz Strike','sdaz','Fallen of Albaz','001','Ultra Rare'), B(2,'Structure Deck: Albaz Strike','sdaz','Albion the Branded Dragon','012','Super Rare'), B(3,'Structure Deck: Albaz Strike','sdaz','Branded Fusion','024','Common'),
       B(4,'Legend of Blue Eyes','lob','Blue-Eyes White Dragon','001','Ultra Rare'), B(5,'Legend of Blue Eyes','lob','Dark Magician','005','Ultra Rare'), B(6,'Legend of Blue Eyes','lob','Dark Magician','005','Secret Rare'), B(7,'Legend of Blue Eyes','lob','Raigeki','053','Super Rare'), B(8,'Legend of Blue Eyes','lob','Pot of Greed','119','Rare')]
def catalog(r):
    q = parse_qs(urlparse(r.request.url).query); cq.append(q); rows = CAT
    hay = lambda x: ' '.join([x['name'], x['expansion'], x['number'], x['rarity']]).lower()
    for t in q.get('search', []): rows = [x for x in rows if t[6:-1] in hay(x)]
    for a in q.get('and', []):
        for m in re.findall(r'or\(search\.like\."\*(.*?)\*",expansion_code\.ilike\."(.*?)"\)', a): rows = [x for x in rows if m[0] in hay(x) or x['expansion_code'] == m[1]]
    if 'expansion' in q: ex = re.findall(r'"((?:[^"\\]|\\.)*)"', q['expansion'][0]); rows = [x for x in rows if x['expansion'] in ex]
    if 'ct_blueprint' in q: rows = [x for x in rows if x['ct_blueprint'] == int(q['ct_blueprint'][0][3:])]
    off = int(q.get('offset', ['0'])[0]); r.fulfill(status=200, content_type='application/json', body=json.dumps(rows[off:off + int(q.get('limit', ['1000'])[0])]))
cloud = Cloud()
def router(r):
    u = r.request.url
    if u.startswith('file:'): return r.continue_()
    if '/rest/v1/catalog' in u: return catalog(r)
    if 'db.ygoprodeck.com' in u: return r.fulfill(status=200, content_type='application/json', body=json.dumps({'data': [{'name': 'Drago Bianco Occhi Blu', 'name_en': 'Blue-Eyes White Dragon'}]}) if 'drago' in u.lower() else '{"error":"x"}')
    cloud.handle(r)
    try: r.abort()
    except Exception: pass
SEED = '''(() => { const g = n => normCard(n); db.cards = [];
 const N = ['Blue-Eyes White Dragon','Dark Magician','Ash Blossom & Joyous Spring','Pot of Greed','Raigeki'];
 for(let i=0;i<400;i++) db.cards.push(g({id:'k'+i, game:'ygo', name:N[i%5]+(i<5?'':' '+i), set:i<5?'Legend of Blue Eyes':'Set '+(i%9), code:i<5?['001','005','','119',''][i]:'E'+i, ct:i===1?6:null, rarity:i===4?'':i===1?'Ultra Rare':'Rare', lang:'IT', qty:1+i%3, buy:1, sell:i%10===0?2.5:null, img:'', added:1000+i, updated:1}));
 db.cards.splice(4,1); db.cards.push(g({id:'k4',game:'ygo',name:'Pot of Greed',set:'Legend of Blue Eyes',qty:2,lang:'IT',added:1004,updated:1})); db.cards.push(g({id:'pk', game:'pkm', name:'Pokémon Flabébé', set:'Évolution', code:'12', rarity:'Rare', qty:1}));
 db.orders = [normOrder({id:'o1',platform:'Cardmarket',date:'2026-12-01',buyer:'Mario Rossi',status:'consegnato'}), normOrder({id:'o2',platform:'Vinted',date:'2026-12-10',buyer:'mario  rossi',status:'da_spedire'}), normOrder({id:'o3',platform:'Vinted',date:'2026-11-10',buyer:'Anna',status:'consegnato'})];
 const s = (id,o,u,q,x={}) => normSale({id, cardId:null, order:o, date:orderById(o)?orderById(o).date:'2026-10-02', qty:q, unit:u, cost:1, platform:orderById(o)?orderById(o).platform:'Di persona', snap:{name:'Raigeki',game:'ygo',set:'Legend of Blue Eyes'}, ...x});
 db.sales = [s('a','o1',10,1), s('b','o2',5,2), s('c','o3',3,1), s('d','',4,1,{notes:'x · Acquirente: Luca B · y'})];
 db.lots = [normLot({id:'L',desc:'Lotto prova',date:'2026-12-01',total:20})]; db.cards[7].lot='L'; db.cards[8].lot='L'; save(); render(); })()'''
def run(vp, tag):
    mob = vp['width'] < 500; ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob, locale='it-IT', permissions=['clipboard-read', 'clipboard-write'], timezone_id='Europe/Rome')
    ctx.route('**/*', router); pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(f'{tag} {e}')); pg.goto(APP); ev = pg.evaluate; ev(SEED)
    ok = lambda c, m: check(c, f'{tag}: {m}')
    # Home
    ok('Da fare' in pg.inner_text('#view') and '1 ordine da spedire' in pg.inner_text('#view'), 'Home: cose da fare')
    ok(ev("document.querySelectorAll('.mbars button').length") == 12, 'Home: 12 mesi')
    ev("ui.homeP='y'; render()"); ok(ev("$('.fig.main b').textContent") == ev("moneyS(aggregate(String(new Date().getFullYear()),'').net)"), 'Home: guadagno dell\'anno uguale ai registri')
    pg.click('.fig.main'); ok(ev("ui.view==='sales' && ui.reg.month===0"), 'Home: la cifra apre i registri dell\'anno'); ev("ui.homeP='m'; go('home')")
    n = ev("document.querySelectorAll('.todo .alert').length"); pg.click('.hidex >> nth=0'); ok(ev("document.querySelectorAll('.todo .alert').length") == n - 1 and 'avviso nascosto' in pg.inner_text('.todo'), 'Home: avviso nascosto')
    pg.click('[data-act=alShow]'); ok(ev("document.querySelectorAll('.todo .alert').length") == n, 'Home: avvisi di nuovo visibili')
    # Archivio: ricerca
    q = lambda t: ev("t => { ui.f = emptyF(); ui.f.q = t; const r = filtered().length; return [r, !!ui.near]; }", t)
    ok(q('blue eyes white')[0] > 0 and q('dragon blue')[0] > 0, 'ricerca: parole in qualsiasi ordine e senza trattino')
    ok(q('flabebe evolution') == [1, False], 'ricerca: accenti ignorati')
    ok(q('raigheki')[1] and q('raigheki')[0] > 0 and q('drak magician')[1], 'ricerca: errori di battitura, avvisando')
    ok(q('zzzzqqq') == [0, False], 'ricerca: niente risultati inventati')
    ev("ui.f = emptyF(); ui.archPage='cards'; ui.group=false; go('arch')")
    if mob: pg.click('.toolbar [data-act=toggleF]')
    pg.select_option('[data-f=miss]', 'rarity'); ok(pg.inner_text('#count').startswith('1 carta'), 'filtro: senza rarità')
    if mob: ev("ui.filtersOpen=false; rerenderArch()")
    ok('Senza rarità' in pg.inner_text('.fchips'), 'filtro attivo mostrato'); pg.click('.fchip'); ok(ev("ui.f.miss===''") and pg.query_selector('.fchips') is None, 'filtro tolto con un tocco')
    # scorrimento continuo
    pg.click('.modes [data-val=grid]'); a = ev("document.querySelectorAll('.rbox .tile').length"); ev("window.first = $('.rbox .tile'); scrollTo(0, document.body.scrollHeight)"); pg.wait_for_function(f"document.querySelectorAll('.rbox .tile').length > {a}")
    ok(ev("first.isConnected"), 'scorrendo si aggiungono carte senza ridisegnare le altre')
    pg.wait_for_function("(scrollTo(0, document.body.scrollHeight), document.querySelectorAll('.rbox .tile').length === 401)", timeout=15000); ok(pg.query_selector('#results .more') is None, 'arrivato in fondo')
    # scheda: avanti e indietro
    ev("scrollTo(0,0)"); ids = ev("RES.ids.slice(0,3)"); ev(f"showCard('{ids[0]}')"); pg.click('[data-act=cardGo][data-d="1"]'); ok(ev("topModal()._cardId") == ids[1] and ev("modals.length") == 1, 'scheda: carta successiva')
    if not mob: pg.keyboard.press('ArrowRight'); ok(ev("topModal()._cardId") == ids[2], 'freccia destra'); pg.keyboard.press('ArrowLeft')
    pg.click('[data-act=cardGo][data-d="-1"]'); ok(pg.is_disabled('[data-act=cardGo][data-d="-1"]'), 'prima carta: niente “precedente”'); ev("closeAll()")
    # tabella
    pg.click('.modes [data-val=table]'); inp = '[data-psell] >> nth=0'; cid = ev("$('[data-psell]').dataset.psell"); pg.fill(inp, '7,5'); pg.press(inp, 'Enter'); ok(ev(f"db.cards.find(c=>c.id==='{cid}').sell") == 7.5 and ev("document.activeElement === $$('[data-psell]')[1]"), 'tabella: prezzo scritto e riga dopo')
    ok(pg.input_value(inp) == '7,50' and ev("modals.length") == 0, 'tabella: scrivere il prezzo non apre la scheda')
    pg.fill(inp, 'abc'); pg.press(inp, 'Enter'); ok(ev(f"db.cards.find(c=>c.id==='{cid}').sell") == 7.5, 'tabella: prezzo sbagliato rifiutato')
    ev("$('[data-act=sortBy][data-a=sell_desc]').click()"); ok(ev("filtered()[0].sell") == 7.5, 'tabella: ordina toccando la colonna'); ev("$('[data-act=sortBy][data-a=sell_desc]').click()"); ok(ev("ui.sort") == 'sell_asc', 'tabella: ordine inverso')
    ev("ui.sort='added_desc'"); pg.reload(); pg.wait_for_function("db.cards.length>0"); ok(ev("ui.mode") == 'table', 'vista ricordata'); ev("ui.mode='grid'; go('arch')")
    # Annulla
    ev("showCard('k9')"); pg.click('.mf details.menu > summary'); pg.click('.mf [data-act=del]'); pg.click('[data-r="1"]'); pg.wait_for_function("!db.cards.some(c=>c.id==='k9')"); pg.click('#toast .tact'); ok(ev("db.cards.some(c=>c.id==='k9')"), 'Annulla dopo aver eliminato una carta')
    # annunci
    ev("adOpen(['k1'])"); t = pg.input_value('#ad_title'); body = pg.input_value('#ad_body'); ok(t.startswith('Dark Magician Ultra Rare Legend of Blue Eyes') and len(t) <= 100 and 'Lingua : Italiano 🇮🇹' in body and 'Rarità : Ultra Rara' in body and 'Near Mint' in body and '#yugioh' in body, 'annuncio di una carta')
    pg.fill('#ad_price', '4,50'); pg.check('#ad_mark'); pg.fill('#ad_end', 'Spedisco il lunedì.'); ok('Spedisco il lunedì.' in pg.input_value('#ad_body'), 'frase finale nel testo')
    pg.click('.mf [data-act=adCopy]'); pg.wait_for_function("db.cards.find(c=>c.id==='k1').plat==='Vinted'"); ok(ev("(c=>c.status==='sale' && c.sell===4.5)(db.cards.find(c=>c.id==='k1'))") and ev("navigator.clipboard.readText()") == pg.input_value('#ad_body'), 'testo copiato e carta segnata in vendita su Vinted')
    if SHOTS != '/tmp': pg.screenshot(path=f'{SHOTS}/nov_{tag}_ad.png')
    ev("closeAll(); adOpen(db.cards.slice(0,12).map(c=>c.id))"); ok('Lotto ' in pg.input_value('#ad_title') and len(pg.input_value('#ad_title')) <= 100 and pg.input_value('#ad_body').count('•') == 12 and 'Spedisco il lunedì.' in pg.input_value('#ad_body'), 'annuncio di più carte, frase ricordata')
    pg.uncheck('#ad_pr'); ok('€' not in pg.input_value('#ad_body'), 'senza prezzi singoli'); pg.click('#ad_kind [data-k=msg]'); ok('#yugioh' not in pg.input_value('#ad_body') and not pg.is_visible('#ad_title'), 'versione messaggio')
    ev("closeAll(); lotOpen('L')"); pg.click('[data-act=adLot]'); ok(pg.input_value('#ad_body').count('•') == 2, 'annuncio del lotto'); ev("closeAll()")
    # acquirenti
    ev("ui.reg.page='buy'; go('sales')"); bl = ev("buyersList().map(b=>[b.name,b.n,b.copies,b.rev])"); ok(sorted(bl) == [['Anna',1,1,3],['Luca B',1,1,4],['Mario Rossi',2,3,20]], f'acquirenti: nomi uniti e totali {bl}')
    pg.click('.brow >> nth=0'); ok('Mario Rossi' in pg.inner_text('.mwrap') and '20,00' in pg.inner_text('.mwrap'), 'scheda acquirente'); pg.click('.mwrap [data-act=ordOpen] >> nth=0'); pg.wait_for_timeout(100); ok(ev("modals.length") == 1, 'dall\'acquirente all\'ordine'); ev("closeAll()")
    pg.fill('#buyQ', 'ann'); pg.wait_for_function("$$('.brow').length===1"); ok(ev("document.activeElement.id") == 'buyQ', 'cerca acquirente senza perdere il cursore')
    # cerco
    ev("closeAll(); ui.archPage='wish'; go('arch')"); pg.click('[data-act=wishPaste]'); pg.fill('#wp_t', '2x Ash Blossom & Joyous Spring | Maximum Crisis | 5 €\n- Umbreon VMAX (max 90€)\nRaigeki'); pg.click('#wp_go')
    w = ev("db.cards.filter(c=>c.status==='wish').map(c=>[c.name,c.set,c.qty,c.sell])"); ok(w == [['Ash Blossom & Joyous Spring','Maximum Crisis',2,5],['Umbreon VMAX','',1,90],['Raigeki','',1,None]], f'lista incollata {w}')
    ok('ne hai già' in pg.inner_text('#view') and 'max 5,00' in pg.inner_text('#view').replace('\xa0', ' '), 'cerco: prezzo massimo e copie che hai')
    ok('max 5,00' in ev("wishText(wishList())").replace('\xa0', ' '), 'cerco come testo'); pg.screenshot(path=f'{SHOTS}/nov_{tag}_cerco.png')
    pg.click('.wrow:has-text("Umbreon") [data-act=wishGot]'); ok(pg.input_value('#f_sell') == '' and pg.input_value('#f_status') == 'coll', 'trovata: modulo pronto'); pg.fill('#f_buy', '80'); pg.click('.mf [data-act=fSave]'); pg.wait_for_function("!$('#f_buy')"); ev("closeAll()"); ok(ev("(c=>c.status==='coll'&&c.buy===80&&c.sell===null)(db.cards.find(c=>c.name==='Umbreon VMAX'))"), 'trovata: in collezione')
    # catalogo: accesso
    ev("sbSession = {access_token:'h." + "eyJzdWIiOiJ1In0" + ".s', expires_at: Date.now()/1000+9999}; sbToken = async () => 'tok'; 0")
    S = lambda t, g='ygo': ev("([g,t]) => searchOnline(g, splitLang(t).text, '').then(r => ({n:r.map(x=>x.name+'|'+x.rarity), note:r.note||''}))", [g, t])
    ok(S('dark magician')['n'] == ['Dark Magician|Ultra Rare', 'Dark Magician|Secret Rare'], 'catalogo: ricerca normale')
    ok(len(S('sdaz')['n']) == 3 and S('SDAZ-IT012')['n'] == ['Albion the Branded Dragon|Super Rare'] and S('albion sdaz')['n'] == ['Albion the Branded Dragon|Super Rare'], 'catalogo: sigla dell\'espansione e codice completo')
    ok(S('dark magician segreta')['n'] == ['Dark Magician|Secret Rare'], 'catalogo: rarità in italiano')
    r = S('drago bianco'); ok(r['n'] == ['Blue-Eyes White Dragon|Ultra Rare'] and 'inglese' in r['note'], 'catalogo: nome italiano')
    r = S('raigheki'); ok(r['n'] == ['Raigeki|Super Rare'] and 'più simili' in r['note'], f'catalogo: errore di battitura {r}')
    ok(S('xqzwk')['n'] == [], 'catalogo: niente risultati a caso')
    ev("closeAll(); formCard(null, {game:'ygo'})"); pg.fill('#f_name', 'dark magician giapponese'); pg.click('#f_sbtn'); pg.wait_for_function("$('#f_lang').value==='JP'"); ok(True, 'la lingua scritta nel nome va nel suo campo'); pg.wait_for_function("!$('#f_sbtn').disabled", timeout=20000); ev("closeAll()")
    # espansioni
    ev("ui.archPage='sets'; ui.setQ=''; go('arch')"); pg.wait_for_selector('.setcard'); pg.click('[data-act=setCalc]'); pg.wait_for_function("!ui.setBusy && SETTOT['ygo|Legend of Blue Eyes']", timeout=15000)
    ok(ev("SETTOT['ygo|Legend of Blue Eyes'].n") == 4 and '3 carte su 4' in pg.inner_text('.setcard:has-text("Legend of Blue Eyes")'), 'espansioni: totale dal catalogo')
    pg.click('.setcard:has-text("Legend of Blue Eyes")'); pg.wait_for_selector('.setcard.big'); ok('3 carte su 4' in pg.inner_text('.setcard.big') and pg.text_content('#so_b .cards .nm') == 'Raigeki', 'espansione: 3 su 4, manca Raigeki (anche con numero mancante)')
    pg.screenshot(path=f'{SHOTS}/nov_{tag}_set.png')
    pg.click('#so_b .tile'); pg.click('[data-sv=wish]'); pg.wait_for_function("db.cards.some(c=>c.status==='wish'&&c.name==='Raigeki'&&c.set==='Legend of Blue Eyes'&&c.ct===7)"); ok('CERCO' in pg.text_content('#so_b'), 'espansione: aggiunta a quelle che cerco')
    pg.click('#so_b .tile'); pg.click('[data-sv=add]'); pg.wait_for_selector('#f_name'); ok(pg.input_value('#f_name') == 'Raigeki' and pg.input_value('#f_rarity') == 'Super Rare', 'espansione: modulo già compilato'); pg.click('.mf [data-act=fSave]:not([data-again])'); pg.wait_for_function("modals.length===1 && $('.setcard.big') && $('.setcard.big').innerText.includes('4 carte su 4')"); ok(True, 'espansione completata'); ev("closeAll()")
    # tastiera
    if not mob:
        ev("go('home'); document.activeElement.blur()"); pg.keyboard.press('2'); ok(ev("ui.view") == 'arch', 'tasto 2: Archivio'); pg.keyboard.press('n'); ok(pg.is_visible('#f_name'), 'tasto N: nuova carta'); pg.keyboard.press('n'); ok(ev("modals.length") == 1, 'dentro un modulo i tasti scrivono'); ev("closeAll()")
        ev("document.activeElement.blur()"); pg.keyboard.press('?'); ok('Scorciatoie' in pg.inner_text('.mwrap'), 'tasto ?: elenco'); [pg.keyboard.press('Tab') for _ in range(4)]; ok(ev("topModal().contains(document.activeElement)"), 'Tab resta nella finestra'); pg.keyboard.press('Escape')
        n = ev("db.cards.length"); ev("db.cards.pop(); save(); render(); document.activeElement.blur()"); pg.keyboard.press('Control+z'); ok(ev("db.cards.length") == n, 'Ctrl+Z annulla')
    for v in ('home','arch','store','org','sales','data'):
        ev(f"go('{v}')"); check(ev("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, f'{tag}: {v} non sborda')
    for pgn in ('sets','wish'): ev(f"ui.archPage='{pgn}'; go('arch')"); check(ev("document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, f'{tag}: {pgn} non sborda')
    ctx.close()
with sync_playwright() as p:
    b = p.chromium.launch(); run({'width':1280,'height':850}, 'pc'); run({'width':390,'height':844}, 'tel'); b.close()
print('errors', errs); print('FAILS', len(fails), fails)
