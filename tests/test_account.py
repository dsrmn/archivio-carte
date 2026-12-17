import os, json, base64
from urllib.parse import urlparse, parse_qs
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
def tok(uid): return 'h.' + b64({'sub': uid}) + '.s'
CARD = lambda n: {"id": "c" + n, "game": "ygo", "name": n, "set": "S", "rarity": "C", "qty": 1, "status": "coll", "loc": {"s": None}}
class Multi:
    def __init__(self):
        self.users = {'owner@x.it': ('uid-A', 'pwA123')}
        self.rows = {'uid-A': {'user_id': 'uid-A', 'version': 5, 'data': {'v': 2, 'cards': [CARD('Kalut'), CARD('Dark Magician')], 'storages': [], 'sales': [], 'expenses': [], 'lots': [], 'orders': [], 'settings': {}}}}
    def handle(self, r):
        u = r.request.url; m = r.request.method; J = lambda s, d: r.fulfill(status=s, content_type='application/json', body=json.dumps(d))
        if '/auth/v1/token' in u:
            b = json.loads(r.request.post_data or '{}')
            if 'refresh_token' in b: return J(400, {'error': 'invalid_grant'})
            x = self.users.get(b.get('email'))
            if not x or x[1] != b.get('password'): return J(400, {'error': 'invalid_grant', 'error_description': 'Invalid login credentials'})
            return J(200, {'access_token': tok(x[0]), 'refresh_token': 'RT', 'expires_in': 3600, 'user': {'email': b['email']}})
        if '/auth/v1/signup' in u:
            b = json.loads(r.request.post_data or '{}')
            if b['email'] in self.users: return J(422, {'code': 422, 'error_code': 'user_already_exists', 'msg': 'User already registered'})
            uid = 'uid-' + b['email'].split('@')[0]; self.users[b['email']] = (uid, b['password'])
            if b['email'].startswith('conf'): return J(200, {'id': uid, 'email': b['email']})
            return J(200, {'access_token': tok(uid), 'refresh_token': 'RT', 'expires_in': 3600, 'user': {'email': b['email']}})
        auth = r.request.headers.get('authorization', '')
        uid = json.loads(base64.urlsafe_b64decode(auth.split('.')[1] + '===')).get('sub') if auth.count('.') == 2 else None
        q = parse_qs(urlparse(u).query)
        if '/rest/v1/cards' in u: return J(200, [])
        if '/rest/v1/archivio' in u:
            assert q['user_id'][0] == 'eq.' + uid if 'user_id' in q else True
            row = self.rows.get(uid); sel = q.get('select', ['*'])[0]
            out = lambda row: {k: row[k] for k in sel.split(',')}
            if m == 'GET': return J(200, [out(row)] if row else [])
            if m == 'POST':
                d = json.loads(r.request.post_data); assert d['user_id'] == uid; self.rows[uid] = d; return J(201, [out(d)])
            if m == 'PATCH':
                v = int(q['version'][0][3:])
                if not row or row['version'] != v: return J(200, [])
                row.update(json.loads(r.request.post_data)); return J(200, [out(row)])
        if u.startswith('file:'): return r.continue_()
        return J(200, [])
names = lambda ev: sorted(ev("db.cards.map(c=>c.name)"))
with sync_playwright() as p:
    b=p.chromium.launch()
    for tag, vp in [('desktop', {'width':1280,'height':900}), ('phone', {'width':390,'height':844})]:
        cloud = Multi()
        ctx=b.new_context(viewport=vp, accept_downloads=True); pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/*', cloud.handle)
        pg.goto(APP); pg.wait_for_timeout(400); ev=pg.evaluate
        def login(email, pw):
            ev("sbLoginForm()"); pg.fill('#sb_email', email); pg.fill('#sb_pw', pw); pg.click('#sb_go'); pg.wait_for_timeout(700)
        def signup(email, pw, pw2=None):
            ev("sbLoginForm('up')"); pg.fill('#sb_email', email); pg.fill('#sb_pw', pw); pg.fill('#sb_pw2', pw2 if pw2 is not None else pw); pg.click('#sb_go'); pg.wait_for_timeout(700)
        def logout(choice):
            ev("ui.view='data'; render()") ; pg.click('[data-act=sbLogout]'); pg.wait_for_timeout(200)
            pg.click(f'.mwrap button:has-text("{choice}")'); pg.wait_for_timeout(300)
        # empty archive offers login and signup
        check(pg.query_selector('[data-act=sbSignupOpen]') is not None, f'{tag}: empty archive offers "Crea un account"')
        # owner logs in
        login('owner@x.it', 'pwA123')
        check(names(ev) == ['Dark Magician', 'Kalut'], f'{tag}: owner sees own archive {names(ev)}')
        logout('lascia i dati')
        check(names(ev) == ['Dark Magician', 'Kalut'] and not ev("!!sbSession"), f'{tag}: logout keeping data')
        # validation
        signup('amico@x.it', 'abc')
        check('almeno 6' in pg.inner_text('#sb_msg'), f'{tag}: short password refused')
        pg.fill('#sb_pw', 'segreta1'); pg.fill('#sb_pw2', 'segreta2'); pg.click('#sb_go'); pg.wait_for_timeout(200)
        check('non coincidono' in pg.inner_text('#sb_msg'), f'{tag}: passwords must match')
        ev("while(modals.length) closeModal()")
        signup('owner@x.it', 'qualcosa1')
        check('Esiste già' in pg.inner_text('#sb_msg'), f'{tag}: existing email message')
        ev("while(modals.length) closeModal()")
        # friend signs up on the same device: never sees or receives the owner's cards
        signup('amico@x.it', 'segreta1')
        check(ev("!!sbSession") and pg.query_selector('.mwrap #sb_go') is None, f'{tag}: signup logs in')
        check(names(ev) == [], f'{tag}: friend starts with an empty archive {names(ev)}')
        row = cloud.rows.get('uid-amico')
        check(row is not None and row['data']['cards'] == [], f'{tag}: owner cards not uploaded to friend')
        ev("db.cards.push(normCard({game:'pkm', name:'Pikachu', set:'Base', rarity:'C', qty:1})); save(); syncPush()"); pg.wait_for_timeout(600)
        check([c['name'] for c in cloud.rows['uid-amico']['data']['cards']] == ['Pikachu'], f'{tag}: friend archive saved to friend row')
        check(sorted(c['name'] for c in cloud.rows['uid-A']['data']['cards']) == ['Dark Magician', 'Kalut'], f'{tag}: owner row untouched')
        logout('togli i dati')
        check(names(ev) == [] and not ev("!!sbSession"), f'{tag}: logout removing data')
        login('owner@x.it', 'pwA123')
        check(names(ev) == ['Dark Magician', 'Kalut'], f'{tag}: owner back with own archive {names(ev)}')
        # switch account button
        ev("ui.view='data'; render()"); pg.click('[data-act=sbSwitch]'); pg.wait_for_timeout(200); pg.click('.mwrap button:has-text("lascia i dati")'); pg.wait_for_timeout(300)
        check(pg.query_selector('#sb_email') is not None, f'{tag}: switch opens login')
        pg.fill('#sb_email', 'amico@x.it'); pg.fill('#sb_pw', 'segreta1'); pg.click('#sb_go'); pg.wait_for_timeout(700)
        check(names(ev) == ['Pikachu'], f'{tag}: switched to friend archive {names(ev)}')
        # email confirmation path
        logout('togli i dati')
        signup('conf@x.it', 'segreta1')
        check('mail' in pg.inner_text('#sb_msg') and not ev("!!sbSession"), f'{tag}: confirmation email message')
        ev("while(modals.length) closeModal()")
        # data not tied to any account: asked before uploading
        ev("localStorage.removeItem(SYNC_META); syncLoadMeta(); sync.owner=''; db.cards.push(normCard({game:'ygo', name:'Locale', set:'S', rarity:'C', qty:1})); save(); render()")
        with pg.expect_download() as dl:
            login('owner@x.it', 'pwA123')
            pg.wait_for_selector('.mwrap button:has-text("Inizia da vuoto")'); pg.click('.mwrap button:has-text("Inizia da vuoto")'); pg.wait_for_timeout(700)
        check(dl.value.suggested_filename.endswith('.json'), f'{tag}: backup downloaded before clearing')
        check(names(ev) == ['Dark Magician', 'Kalut'], f'{tag}: unowned data not mixed into account {names(ev)}')
        ow = ev("(()=>{const m=document.querySelector('.mwrap .modal'); return m ? m.scrollWidth-m.clientWidth : 0})()"); check(ow <= 0, f'{tag}: no overflow')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
