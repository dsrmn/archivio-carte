import os, sys, json, base64
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
# Immagini delle stampe giapponesi di Yu-Gi-Oh!: scelta della stampa, controllo prima di applicare, modulo carta, pagina Espansioni
fails=[]; errs=[]; hits=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAIAAAAlC+aJAAAAaElEQVR42u3PQQ0AAAgEIPuX1hz6cbMBAaTT1JkCAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDg08LqIYBATuKmHcAAAAASUVORK5CYII=')
G = lambda *rows: '{{Card gallery|region=EN|\nXXXX-EN001; Altro set; C\n}}\n\n{{Card gallery|region=JP|\n' + '\n'.join(rows) + '\n5D ::NC //extension::jpg\nTF05 ::artwork\n}}\n\n{{Card gallery|region=KR|\nCRMS-KR008; Crimson Crisis; C; UE\n}}'
J = ' //extension::jpg'
CARDS = {
 'Blackwing - Gale the Whirlwind': G('CRMS-JP008; Crimson Crisis; C'+J, 'CRMS-JP008; Crimson Crisis 2-Pack Set; NPR'+J, 'DP11-JP001; Duelist Pack: Crow; R'+J),
 'Icarus Attack': G('EOJ-SP055; Enemy of Justice; C'+J, 'SPTR-JP060; Booster SP: Tribe Force; C', 'SPTR-JP060; Booster SP: Tribe Force; NPR', 'LVP3-JP030; LINK VRAINS Pack 3; C'),
 'Test Tiger': G('EXP1-JP015; Extra Pack; R', 'LVP1-JP009; LINK VRAINS Pack; C'),
 "Gladiator Beast Secutor": G("GLAS-JP024; Gladiator's Assault; NR"+J, 'DE02-JP040; Duelist Edition Volume 2; C'),
 'Inzektor Hornet': G('ORCS-JP022; Order of Chaos; R'+J), 'Treeborn Frog': G('SOI-JP025; Shadow of Infinity; R'+J, '20AP-JP033; 20th Anniversary Pack 1st Wave; NPR'), 'Swap Frog': G('SOVR-JP034; Stardust Overdrive; C', 'RC03-JP003; Rarity Collection Premium Gold Edition; SR, ScR'),
 'Senza Scansione': G('ABCD-JP001; Nuova Era; UR') }
SETS = {'Crimson Crisis (OCG-JP)': '{{Set page header}}\n\n{{Set gallery|\nCRMS-JP001; Turret Warrior; SR'+J+'\nCRMS-JP003; Hyper Synchron'+J+'\nCRMS-JP008; Blackwing - Gale the Whirlwind'+J+'\n}}\n\n==Ultimate Rares==\n{{Set gallery|rarity=UtR|\nCRMS-JP001; Turret Warrior'+J+'\n}}',
 'LINK VRAINS Pack (OCG-JP)': '{{Set gallery|rarity=Common|\nLVP1-JP009; Test Tiger\nLVP1-JP010; Gladiator Beast War Chariot; Super Rare\n}}'}
def handle(r):
    u = r.request.url
    if u.startswith('file:'): return r.continue_()
    if 'img.yugipedia.com' in u:
        hits.append(u)
        return r.abort() if 'SenzaScansione' in u else r.fulfill(status=200, content_type='image/png', body=PNG)
    if 'yugipedia.com/api.php' in u:
        q = parse_qs(urlparse(u).query); hits.append(u)
        if 'srsearch' in q: return r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin':'*'}, body=json.dumps({'query':{'search':[{'title':'Blackwing - Gale the Whirlwind'}]}}))
        pages = {}
        for i, t in enumerate(q['titles'][0].split('|')):
            txt = CARDS.get(t[13:]) if t.startswith('Card Gallery:') else SETS.get(t[19:]) if t.startswith('Set Card Galleries:') else '{{CardTable2\n| jp_sets = \nCRMS-JP008; Crimson Crisis; Common\nCRMS-JP008; Crimson Crisis 2-Pack Set; Normal Parallel Rare\n| kr_sets = x\n}}' if t.startswith('Blackwing') else None
            pages[str(i if txt else -i-1)] = {'title': t, **({'revisions':[{'slots':{'main':{'*':txt}}}]} if txt else {'missing':''})}
        return r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin':'*'}, body=json.dumps({'query':{'pages':pages}}))
    return r.abort()
SEED = '''(() => { db.cards = [
 ['g','Blackwing - Gale the Whirlwind','Crimson Crisis (OCG)','008','Rare',2],['i','Icarus Attack','Booster SP: Tribe Force','','',1],['t','Test Tiger','LINK VRAINS','','',1],['t2','Test Tiger','Extra','','',1],['s',"Gladiator Beast Secutor","Gladiator’s Assault (Japanese)",'024','Common',1],
 ['h','Inzektor Hornet','Order of Chaos (Japanese)','017','Super Rare',1],['f','Treeborn Frog','20th Anniversary Pack 1st Wave','','',1],['w','Swap Frog','Stardust Overdrive (Japanese)','034','Common',3],['n','Senza Scansione','Nuova Era','001','Ultra Rare',1],['z','Carta Ignota','Boh','','Rare',1]
 ].map(([id,name,set,code,rarity,qty],k) => normCard({id, name, set, code, rarity, qty, game:'ygo', lang:'JP', img:'https://www.cardtrader.com/x/'+id+'.jpg', added:k+1, updated:1}));
 db.cards.push(normCard({id:'en', name:'Blackwing - Gale the Whirlwind', set:'Crimson Crisis', code:'008', rarity:'Rare', game:'ygo', lang:'EN', img:'https://www.cardtrader.com/x/en.jpg'})); save(); render(); })()'''
def run(vp, tag):
    ctx = b.new_context(viewport=vp, is_mobile=vp['width']<500, has_touch=vp['width']<500, service_workers='block'); ctx.route('**/*', handle)
    pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(f'{tag} {e}')); pg.goto(APP); ev = pg.evaluate; ok = lambda c, m: check(c, f'{tag}: {m}')
    ok(ev("[ygImg('Blackwing - Gale the Whirlwind','CRMS-JP008','C','','jpg'), ygImg('Blackwing - Gale the Whirlwind','DE03-JP072','SR')]") == ['https://img.yugipedia.com/e/e1/BlackwingGaletheWhirlwind-CRMS-JP-C.jpg','https://img.yugipedia.com/b/be/BlackwingGaletheWhirlwind-DE03-JP-SR.png'], 'indirizzi uguali a quelli veri di Yugipedia')
    ev(SEED); ev("go('home')"); ok('10 carte giapponesi con immagine inglese' in pg.inner_text('#view'), 'la Home le segnala')
    pg.click('[data-act=jpImg]'); pg.wait_for_selector('.jprow'); how = ev("Object.fromEntries(topModal()._jp.map(x=>[x.c.id,[x.how,x.row?x.row.code+' '+x.row.rar:'']]))")
    ok(how['g'] == ['rar','CRMS-JP008 C'] and how['h'] == ['rar','ORCS-JP022 R'], f'rarità occidentale riconosciuta {how["g"]} {how["h"]}')
    ok(how['i'][0] == 'pick' and how['t'] == ['fill','LVP1-JP009 C'] and how['t2'] == ['fill','EXP1-JP015 R'] and how['f'] == ['fill','20AP-JP033 NPR'], 'stampa unica, due rarità, nome di espansione accorciato')
    ok(how['s'] == ['ok','GLAS-JP024 NR'] and how['w'] == ['ok','SOVR-JP034 C'] and how['z'][0] == 'none', 'stampa esatta e carta non trovata')
    ok(ev("db.cards[0].img").endswith('/g.jpg'), 'niente cambia prima di confermare')
    pg.wait_for_timeout(200); pg.screenshot(path=f'{SHOTS}/jp_{tag}.png'); ok(ev("(m=>m.scrollWidth-m.clientWidth)($('.modal',topModal()))") <= 0, 'la finestra non sborda')
    i = ev("topModal()._jp.findIndex(x=>x.c.id==='i')"); pg.click(f'.jppick [data-i="{i}"][data-j="1"]')
    h = ev("topModal()._jp.findIndex(x=>x.c.id==='h')"); pg.uncheck(f'[data-jpf="{h}"]'); w = ev("topModal()._jp.findIndex(x=>x.c.id==='w')"); pg.uncheck(f'[data-jp="{w}"]')
    pg.click('#jp_go'); pg.wait_for_function("!modals.length"); C = ev("Object.fromEntries(db.cards.map(c=>[c.id,[c.img.split('/').pop(),c.rarity,c.code]]))")
    ok(C['g'] == ['BlackwingGaletheWhirlwind-CRMS-JP-C.jpg','Common','008'], f'immagine giusta e rarità corretta {C["g"]}')
    ok(C['i'] == ['IcarusAttack-SPTR-JP-NPR.png','Normal Parallel Rare','SPTR-JP060'], f'stampa scelta a mano {C["i"]}')
    ok(C['h'] == ['InzektorHornet-ORCS-JP-R.jpg','Super Rare','017'], 'solo immagine se togli la spunta ai dati')
    ok(C['w'][0] == 'w.jpg' and C['z'][0] == 'z.jpg' and C['en'][0] == 'en.jpg', 'escluse, non trovate e inglesi restano com\'erano')
    ok(C['n'][0] == 'n.jpg' and '1 scansione non disponibile' in pg.inner_text('#toast'), 'scansione mancante: resta l\'immagine di prima')
    ok(C['s'][1] == 'Common', 'Normal Rare vale come Common'); pg.click('#toast .tact'); ok(ev("db.cards.find(c=>c.id==='g').rarity") == 'Rare', 'Annulla')
    # modulo: ricerca giapponese con immagini, lingua cambiata
    ev("formCard(null,{game:'ygo'})"); pg.fill('#f_name', 'gale the whirlwind'); pg.select_option('#f_lang', 'JP'); pg.click('#f_sbtn'); pg.wait_for_selector('#f_results .res'); ok(pg.get_attribute('#f_results .res >> nth=1 >> img', 'src').endswith('-CRMS-JP-NPR.jpg'), 'ricerca: ogni stampa con la sua immagine')
    pg.click('#f_results .res >> nth=0'); ok(pg.input_value('#f_img').endswith('-CRMS-JP-C.jpg') and pg.input_value('#f_rarity') == 'Common', 'ricerca: stampa scelta'); ev("closeAll()")
    ev("formCard(db.cards.find(c=>c.id==='en'))"); pg.select_option('#f_lang', 'JP'); pg.wait_for_function("$('#f_img').value.endsWith('-CRMS-JP-C.jpg')"); ok('non Rare' in pg.inner_text('#toast') and pg.input_value('#f_rarity') == 'Rare', 'cambio lingua: immagine giapponese e avviso sulla rarità'); ev("closeAll()")
    ev("(async()=>{ window.r = await findImage({game:'ygo',lang:'JP',name:'Swap Frog',set:'Stardust Overdrive (Japanese)',code:'',rarity:''}); })()"); pg.wait_for_function("window.r!==undefined"); ok('SwapFrog-SOVR-JP-C.png' in str(ev("window.r&&window.r.img")) or not ev("!!sbSession"), 'immagine automatica giapponese')
    # espansioni
    ev("ui.archPage='sets'; go('arch')"); ev("setOpen('ygo|Crimson Crisis (OCG)')"); pg.wait_for_selector('.setcard.big'); t = pg.inner_text('.setcard.big'); ok('1 carta su 3' in t, f'espansione giapponese: {t.splitlines()[0]}')
    ev("setDraw(Object.assign(topModal(), {_set:Object.assign(topModal()._set,{tab:'all'})}))"); src = ev("[...document.querySelectorAll('#so_b .tile img')].map(i=>i.src.split('/').pop())"); ok(src == ['TurretWarrior-CRMS-JP-SR.jpg','HyperSynchron-CRMS-JP-C.jpg','BlackwingGaletheWhirlwind-CRMS-JP-C.jpg'], f'espansione: immagini giapponesi {src}')
    ok('2 versioni' in pg.text_content('#so_b'), 'espansione: anche le Ultimate Rare'); pg.screenshot(path=f'{SHOTS}/jp_set_{tag}.png')
    pg.click('#so_b .tile >> nth=0'); pg.check('.vrow >> nth=1 >> input'); pg.click('[data-sv=add]'); pg.wait_for_selector('#f_name'); ok(pg.input_value('#f_lang') == 'JP' and pg.input_value('#f_rarity') == 'Ultimate Rare' and pg.input_value('#f_code') == 'CRMS-JP001' and pg.input_value('#f_img').endswith('-CRMS-JP-UtR.jpg'), 'espansione: aggiungi in giapponese'); ev("closeAll()")
    ev("setOpen('ygo|LINK VRAINS')"); pg.wait_for_selector('.setcard.big'); ok('1 carta su 2' in pg.inner_text('.setcard.big'), 'espansione con nome accorciato'); ev("closeAll()")
    ctx.close()
with sync_playwright() as p:
    b = p.chromium.launch(); run({'width':1280,'height':850}, 'pc'); run({'width':390,'height':844}, 'tel'); b.close()
print('errors', errs); print('FAILS', len(fails), fails)
