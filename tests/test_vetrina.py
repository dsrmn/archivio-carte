import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
from cloudmock import Cloud, TOKEN
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cloud = Cloud()
TOK = 'A'*32
state = {'link': {'token': TOK, 'title': 'Le carte di DSR', 'whatsapp': '3331234567', 'telegram': '@dsr_carte', 'show_location': False, 'only_sale': False, 'created_at': '2026-12-01T10:00:00Z'},
         'reqs': [{'id':'r1','name':'Marco','contact':'@marco','note':'spedizione','items':[{'card_id':'x','name':'Dark Magician','expansion':'LOB','rarity':'Ultra Rare','qty':1}],'status':'nuova','created_at':'2026-12-13T09:00:00Z'}],
         'sent': [], 'ct': []}
STOCK = [{'card_id':'c1','game':'ygo','expansion':'LOB','name':'Dark Magician','rarity':'Ultra Rare','image_url':None,'qty':3,'conditions':'EX,NM','languages':'EN','locations':None,'foil':False},
         {'card_id':'c2','game':'pkm','expansion':'151','name':'Mew ex','rarity':'Double Rare','image_url':None,'qty':1,'conditions':'NM','languages':'IT','locations':None,'foil':True}]
def J(r, code, body): return r.fulfill(status=code, content_type='application/json', body=json.dumps(body))
def router(r):
    u = r.request.url; m = r.request.method
    if u.startswith('file:'): return r.continue_()
    if '/rest/v1/rpc/guest_stock2' in u:
        tok = json.loads(r.request.post_data)['p_token']
        return J(r, 200, STOCK if tok == TOK else [])
    if '/rest/v1/rpc/guest_info' in u:
        tok = json.loads(r.request.post_data)['p_token']; L = state['link']
        return J(r, 200, [{'title': L['title'], 'whatsapp': L['whatsapp'], 'telegram': L['telegram']}] if L and tok == L['token'] else [])
    if '/functions/v1/vetrina-richiesta' in u:
        b = json.loads(r.request.post_data); state['sent'].append(b)
        if b['name'] == 'errore': return J(r, 500, {'error': 'Impossibile salvare la richiesta.'})
        return J(r, 200, {'ok': True, 'id': 'n1', 'notified': True})
    if '/functions/v1/ct-archivio' in u:
        b = json.loads(r.request.post_data); state['ct'].append(b)
        assert r.request.headers.get('authorization') == 'Bearer ' + TOKEN
        if b['action'] == 'collega':
            return J(r, 200, {'ok': True, 'dry': b.get('dry', False), 'changes': 1, 'summary': '3 inserzioni lette: 1 da collegare', 'items': [{'name':'Dark Magician','detail':'1× · Near Mint','result':'da collegare'}]})
        return J(r, 200, {'ok': True, 'dry': b.get('dry', False), 'changes': 0, 'summary': '0 ordini CardTrader letti', 'items': []})
    if '/rest/v1/share_links' in u:
        if m == 'GET': return J(r, 200, [state['link']] if state['link'] else [])
        if m == 'PATCH': state['link'].update(json.loads(r.request.post_data)); return J(r, 200, [])
        if m == 'DELETE': state['link'] = None; return J(r, 200, [])
        if m == 'POST': row = json.loads(r.request.post_data); row['created_at'] = '2026-12-13T10:00:00Z'; state['link'] = row; return J(r, 201, [row])
    if '/rest/v1/vetrina_requests' in u:
        q = parse_qs(urlparse(u).query)
        if m == 'GET': return J(r, 200, state['reqs'])
        rid = q.get('id', ['eq.'])[0][3:]
        if m == 'PATCH': [x.update(json.loads(r.request.post_data)) for x in state['reqs'] if x['id'] == rid]; return J(r, 200, [])
        if m == 'DELETE': state['reqs'] = [x for x in state['reqs'] if x['id'] != rid]; return J(r, 200, [])
    if '/auth/v1/token' in u or '/rest/v1/archivio' in u: return cloud.handle(r)
    r.abort()
with sync_playwright() as p:
    b = p.chromium.launch()
    # ---------- pagina pubblica (telefono, senza accesso)
    ctx = b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True); ctx.route('**/*', router)
    pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(APP + '#/vetrina/' + TOK)
    pg.wait_for_selector('text=Le carte di DSR')
    check(pg.is_hidden('#tabs') and pg.is_hidden('#syncBadge'), 'guest: no app navigation')
    check('2 carte e 4 copie' in pg.inner_text('#view'), 'guest: stock summary')
    check(pg.query_selector('a[href^="https://wa.me/393331234567"]') is not None and pg.query_selector('a[href="https://t.me/dsr_carte"]') is not None, 'guest: contacts')
    pg.fill('#gq', 'mew'); pg.wait_for_timeout(350)
    check(pg.inner_text('.count').startswith('1 carta'), 'guest: search')
    pg.fill('#gq', ''); pg.wait_for_timeout(350)
    pg.click('[data-act=gWant][data-id=c1]'); pg.click('[data-act=gWant][data-id=c2]')
    check(pg.inner_text('#gcartn') == '2', 'guest: cart badge')
    pg.click('#gcart')
    pg.click('[data-act=gQty][data-id=c1][data-d="1"]'); pg.click('[data-act=gQty][data-id=c1][data-d="1"]'); pg.click('[data-act=gQty][data-id=c1][data-d="1"]')
    check('3' in pg.inner_text('.mwrap .qbox b >> nth=0'), 'guest: qty capped at availability')
    pg.click('[data-act=gSend][data-via=api]')
    check('nome' in pg.inner_text('#g_err'), 'guest: name required')
    pg.fill('#g_nm', 'errore'); pg.fill('#g_ct', '@x'); pg.click('[data-act=gSend][data-via=api]')
    pg.wait_for_selector('#g_fall:not(.hidden)')
    check('Impossibile salvare' in pg.inner_text('#g_err'), 'guest: server error shown with fallbacks')
    pg.fill('#g_nm', 'Luca'); pg.fill('#g_ct', '@luca'); pg.fill('#g_note', 'grazie'); pg.click('[data-act=gSend][data-via=api]')
    pg.wait_for_selector('text=Richiesta inviata')
    last = state['sent'][-1]
    check(last['token'] == TOK and last['name'] == 'Luca' and sorted((i['card_id'], i['qty']) for i in last['items']) == [('c1', 3), ('c2', 1)], 'guest: request payload')
    check(pg.evaluate("G.want.size") == 0, 'guest: cart emptied after sending')
    pg.screenshot(path=os.path.join(os.environ.get('SHOTS_DIR', '/tmp'), 'vetrina_guest.png'), full_page=True)
    pg.goto(APP + '#/vetrina/' + 'B'*32); pg.wait_for_selector('text=non è più attivo')
    check(True, 'guest: unknown link message')
    # ---------- proprietario
    ctx2 = b.new_context(viewport={'width':1280,'height':850}); ctx2.route('**/*', router)
    o = ctx2.new_page(); o.set_default_timeout(8000); o.on('pageerror', lambda e: errs.append(str(e)))
    o.goto(APP); o.click('text=Carica dati di esempio')
    o.click('[data-act=sbLoginOpen] >> nth=0'); o.fill('#sb_email', 'x@y.it'); o.fill('#sb_pw', 'good'); o.click('#sb_go'); o.wait_for_timeout(400); o.click('.mwrap button:has-text("Caricalo in questo account")') if o.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
    o.wait_for_function("sync.status==='ok' && V.loaded")
    o.click('#tabs button[data-v=home]')
    check('nuova richiesta dalla vetrina' in o.inner_text('#view'), 'owner: home alert for new request')
    o.click('[data-act=goVetrina]')
    check(o.input_value('#v_url').endswith('#/vetrina/' + TOK) and 'Marco' in o.inner_text('#view'), 'owner: link and requests shown')
    o.fill('#v_title', 'Nuovo nome'); o.check('#v_sale'); o.fill('#v_wa', 'abc'); o.click('[data-act=vSave]')
    check(state['link']['title'] == 'Le carte di DSR', 'owner: invalid WhatsApp blocked')
    o.fill('#v_wa', '333 7654321'); o.click('[data-act=vSave]'); o.wait_for_timeout(200)
    check(state['link']['title'] == 'Nuovo nome' and state['link']['only_sale'] is True, 'owner: settings saved')
    o.click('[data-act=vReq][data-s=gestita]'); o.wait_for_timeout(200)
    check(state['reqs'][0]['status'] == 'gestita' and o.evaluate("V.newCount") == 0, 'owner: request handled')
    o.click('[data-act=vNew]'); o.click('[data-r="1"]'); o.wait_for_timeout(200)
    check(state['link']['token'] != TOK and len(state['link']['token']) >= 24 and state['link']['title'] == 'Nuovo nome', 'owner: new link keeps settings')
    o.click('[data-act=vOff]'); o.click('[data-r="1"]'); o.wait_for_timeout(200)
    check(state['link'] is None and 'Crea il link' in o.inner_text('#view'), 'owner: link disabled')
    o.click('[data-act=vNew]'); o.wait_for_timeout(200); check(state['link'] is not None, 'owner: link created')
    # ---------- pannello CardTrader
    o.evaluate("go('data')")
    o.click('[data-act=ctRun][data-a=collega]'); o.wait_for_selector('[data-act=ctApply]')
    check(state['ct'][-1] == {'action': 'collega', 'dry': True} and 'da collegare' in o.inner_text('.mwrap'), 'ct: preview first (dry run)')
    o.click('[data-act=ctApply]'); o.wait_for_function("document.querySelectorAll('.mwrap').length===0")
    check(state['ct'][-1] == {'action': 'collega', 'dry': False}, 'ct: apply after preview')
    o.click('[data-act=ctRun][data-a=vendite]'); o.wait_for_selector('[data-act=ctApply]')
    check(o.is_disabled('[data-act=ctApply]'), 'ct: nothing to apply')
    o.evaluate("closeAll(); ui.reg.page='ord'; go('sales')"); o.wait_for_timeout(100)
    n = len(state['ct']); shown = o.evaluate("ctsOn()"); check(o.locator('#view [data-act=ctRun][data-a=vendite]').count() == (1 if shown else 0), f'orders page: CardTrader import button only for the owner (shown={shown})')
    if shown:
        o.click('#view [data-act=ctRun][data-a=vendite]'); o.wait_for_selector('[data-act=ctApply]')
        check(len(state['ct']) == n + 1 and state['ct'][-1] == {'action': 'vendite', 'dry': True}, 'orders page: preview first')
    o.screenshot(path=os.path.join(os.environ.get('SHOTS_DIR', '/tmp'), 'vetrina_owner.png'), full_page=True)
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
