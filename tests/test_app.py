import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
import json, sys, re
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti

URL = APP
errors = []
fails = []

def check(cond, msg):
    if not cond:
        fails.append(msg); print('FAIL:', msg)
    else:
        print('ok  :', msg)

YGO = {"data":[{"name":"Dark Magician","card_sets":[{"set_name":"Legend of Blue Eyes White Dragon","set_code":"LOB-005","set_rarity":"Ultra Rare"},{"set_name":"Starter Deck: Yugi","set_code":"SDY-006","set_rarity":"Ultra Rare"}],"card_images":[{"image_url":"https://images.example/dm.jpg","image_url_small":"https://images.example/dm_s.jpg"}]},{"name":"Dark Magician Girl","card_sets":[{"set_name":"Magician's Force","set_code":"MFC-000","set_rarity":"Secret Rare"}],"card_images":[{"image_url":"https://images.example/dmg.jpg","image_url_small":"https://images.example/dmg_s.jpg"}]}]}
PKM = {"data":[{"id":"sv3-125","name":"Charizard ex","number":"125","rarity":"Double Rare","set":{"name":"Obsidian Flames","printedTotal":197},"images":{"small":"https://images.example/cz.png","large":"https://images.example/czl.png"}}]}

CAT = [
 {"ct_blueprint":259161,"expansion":"25th Anniversary Tin: Dueling Heroes","expansion_code":"tn23","name":"Dark Magician","version":"Quarter Century Secret Rare","rarity":"Quarter Century Secret Rare","number":"001","image_url":"https://www.cardtrader.com/uploads/blueprints/image/259161/qc.jpg","cm_ids":[111]},
 {"ct_blueprint":67628,"expansion":"Booster Pack Tin","expansion_code":"bpt","name":"Dark Magician","version":"Secret Rare | BPT-001 | 2002 Collectors Tin","rarity":"Secret Rare","number":"001sec","image_url":"https://www.cardtrader.com/uploads/blueprints/image/67628/bpt.jpg","cm_ids":[]},
 {"ct_blueprint":1,"expansion":"Legend of Blue Eyes White Dragon","expansion_code":"lob","name":"Dark Magician","version":"Ultra Rare","rarity":"Ultra Rare","number":"005","image_url":"https://www.cardtrader.com/uploads/blueprints/image/1/lob.jpg","cm_ids":[5]},
 {"ct_blueprint":2,"expansion":"Legend of Blue Eyes White Dragon","expansion_code":"lob","name":"Blue-Eyes White Dragon","version":"Ultra Rare","rarity":"Ultra Rare","number":"001","image_url":"https://www.cardtrader.com/uploads/blueprints/image/2/be.jpg","cm_ids":[6]},
 {"ct_blueprint":3,"expansion":"Magician's Force","expansion_code":"mfc","name":"Dark Magician Girl","version":"Secret Rare","rarity":"Secret Rare","number":"000","image_url":"https://www.cardtrader.com/uploads/blueprints/image/3/dmg.jpg","cm_ids":[]},
 {"ct_blueprint":4,"expansion":"Romance Dawn","expansion_code":"op01","name":"Roronoa Zoro","version":"Leader","rarity":"Leader","number":"OP01-001","image_url":"https://www.cardtrader.com/uploads/blueprints/image/4/zoro.jpg","cm_ids":[]},
 {"ct_blueprint":5,"expansion":"Obsidian Flames","expansion_code":"obf","name":"Charizard ex","version":"Double Rare","rarity":"Double Rare","number":"125","image_url":"https://www.cardtrader.com/uploads/blueprints/image/5/cz.jpg","cm_ids":[]},
]
from urllib.parse import urlparse, parse_qs, unquote
from cloudmock import Cloud, TOKEN
cloud = Cloud()
def route(r):
    u = r.request.url
    if '/auth/v1/token' in u or '/rest/v1/archivio' in u:
        return cloud.handle(r)
    if '/rest/v1/catalog' in u:
        assert r.request.headers.get('authorization') == 'Bearer ' + TOKEN
        q = parse_qs(urlparse(u).query)
        game = q['game'][0][3:]
        terms = [t[5:].strip('*') for t in q.get('search', [])]
        rows = [x for x in CAT if all(t in (x['name']+' '+x['expansion']+' '+x['number']+' '+x['version']).lower() for t in terms)]
        gm = {'Yu-Gi-Oh!':['Dark','Blue','Magician'], 'One Piece':['Roronoa'], 'Pokémon':['Charizard']}
        rows = [x for x in rows if any(x['name'].startswith(k) for k in gm[game])]
        return r.fulfill(status=200, content_type='application/json', body=json.dumps(rows))
    if 'pokemontcg' in u:
        return r.fulfill(status=200, content_type='application/json', body=json.dumps(PKM))
    if u.startswith('file:'):
        return r.continue_()
    return r.fulfill(status=200, content_type='image/svg+xml', body='<svg xmlns="http://www.w3.org/2000/svg" width="63" height="88"><rect width="63" height="88" fill="#345"/></svg>')

def ls(page):
    # nel browser le carte sono salvate senza i campi vuoti: normDb li rimette
    return json.loads(page.evaluate("localStorage.getItem('dsrArchive.v2') ? JSON.stringify(normDb(JSON.parse(localStorage.getItem('dsrArchive.v2')))) : 'null'"))

def run(viewport, tag):
    with sync_playwright() as p:
        b = p.chromium.launch()
        cloud.row = None
        ctx = b.new_context(viewport=viewport, is_mobile=viewport['width'] < 500, has_touch=viewport['width'] < 500)
        page = ctx.new_page()
        page.on('pageerror', lambda e: errors.append(f'[{tag}] pageerror {e}'))
        page.on('console', lambda m: errors.append(f'[{tag}] console {m.text}') if m.type == 'error' and 'net::' not in m.text and 'Failed to load resource' not in m.text else None)
        page.route('**/*', route)
        page.goto(URL)
        check('vuoto' in page.inner_text('#view'), f'{tag}: empty state')
        page.screenshot(path=f'{SHOTS}/{tag}_0_empty.png')
        page.click('text=Carica dati di esempio'); page.evaluate('ui.group=false; saveLocal()')
        d = ls(page)
        check(d and len(d['cards']) == 17 and len(d['sales']) == 4 and len(d['storages']) == 3, f'{tag}: sample loaded')
        txt = page.inner_text('#view')
        check(page.evaluate('homeDate()') in txt, f'{tag}: la Home comincia dalla data di oggi')
        check('tasca con più carte diverse' in txt, f'{tag}: conflict alert shown')
        check('inserit' in txt and 'due volte' in txt, f'{tag}: duplicate alert shown')
        page.screenshot(path=f'{SHOTS}/{tag}_1_home.png', full_page=True)

        # archive
        page.click('#tabs button[data-v=arch]')
        cnt = page.inner_text('#count')
        check(cnt.startswith('13 carte'), f'{tag}: archive count owned (got {cnt})')
        page.screenshot(path=f'{SHOTS}/{tag}_2_arch.png', full_page=True)
        page.fill('#q', 'ash blossom'); page.wait_for_timeout(350)
        check(page.inner_text('#count').startswith('2 carte'), f'{tag}: search works')
        page.fill('#q', ''); page.wait_for_timeout(350)
        if viewport['width'] < 900:
            page.click('.toolbar [data-act=toggleF]')
            check(page.is_visible('#filters'), f'{tag}: filter drawer opens')
        page.click('#filters [data-act=setF][data-val=pkm]')
        check(page.inner_text('#count').startswith('4 carte'), f'{tag}: game filter pkm (got {page.inner_text("#count")})')
        page.select_option('#filters [data-f=status]', 'all')
        check(page.inner_text('#count').startswith('6 carte'), f'{tag}: status all')
        if viewport['width'] < 900:
            check(page.is_visible('#filters'), f'{tag}: drawer stays open after select')
            page.click('#filters [data-act=toggleF]')
        page.click('[data-act=clearAll]') if page.query_selector('[data-act=clearAll]') else None
        page.evaluate("ui.f={q:'',game:'',status:'',set:'',rarity:'',lang:'',cond:'',foil:'',ed:'',loc:''}; render()")
        page.select_option('[data-sort]', 'name_asc')
        first = page.text_content('.cards .tile .nm')
        check(first.startswith('Ash'), f'{tag}: sort name asc first={first}')
        page.click('[data-act=mode][data-val=list]')
        check(page.query_selector('.list .lrow') is not None, f'{tag}: list mode')
        page.screenshot(path=f'{SHOTS}/{tag}_3_list.png', full_page=True)
        page.click('[data-act=mode][data-val=grid]')
        # selection
        page.click('[data-act=selMode]')
        page.click('.cards .tile >> nth=0'); page.click('.cards .tile >> nth=1')
        check('2 selezionate' in page.inner_text('.selbar'), f'{tag}: bulk select')
        page.select_option('#bulkStatus', 'sale')
        d = ls(page)
        check(sum(1 for c in d['cards'] if c['status'] == 'sale') >= 3, f'{tag}: bulk status')
        page.click('[data-act=selMode]')

        # add card with online search (mocked)
        page.click('header [data-act=add]')
        page.click('#f_games [data-val=ygo]')
        page.fill('#f_name', 'dark magician')
        page.click('#f_sbtn')
        page.wait_for_selector('#f_results:has-text("devi accedere")')
        check(True, f'{tag}: ygo search asks login')
        page.click('#f_results [data-act=sbLoginOpen]')
        page.fill('#sb_email', 'x@y.it'); page.fill('#sb_pw', 'wrong'); page.click('#sb_go')
        page.wait_for_selector('#sb_msg:has-text("non corrette")')
        check(True, f'{tag}: wrong password message')
        page.fill('#sb_pw', 'good'); page.click('#sb_go'); page.wait_for_timeout(400); page.click('.mwrap button:has-text("Caricalo in questo account")') if page.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
        page.wait_for_timeout(200)
        check(page.evaluate("!!sbSession && !localStorage.getItem('dsrArchive.sb').includes('good')"), f'{tag}: logged in, password not stored')
        page.click('#f_sbtn')
        page.wait_for_selector('.res')
        names = [e.inner_text() for e in page.query_selector_all('.res > div > b')]
        check(len(names) == 4 and names[0] == 'Dark Magician' and names[-1] == 'Dark Magician Girl', f'{tag}: ct results ranked {names}')
        page.click('.res:has-text("Booster Pack Tin")')
        check(page.input_value('#f_code') == '001sec' and page.input_value('#f_set') == 'Booster Pack Tin' and page.input_value('#f_rarity') == 'Secret Rare', f'{tag}: pick fills set/rarity/code')
        check(page.input_value('#f_img').endswith('/67628/bpt.jpg'), f'{tag}: pick fills exact print image')
        page.select_option('#f_lang', 'IT')
        page.fill('#f_buy', '3,5')
        page.click('[data-act=fFree]')
        check(page.input_value('#f_slot') != '', f'{tag}: first free slot filled')
        page.screenshot(path=f'{SHOTS}/{tag}_4_form.png', full_page=False)
        page.click('.mf [data-act=fSave]:not([data-again])')
        d = ls(page)
        nc = [c for c in d['cards'] if c['code'] == '001sec']
        check(len(nc) == 1 and nc[0]['buy'] == 3.5 and nc[0]['lang'] == 'IT' and nc[0]['loc']['s'] and nc[0]['ct'] == 67628, f'{tag}: card saved with ct id {nc[:1]}')
        # card detail should be closed (new card) -> check no modal
        check(len(page.query_selector_all('.mwrap')) == 0, f'{tag}: modal closed after add')
        # validation: empty name
        page.click('header [data-act=add]')
        page.click('.mf [data-act=fSave]:not([data-again])')
        check(len(page.query_selector_all('.mwrap')) == 1, f'{tag}: empty name blocked')
        # invalid price
        page.fill('#f_name', 'Test Card')
        page.fill('#f_buy', 'abc')
        page.click('.mf [data-act=fSave]:not([data-again])')
        check(len(page.query_selector_all('.mwrap')) == 1, f'{tag}: invalid price blocked')
        page.fill('#f_buy', '')
        page.click('#f_games [data-val=other]')
        check(page.is_disabled('#f_sbtn'), f'{tag}: other-game search disabled')
        page.click('#f_games [data-val=op]')
        check(not page.is_disabled('#f_sbtn'), f'{tag}: OP search enabled')
        # out of range slot
        sid = d['storages'][0]['id']
        page.select_option('#f_store', sid)
        page.fill('#f_page', '999'); page.fill('#f_slot', '1')
        page.click('.mf [data-act=fSave]:not([data-again])')
        check(len(page.query_selector_all('.mwrap')) == 1, f'{tag}: out of range blocked')
        page.fill('#f_page', '2'); page.fill('#f_slot', '1')
        page.click('.mf [data-act=fSave][data-again]')
        page.wait_for_timeout(100)
        check(len(page.query_selector_all('.mwrap')) == 1 and page.input_value('#f_name') == '', f'{tag}: save and add another reopens form')
        check(page.input_value('#f_slot') == '2', f'{tag}: next slot suggested ({page.input_value("#f_slot")})')
        page.click('.mh [data-act=close]')
        # pkm auto image on save
        page.click('header [data-act=add]')
        page.click('#f_games [data-val=pkm]')
        page.fill('#f_name', 'Charizard ex'); page.fill('#f_code', '125/197'); page.fill('#f_set', 'Obsidian Flames'); page.fill('#f_rarity', 'Double Rare')
        page.click('.mf [data-act=fSave]:not([data-again])')
        page.wait_for_function("db.cards.some(c=>c.name==='Charizard ex'&&c.img)", timeout=5000)
        d = ls(page)
        cz = [c for c in d['cards'] if c['name'] == 'Charizard ex' and c['img']]
        check(len(cz) >= 1 and cz[0]['img'].endswith('/5/cz.jpg'), f'{tag}: auto image from catalog for pkm')
        # bulk find: sample Blue-Eyes (set+rarity) should match; Ash Blossom not in catalog -> unsure
        page.evaluate("go('data')")
        page.click('[data-act=findImgs]')
        page.wait_for_function("!ui.imgJob", timeout=15000)
        d = ls(page)
        be = [c for c in d['cards'] if c['name'] == 'Blue-Eyes White Dragon'][0]
        dm = [c for c in d['cards'] if c['name'] == 'Dark Magician' and c['set'].startswith('Legend')][0]
        zo = [c for c in d['cards'] if c['name'] == 'Roronoa Zoro'][0]
        check(be['img'].endswith('/2/be.jpg') and be['ct'] == 2 and be['cm'] == 6, f'{tag}: bulk exact match BEWD')
        check(dm['img'].endswith('/1/lob.jpg'), f'{tag}: bulk picks LOB print, not other DM prints')
        check(zo['img'].endswith('/4/zoro.jpg'), f'{tag}: one piece image')
        ash = [c for c in d['cards'] if c['name'].startswith('Ash')]
        check(all(not c['img'] for c in ash), f'{tag}: no guessed image when not in catalog')

        # detail, qty, edit
        page.click('#tabs button[data-v=arch]')
        page.fill('#q', 'Test Card'); page.wait_for_timeout(350)
        page.click('.cards .tile')
        page.click('[data-act=qty][data-d="1"]')
        check(page.inner_text('.qbox b') == '2', f'{tag}: qty +')
        page.click('.mf [data-act=edit]')
        page.fill('#f_name', 'Test Card Edited')
        page.select_option('#f_status', 'sold')
        page.click('.mf [data-act=fSave]')
        d = ls(page)
        tc = [c for c in d['cards'] if c['name'] == 'Test Card Edited']
        check(len(tc) == 1 and tc[0]['qty'] == 2 and tc[0]['status'] == 'sold' and tc[0]['loc']['s'] is None, f'{tag}: edit saved, sold clears loc')
        check(page.query_selector('.mwrap .detail') is not None, f'{tag}: detail reopened after edit')
        page.click('.mf details.menu > summary'); page.click('.mf [data-act=del]')
        page.click('[data-r="1"]')
        d = ls(page)
        check(not any(c['name'] == 'Test Card Edited' for c in d['cards']), f'{tag}: delete')
        page.fill('#q', ''); page.wait_for_timeout(350)

        # storage
        page.click('#tabs button[data-v=store]')
        page.screenshot(path=f'{SHOTS}/{tag}_5_stores.png', full_page=True)
        page.click('text=Nuovo contenitore')
        page.fill('#s_name', 'Binder Test'); check(page.query_selector('#s_game') is not None, f'{tag}: game field'); page.fill('#s_pages', '2'); page.select_option('#s_per', '4')
        page.click('[data-act=storeSave]')
        d = ls(page)
        check(any(s['name'] == 'Binder Test' and s['perPage'] == 4 for s in d['storages']), f'{tag}: storage created')
        page.click('.scard:has-text("Binder Test")')
        check(len(page.query_selector_all('.binder .slot')) == 4, f'{tag}: binder page 4 slots')
        page.click('.slot[data-act=slotEmpty] >> nth=0')
        page.click('#unlist .lrow >> nth=0')
        d = ls(page)
        bt = [s for s in d['storages'] if s['name'] == 'Binder Test'][0]
        check(any(c['loc']['s'] == bt['id'] for c in d['cards']), f'{tag}: place unplaced card in slot')
        page.click('[data-act=pg][data-d="1"]')
        check('di 2' in page.inner_text('.pager'), f'{tag}: pager')
        page.click('[data-act=pg][data-d="-1"]')
        page.screenshot(path=f'{SHOTS}/{tag}_6_binder.png', full_page=True)
        # show in store from detail
        page.click('.slot.full')
        page.click('[data-act=showInStore]')
        check(page.query_selector('.slot.hl') is not None, f'{tag}: highlight slot')
        # shrink binder -> confirm
        page.click('[data-act=storeEdit]')
        page.fill('#s_pages', '1')
        page.click('[data-act=storeSave]')
        page.wait_for_timeout(100)

        # organizer
        page.evaluate("go('org')")
        page.screenshot(path=f'{SHOTS}/{tag}_7_org.png', full_page=True)
        page.click('[data-act=plan][data-m=full]')
        check(page.query_selector('#planBox') is not None, f'{tag}: plan computed')
        page.screenshot(path=f'{SHOTS}/{tag}_8_plan.png', full_page=True)
        page.click('[data-act=apply]'); page.click('[data-r="1"]')
        d = ls(page)
        # verify: no two owned cards in same slot, order consistent
        occ = {}
        for c in d['cards']:
            l = c['loc']
            if l['s'] and c['status'] in ('coll', 'sale'):
                k = (l['s'], l.get('p'), l['sl'])
                occ.setdefault(k, []).append((c['name'], c['set'], c['rarity']))
        check(all(len(set(v)) == 1 for v in occ.values()), f'{tag}: no conflicts after reorder (one card per pocket)')
        n = page.evaluate("db.cards.filter(c=>placeable(c)&&!validLoc(c)).length")
        check(n == 0, f'{tag}: all placed after reorder ({n})')
        order_ok = page.evaluate("""(()=>{const cmp=multiCmp(['game','set','code']); for(const s of db.storages){ const placed=db.cards.filter(c=>placeable(c)&&validLoc(c)&&c.loc.s===s.id).sort(SORTS.loc.fn); for(let i=1;i<placed.length;i++){ if(cmp(placed[i-1],placed[i])>0) return placed[i-1].name+' > '+placed[i].name } } return 'ok'})()""")
        check(order_ok == 'ok', f'{tag}: order respected ({order_ok})')
        gm = page.evaluate("db.cards.filter(c=>validLoc(c)&&storeById(c.loc.s).game&&storeById(c.loc.s).game!==c.game).map(c=>c.name)")
        check(gm == [], f'{tag}: dedicated-game containers respected {gm}')
        check(page.query_selector('[data-act=undo]') is not None, f'{tag}: undo available')
        # recompute: should be zero moves
        page.click('[data-act=plan][data-m=full]')
        check('Nessuno spostamento necessario' in page.inner_text('#planBox'), f'{tag}: idempotent plan')
        page.click('[data-act=undo]'); page.click('[data-r="1"]')
        conf_after_undo = page.evaluate("conflicts().length")
        check(conf_after_undo >= 0, f'{tag}: undo ran')
        # new-page option
        page.check('[data-oc=newPage]')
        page.click('[data-act=plan][data-m=full]')
        page.click('[data-act=apply]'); page.click('[data-r="1"]')
        np_ok = page.evaluate("""(()=>{const s=db.storages[0]; const cs=db.cards.filter(c=>c.loc.s===s.id&&validLoc(c)).sort(SORTS.loc.fn); let prev=null; for(const c of cs){ const g=c.game+'|'+c.set.toLowerCase(); if(prev&&g!==prev&&c.loc.sl!==1) return 'bad '+c.name; prev=g } return 'ok'})()""")
        check(np_ok == 'ok', f'{tag}: new page per set ({np_ok})')
        # fill mode: add unplaced card then fill
        page.evaluate("db.cards.push(normCard({name:'Zzz New', game:'ygo'})); save(); render()")
        page.click('[data-act=plan][data-m=fill]')
        before = page.evaluate("JSON.stringify(db.cards.filter(c=>c.name!=='Zzz New').map(c=>c.loc))")
        page.click('[data-act=apply]'); page.click('[data-r="1"]')
        after = page.evaluate("JSON.stringify(db.cards.filter(c=>c.name!=='Zzz New').map(c=>c.loc))")
        check(before == after, f'{tag}: fill mode moves nothing else')
        check(page.evaluate("validLoc(db.cards.find(c=>c.name==='Zzz New'))"), f'{tag}: fill mode placed new card')
        # duplicates merge
        dup_before = page.evaluate("duplicates().length")
        if dup_before:
            page.click('[data-act=merge] >> nth=0')
            check(page.evaluate("duplicates().length") == dup_before - 1, f'{tag}: merge duplicates')
        # overflow: target only the tiny box
        page.evaluate("db.storages.push(normStore({id:'tiny',name:'Tiny',type:'box',capacity:1})); ui.org.targets=['tiny']; ui.org.unplaced=true; ui.org.others=true; save(); render()")
        page.click('[data-act=plan][data-m=full]')
        check('non entrano' in page.inner_text('#planBox'), f'{tag}: overflow warning')
        page.click('[data-act=planClose]')
        page.evaluate("ui.org.targets=null; ui.org.others=false; db.storages=db.storages.filter(s=>s.id!=='tiny'); save(); render()")

        # backup round trip
        page.evaluate("go('data')")
        page.click('[data-act=showJson]')
        js = page.input_value('#txtOut')
        page.click('.mh [data-act=close]')
        snapshot = ls(page)
        page.click('[data-act=wipe]'); page.click('[data-r="1"]'); page.wait_for_function('db.cards.length===0')
        check(len(ls(page)['cards']) == 0, f'{tag}: wipe')
        page.click('[data-act=pasteJson]')
        page.fill('#pasteIn', js)
        page.click('[data-act=pasteGo][data-m=replace]')
        page.click('[data-r="1"]')
        d = ls(page)
        check(len(d['cards']) == len(snapshot['cards']) and json.dumps(sorted(c['id'] for c in d['cards'])) == json.dumps(sorted(c['id'] for c in snapshot['cards'])), f'{tag}: json round trip')
        csv = page.evaluate("toCsv()")
        page.evaluate("db=emptyDb(); save(); render()")
        page.click('[data-act=pasteJson]')
        page.fill('#pasteIn', csv)
        page.click('[data-act=pasteGo][data-m=merge]')
        d = ls(page)
        check(len(d['cards']) == len(snapshot['cards']), f'{tag}: csv import count {len(d["cards"])} vs {len(snapshot["cards"])}')
        same = page.evaluate("""(()=>{ return db.cards.filter(c=>c.name==='Blue-Eyes White Dragon')[0] })()""")
        check(same and same['cond'] == 'EX' and same['buy'] == 45 and same['edition'] == 'unl', f'{tag}: csv fields preserved')
        locs_ok = page.evaluate("db.cards.filter(c=>placeable(c)&&validLoc(c)).length")
        check(locs_ok > 0, f'{tag}: csv locations restored ({locs_ok})')
        # bad import
        page.click('[data-act=pasteJson]')
        page.fill('#pasteIn', '{not json')
        page.click('[data-act=pasteGo][data-m=merge]')
        check(len(ls(page)['cards']) == len(snapshot['cards']), f'{tag}: bad import harmless')
        # xss check
        page.evaluate("""db.cards.push(normCard({name:'<img src=x onerror=window.__x=1>', set:'"><script>window.__y=1</script>', game:'ygo', img:'javascript:alert(1)'})); save(); render()""")
        page.click('#tabs button[data-v=arch]')
        page.evaluate("ui.sort='added_desc'; render()")
        page.click('.cards .tile >> nth=0')
        check(page.evaluate("!window.__x && !window.__y"), f'{tag}: no XSS')
        check(page.evaluate("db.cards.at(-1).img") == '', f'{tag}: unsafe img url dropped')
        page.keyboard.press('Escape')
        # reload persistence (prima aspetta che la cronologia del tasto Indietro sia allineata: una ricarica a pochi ms dalla chiusura si annulla)
        page.wait_for_function('!NAV.busy && NAV.d === navDepth()')
        page.reload()
        check(len(ls(page)['cards']) == len(snapshot['cards']) + 1, f'{tag}: persisted after reload')
        page.click('#tabs button[data-v=home]')
        page.screenshot(path=f'{SHOTS}/{tag}_9_home_after.png', full_page=True)
        # horizontal overflow check on each view
        for v in ['home', 'arch', 'store', 'org', 'data']:
            page.evaluate(f"go('{v}')")
            ow = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
            check(ow <= 0, f'{tag}: no horizontal overflow in {v} ({ow})')
        b.close()

run({'width': 1280, 'height': 850}, 'desk')
run({'width': 390, 'height': 844}, 'mob')
print('\nERRORS:', *errors, sep='\n')
print('\nFAILS:', len(fails))
for f in fails: print(' -', f)
