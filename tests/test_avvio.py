"""Controllo di avvio: il sito si apre senza errori, come su GitHub Pages, da PC, tablet e telefono.

Serve la cartella del repository con un piccolo server http locale (così funzionano anche
service worker e manifest, che con file:// non partono) e per ogni dimensione dello schermo:
- apre l'app vuota e poi con i dati di esempio, passando da tutte le schede;
- apre il modulo "aggiungi carta", la scheda di una carta e la pagina di un lotto;
- fallisce se compare un errore JavaScript, un errore in console, l'avviso
  "errore di visualizzazione" (render() intercetta le eccezioni e le mostra a schermo),
  un file del sito che non si carica, o se la pagina scorre in orizzontale.
Internet è bloccato: le richieste verso altri siti vengono rifiutate (l'app deve restare in piedi).
"""
import functools, http.server, os, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
fails = []; errs = []
def check(c, m): print(('ok  : ' if c else 'FAIL: ') + m); c or fails.append(m)

# --- i file che il service worker mette in cache devono esistere davvero
sw = open(os.path.join(ROOT, 'sw.js'), encoding='utf-8').read()
files = re.search(r'const FILES = \[(.*?)\]', sw).group(1)
missing = [f for f in re.findall(r'"([^"]+)"', files) if f != './' and not os.path.exists(os.path.join(ROOT, f))]
check(not missing, f'files cached by the service worker exist {missing}')
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
local = [u for u in re.findall(r'<(?:link|script)[^>]+(?:href|src)="([^"#:]+)"', html) if not u.startswith('//')]
check(all(os.path.exists(os.path.join(ROOT, u)) for u in local), f'local files linked by index.html exist {local}')

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}/'

VIEWS = ['home', 'arch', 'store', 'org', 'sales', 'data']
SCREENS = [('pc', {'width': 1280, 'height': 850}, False), ('tablet', {'width': 768, 'height': 1024}, True),
           ('telefono', {'width': 360, 'height': 740}, True), ('iphone', {'width': 390, 'height': 844}, True)]

def route(r):
    u = r.request.url
    return r.continue_() if u.startswith(BASE) else r.abort()

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp, mobile in SCREENS:
        ctx = b.new_context(viewport=vp, is_mobile=mobile, has_touch=mobile, service_workers='allow')
        ctx.route('**/*', route)
        pg = ctx.new_page(); mine = []; bad_files = []
        pg.on('pageerror', lambda e, t=tag: mine.append(f'{t} pageerror: {e}'))
        # gli indirizzi esterni sono bloccati apposta: quegli avvisi del browser non contano
        pg.on('console', lambda m, t=tag: m.type == 'error' and 'Failed to load resource' not in m.text and mine.append(f'{t} console: {m.text}'))
        pg.on('response', lambda r: r.url.startswith(BASE) and r.status >= 400 and bad_files.append(f'{r.status} {r.url[len(BASE):]}'))
        ev = pg.evaluate

        def tour(stage):
            for v in VIEWS:
                ev(f"go('{v}')"); pg.wait_for_timeout(60)
                r = ev("""()=>({crash: !!document.querySelector('#view .alert.bad') && /errore di visualizzazione/.test(document.querySelector('#view').innerText),
                           empty: document.querySelector('#view').innerText.trim().length < 5,
                           ow: document.documentElement.scrollWidth - innerWidth})""")
                check(not r['crash'] and not r['empty'] and r['ow'] <= 0, f'{tag} {stage} {v}: opens without errors {r}')

        pg.goto(BASE + 'index.html'); pg.wait_for_selector('#tabs button')
        check(ev("document.title").strip() != '', f'{tag}: page has a title')
        tour('vuoto')
        if tag == 'pc':
            ok = ev("navigator.serviceWorker ? navigator.serviceWorker.ready.then(r => !!r.active).catch(() => false) : false")
            check(ok, 'service worker starts (offline use)')
            check(ev("fetch('manifest.webmanifest').then(r => r.json()).then(j => !!j.name && !!(j.icons || []).length).catch(() => false)"), 'manifest readable, with name and icon')
        ev("go('home')"); pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(200)
        tour('esempio')
        # modulo nuova carta
        ev("go('arch')"); ev("formCard(null)"); pg.wait_for_selector('#f_name')
        check(pg.query_selector('.mwrap') is not None, f'{tag}: add-card form opens')
        ev("closeAll()")
        # scheda di una carta, del gruppo e di un lotto
        ev("showCard(db.cards[0].id)"); pg.wait_for_timeout(100)
        check(pg.query_selector('.mwrap .detail') is not None, f'{tag}: card sheet opens')
        ev("closeAll()")
        if ev("db.lots.length > 0"):
            ev("lotOpen(db.lots[0].id)"); pg.wait_for_timeout(100)
            r = ev("(document.querySelector('#view').innerText + ' ' + [...document.querySelectorAll('.mwrap')].map(x => x.innerText).join(' '))")
            check('errore di visualizzazione' not in r and len(r.strip()) > 20, f'{tag}: lot page opens')
            ev("closeAll()")
        ev("go('home')")
        check(not bad_files, f'{tag}: every file of the site loads {bad_files}')
        check(not mine, f'{tag}: no JavaScript or console errors {mine[:5]}')
        errs.extend(mine)
        ctx.close()
    b.close()
srv.shutdown()
print('errors', []); print('FAILS', len(fails), fails)
