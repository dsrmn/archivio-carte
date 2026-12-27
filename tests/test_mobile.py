import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for w in (320, 360, 414):
        ctx=b.new_context(viewport={'width':w,'height':740},is_mobile=True,has_touch=True)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(APP); pg.click('text=Carica dati di esempio'); pg.wait_for_timeout(200)
        for v in ['home','arch','store','org','sales','data']:
            pg.evaluate(f"ui.view='{v}'; render(); scrollTo(0,0)")
            r = pg.evaluate("""()=>({sw:document.documentElement.scrollWidth, tb:document.querySelector('#tabs').getBoundingClientRect().bottom, small:[...document.querySelectorAll('input,select,textarea')].filter(e=>e.offsetParent && parseFloat(getComputedStyle(e).fontSize)<16).length,
               cut:[...document.querySelectorAll('#tabs button')].filter(b=>b.scrollWidth>b.clientWidth+1).length})""")
            check(r['sw'] <= w and abs(r['tb'] - 740) < 2 and r['small'] == 0 and r['cut'] == 0, f'{w} {v}: no overflow, bottom bar, no zoom fields {r}')
        pg.evaluate("ui.view='arch'; render()"); pg.click('.cards .tile'); pg.wait_for_timeout(300)
        m = pg.evaluate("(()=>{const f=document.querySelector('.mwrap .mf').getBoundingClientRect(); const bs=[...document.querySelectorAll('.mwrap .mf .btn')].map(x=>x.getBoundingClientRect()); return {bottom:f.bottom, rows:new Set(bs.map(x=>Math.round(x.top))).size, minH:Math.min(...bs.map(x=>x.height)), art:document.querySelector('.mwrap .detail .art').getBoundingClientRect().width}})()")
        check(m['bottom'] <= 741 and m['rows'] <= 2 and m['minH'] >= 36 and m['art'] <= 172, f'{w}: card sheet buttons tidy and reachable {m}')
        pg.click('.mh [data-act=close]')
        pg.evaluate("toast('prova')") if pg.evaluate("typeof toast==='function'") else None
        pe = pg.evaluate("getComputedStyle(document.querySelector('.toast div')||document.body).pointerEvents") if pg.query_selector('.toast div') else 'none'
        check(pe == 'none', f'{w}: notices do not block taps')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
