"""Service worker senza rete e caratteri del sito.

- i file dei caratteri citati da @font-face in index.html esistono davvero
  (il controllo di avvio guarda solo <link> e <script>);
- con il service worker attivo e la rete staccata l'app si riapre dalla copia salvata;
- senza rete, un file del sito mai salvato (per esempio un font) NON riceve al suo posto
  l'HTML dell'app: la richiesta fallisce come un normale errore di rete.
"""
import functools, http.server, os, re, socketserver, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
fails = []
def check(c, m): print(('ok  : ' if c else 'FAIL: ') + m); c or fails.append(m)

html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
fonts = re.findall(r'url\(([^)"\':]+\.woff2?)\)', html)
check(len(fonts) > 0, f'index.html uses local fonts ({len(fonts)})')
missing = [f for f in fonts if not os.path.exists(os.path.join(ROOT, f))]
check(not missing, f'font files exist {missing}')

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = socketserver.TCPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{srv.server_address[1]}/'

with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(service_workers='allow')
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(BASE) else r.abort())
    pg = ctx.new_page()
    pg.goto(BASE + 'index.html')
    pg.wait_for_function('navigator.serviceWorker && navigator.serviceWorker.ready.then(() => true)')
    pg.reload()   # dopo il primo avvio la pagina è controllata dal service worker
    pg.wait_for_function('!!navigator.serviceWorker.controller', timeout=10000)
    check(pg.evaluate('!!navigator.serviceWorker.controller'), 'page controlled by the service worker')

    # rete staccata davvero: oltre a set_offline (che non tutte le versioni di Playwright
    # applicano al service worker) si spegne anche il server locale
    ctx.set_offline(True); srv.shutdown(); srv.server_close()
    r = pg.evaluate("""async () => { try { const x = await fetch('fonts/mai-salvato.woff2'); return {ok: x.ok, type: x.headers.get('content-type') || ''}; }
                                     catch(e){ return {err: String(e)}; } }""")
    check('err' in r or not r.get('ok'), f'offline: missing file does not get the app HTML {r}')
    pg.reload()
    pg.wait_for_function("typeof go === 'function' && !!document.querySelector('#view')", timeout=10000)
    check(len(pg.evaluate("document.querySelector('#view').innerText").strip()) > 5, 'offline: the app reopens from the saved copy')
    b.close()
print('FAILS', len(fails))
