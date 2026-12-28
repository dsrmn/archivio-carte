import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
from cloudmock import Cloud
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cloud = Cloud()
ATOK = 'L'*32; STOK = 'S'*32
ALB = {'mode':'album', 'title':'Gli album di Roman', 'whatsapp':None, 'telegram':'@roman_tcg',
  'albums':[{'id':'b1','name':'Album Edison','game':'ygo','pages':65,'perPage':12},{'id':'b2','name':'Album VaultX Verde','game':'pkm','pages':32,'perPage':12}],
  'pockets':[{'s':'b1','p':1,'sl':1,'game':'ygo','name':'Blackwing - Kalut the Moon Shadow','set':'Raging Battle','rarity':'Common','code':'RGBT-EN002','img':None,'qty':30,'conds':['NM','EX'],'langs':['EN','EN-US'],'foil':False,'ed1':True},
             {'s':'b1','p':1,'sl':5,'game':'ygo','name':'Dark Magician','set':'LOB','rarity':'Ultra Rare','code':None,'img':None,'qty':1,'conds':['GD'],'langs':['EN'],'foil':False,'ed1':False},
             {'s':'b1','p':3,'sl':12,'game':'ygo','name':'Pot of Greed','set':'LOB','rarity':'Rare','code':None,'img':None,'qty':2,'conds':['NM'],'langs':['IT'],'foil':False,'ed1':False},
             {'s':'b2','p':1,'sl':2,'game':'pkm','name':'Mew ex','set':'151','rarity':'Double Rare','code':None,'img':None,'qty':1,'conds':['NM'],'langs':['IT'],'foil':True,'ed1':False}]}
state = {'links': [{'token':STOK,'title':'Negozio','whatsapp':None,'telegram':None,'show_location':False,'only_sale':False,'mode':'shop','created_at':'2026-12-01T10:00:00Z'}], 'posts': []}
def J(r, code, body): return r.fulfill(status=code, content_type='application/json', body=json.dumps(body))
def router(r):
    u = r.request.url; m = r.request.method
    if u.startswith('file:'): return r.continue_()
    if '/rest/v1/rpc/guest_albums' in u:
        tok = json.loads(r.request.post_data)['p_token']
        if tok == ATOK: return J(r, 200, ALB)
        if tok == STOK: return J(r, 200, {'mode':'shop','albums':[],'pockets':[]})
        return J(r, 200, None)
    if '/rest/v1/rpc/guest_stock2' in u: return J(r, 200, [{'card_id':'c1','game':'ygo','expansion':'LOB','name':'Dark Magician','rarity':'Ultra Rare','image_url':None,'qty':1,'conditions':'GD','languages':'EN','locations':None,'foil':False}])
    if '/rest/v1/rpc/guest_info' in u: return J(r, 200, [{'title':'Negozio','whatsapp':None,'telegram':None}])
    if '/rest/v1/share_links' in u:
        if m == 'GET': return J(r, 200, state['links'])
        if m == 'POST': row = json.loads(r.request.post_data); row['created_at'] = '2026-12-14T10:00:00Z'; state['links'].append(row); state['posts'].append(row); return J(r, 201, [row])
        if m == 'PATCH':
            t = u.split('token=eq.')[1]; [x.update(json.loads(r.request.post_data)) for x in state['links'] if x['token'] == t]; return J(r, 200, [])
        if m == 'DELETE':
            mode = u.split('mode=eq.')[1] if 'mode=eq.' in u else None
            state['links'] = [x for x in state['links'] if mode and x['mode'] != mode]; return J(r, 200, [])
    if '/rest/v1/vetrina_requests' in u: return J(r, 200, [])
    if '/auth/v1/token' in u or '/rest/v1/archivio' in u: return cloud.handle(r)
    r.abort()
with sync_playwright() as p:
    b = p.chromium.launch()
    for vp, tag in (({'width':390,'height':844}, 'mob'), ({'width':1280,'height':850}, 'desk')):
        ctx = b.new_context(viewport=vp, is_mobile=vp['width'] < 500, has_touch=vp['width'] < 500); ctx.route('**/*', router)
        pg = ctx.new_page(); pg.set_default_timeout(8000); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(APP + '#/vetrina/' + ATOK); pg.wait_for_selector('text=Gli album di Roman')
        t = pg.inner_text('#view')
        check('2 album' in t and '4 carte' in t and '34 copie' in t, f'{tag}: album summary')
        check(pg.query_selector('#gcart') is None and pg.is_hidden('#tabs'), f'{tag}: no cart, no app navigation')
        check('pagina 1 di 3' in t and len(pg.query_selector_all('#gabinder .slot')) == 12 and len(pg.query_selector_all('#gabinder .slot.full')) == 2, f'{tag}: page 1 with 12 pockets, 2 cards')
        check('×30' in pg.inner_text('#gabinder'), f'{tag}: copies shown')
        check('€' not in t, f'{tag}: no prices')
        check(pg.query_selector('a[href="https://t.me/roman_tcg"]') is not None, f'{tag}: contact')
        pg.click('#gabinder .slot.full >> nth=0'); pg.wait_for_selector('.mwrap')
        mt = pg.inner_text('.mwrap')
        check('Kalut' in mt and '30 copie' in mt and 'pagina 1' in mt and 'RGBT-EN002' in mt and len(pg.query_selector_all('.mwrap svg.flag')) == 2, f'{tag}: card detail')
        pg.click('.mh [data-act=close]')
        pg.click('[data-act=gaPage][data-d="1"]'); check('pagina 2 di 3' in pg.inner_text('#view') and not pg.query_selector('#gabinder .slot.full'), f'{tag}: next page (empty pockets)')
        if tag == 'mob':
            box = pg.query_selector('#gabinder').bounding_box()
            pg.evaluate("""([x,y])=>{ const b=document.querySelector('#gabinder'); const t=(tp,cx)=>{ const tc=new Touch({identifier:1,target:b,clientX:cx,clientY:y}); b.dispatchEvent(new TouchEvent(tp,{touches:tp==='touchend'?[]:[tc],changedTouches:[tc],bubbles:true})); }; t('touchstart',x+250); t('touchend',x+40); }""", [box['x'], box['y'] + 100])
            check('pagina 3 di 3' in pg.inner_text('#view'), f'{tag}: swipe turns page')
        else:
            pg.keyboard.press('ArrowRight'); check('pagina 3 di 3' in pg.inner_text('#view'), f'{tag}: arrow key turns page')
        pg.click('[data-act=gaAlbum][data-i="1"]'); check('Album VaultX Verde' in pg.inner_text('.pager') and 'pagina 1 di 1' in pg.inner_text('.pager'), f'{tag}: switch album')
        pg.fill('#gaq', 'pot greed'); pg.wait_for_timeout(100)
        check(len(pg.query_selector_all('.gafound .srow')) == 1 and 'pag. 3' in pg.inner_text('.gafound'), f'{tag}: search finds page')
        check(pg.evaluate("document.activeElement && document.activeElement.id") == 'gaq', f'{tag}: search keeps focus')
        pg.click('.gafound .srow'); check('Album Edison' in pg.inner_text('.pager') and 'pagina 3' in pg.inner_text('.pager') and pg.query_selector('#gabinder .slot.hl') is not None, f'{tag}: jump to card')
        check(pg.evaluate("document.documentElement.scrollWidth <= innerWidth"), f'{tag}: no overflow')
        pg.screenshot(path=f'/tmp/album_{tag}.png')
        # shop link still works
        pg.close(); pg = ctx.new_page(); pg.goto(APP + '#/vetrina/' + STOK); pg.wait_for_selector('#gcart'); pg.wait_for_selector('#view >> text=Dark Magician')
        check(pg.query_selector('#gcart') is not None and 'Dark Magician' in pg.inner_text('#view'), f'{tag}: shop link unchanged')
        ctx.close()
    # owner
    ctx2 = b.new_context(viewport={'width':1280,'height':850}); ctx2.route('**/*', router)
    o = ctx2.new_page(); o.set_default_timeout(8000); o.on('pageerror', lambda e: errs.append(str(e)))
    o.goto(APP); o.click('text=Carica dati di esempio')
    o.click('[data-act=sbLoginOpen] >> nth=0'); o.fill('#sb_email', 'x@y.it'); o.fill('#sb_pw', 'good'); o.click('#sb_go'); o.wait_for_timeout(400); o.click('.mwrap button:has-text("Caricalo in questo account")') if o.is_visible('.mwrap button:has-text("Caricalo in questo account")') else None
    o.wait_for_function("sync.status==='ok' && V.loaded")
    o.evaluate("ui.reg.page='vet'; go('sales')")
    o.wait_for_selector('[data-act=vaNew]')
    t = o.inner_text('#view')
    check('Link degli album' in t and 'Raccoglitore Yu' in t, f'owner: album panel lists binders')
    o.click('[data-act=vaNew]'); o.wait_for_selector('#va_url')
    row = state['posts'][-1]
    check(row['mode'] == 'album' and len(row['token']) >= 24 and o.input_value('#va_url').endswith('#/vetrina/' + row['token']), 'owner: album link created')
    check(o.query_selector('#v_url') is not None and any(x['mode'] == 'shop' for x in state['links']), 'owner: shop link kept')
    o.fill('#va_title', 'Gli album di Roman'); o.click('[data-act=vaSave]'); o.wait_for_timeout(200)
    check([x for x in state['links'] if x['mode'] == 'album'][0]['title'] == 'Gli album di Roman', 'owner: title saved')
    o.click('[data-act=vaOff]'); o.click('.mwrap .btn.danger'); o.wait_for_timeout(200)
    check(not any(x['mode'] == 'album' for x in state['links']) and any(x['mode'] == 'shop' for x in state['links']) and o.query_selector('[data-act=vaNew]') is not None, 'owner: album link off, shop untouched')
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
