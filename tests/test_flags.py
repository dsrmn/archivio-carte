import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':850},'desk'),({'width':390,'height':844},'mob')):
        pg=b.new_page(viewport=vp); pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg.goto(APP); pg.click('text=Carica dati di esempio')
        check(pg.evaluate("LANGS.every(l => FLAG_SVG[l] && FLAG_EMO[l])"), f'{tag}: every language has a flag')
        pg.evaluate("ui.group=false; db.cards.push(normCard({game:'ygo',name:'Flag Test',set:'X',lang:'JP',qty:1})); save()")
        pg.click('#tabs button[data-v=arch]'); pg.fill('#q','flag test'); pg.wait_for_timeout(300)
        check(pg.query_selector('.cards .tile .chip.lang svg.flag') is not None and 'JP' in pg.inner_text('.cards .tile .chip.lang'), f'{tag}: flag next to language on tile')
        w = pg.evaluate("document.querySelector('.cards .tile svg.flag').getBoundingClientRect().width"); check(8 < w < 30, f'{tag}: flag size {w}')
        pg.click('.cards .tile'); check(pg.query_selector('.mwrap svg.flag') is not None, f'{tag}: flag in card detail')
        pg.click('.mh [data-act=close]'); pg.evaluate("ui.group=true; rerenderArch()"); pg.fill('#q',''); pg.wait_for_timeout(300)
        check(len(pg.query_selector_all('.cards svg.flag')) > 3, f'{tag}: flags on grouped tiles')
        pg.click('[data-act=add]') if pg.query_selector('[data-act=add]') else None
        if pg.query_selector('#f_lang'): check('🇮🇹' in pg.inner_text('#f_lang'), f'{tag}: flags in language menu')
        pg.screenshot(path=f'/tmp/{tag}_flags.png')
        pg.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
