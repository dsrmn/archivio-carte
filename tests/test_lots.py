import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def run(vp, tag):
  with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500).new_page()
    pg.on('pageerror', lambda e: errs.append(f'{tag} {e}'))
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.set_default_timeout(8000); pg.goto(APP); ev=pg.evaluate; ev('ui.group=false')
    pg.click('#tabs button[data-v=sales]')
    pg.click('[data-act=lotNew]')
    pg.click('[data-act=lotSave]'); check(len(pg.query_selector_all('.mwrap'))==1, f'{tag}: lot needs desc')
    pg.fill('#l_desc','Lotto test'); pg.fill('#l_total','abc'); pg.click('[data-act=lotSave]'); check(len(pg.query_selector_all('.mwrap'))==1, f'{tag}: lot needs valid total')
    pg.fill('#l_total','50'); pg.click('[data-act=lotSave]')
    check(ev("db.lots.length")==1 and pg.query_selector('[data-act=lotBulk]') is not None, f'{tag}: lot created, view opened')
    pg.click('[data-act=lotBulk]')
    pg.fill('#b_text', "3 Dark Magician\n2x Blue-Eyes White Dragon | Legend of Blue Eyes White Dragon | Ultra Rare\nPot of Greed | LOB | Rare | LOB-119\n\n   ")
    check('3 voci' in pg.inner_text('#b_prev') and '6 copie' in pg.inner_text('#b_prev'), f'{tag}: bulk preview {pg.inner_text("#b_prev")!r}')
    pg.select_option('#b_lang','IT'); pg.click('[data-act=lotBulkSave]')
    cs = ev("db.cards")
    check(len(cs)==3 and all(c['lot']==ev('db.lots[0].id') and c['lang']=='IT' and c['buy'] is None for c in cs), f'{tag}: bulk cards in lot')
    dm=[c for c in cs if c['name']=='Dark Magician'][0]; be=[c for c in cs if c['name'].startswith('Blue')][0]; pog=[c for c in cs if c['name']=='Pot of Greed'][0]
    check(dm['qty']==3 and be['qty']==2 and be['set'].startswith('Legend') and pog['code']=='LOB-119' and pog['rarity']=='Rare', f'{tag}: bulk parse fields')
    check('Dark Magician' in pg.inner_text('#view') and pg.query_selector('.lotqty') is not None and len(pg.query_selector_all('.mwrap')) == 0, f'{tag}: lot page refreshed with cards')
    # add single card to lot via form
    pg.click('[data-act=lotAddCard]')
    check(pg.input_value('#f_lot')==ev('db.lots[0].id') and pg.is_disabled('#f_buy'), f'{tag}: form preset lot, buy disabled')
    pg.fill('#f_name','Raigeki'); pg.click('.mf [data-act=fSave]:not([data-again])')
    check(ev("db.cards.length")==4, f'{tag}: single card added to lot')
    # inline new lot from card form
    pg.click('header [data-act=add]'); pg.fill('#f_name','Mirror Force'); pg.fill('#f_buy','5')
    pg.click('[data-act=lotNewInline]'); pg.fill('#l_desc','Lotto due'); pg.fill('#l_total','10'); pg.click('[data-act=lotSave]')
    check(len(pg.query_selector_all('.mwrap'))==1 and pg.input_value('#f_lot')!='' and pg.input_value('#f_buy')=='', f'{tag}: inline lot created & selected')
    pg.click('.mf [data-act=fSave]:not([data-again])')
    mf = ev("db.cards.find(c=>c.name==='Mirror Force')")
    check(mf['lot'] and mf['buy'] is None, f'{tag}: card saved in inline lot')
    # sell lot card
    pg.click('#tabs button[data-v=arch]'); pg.fill('#q','Dark Magician'); pg.wait_for_timeout(300)
    pg.click('.cards .tile'); pg.click('[data-act=sell]')
    check(pg.is_disabled('#x_cost'), f'{tag}: cost disabled for lot card')
    pg.fill('#x_qty','2'); pg.fill('#x_unit','20'); pg.select_option('#x_plat','Vinted'); pg.click('[data-act=sellSave]')
    s = ev("db.sales[0]")
    check(s['lot']==ev('db.lots[0].id') and s['cost'] is None, f'{tag}: sale linked to lot')
    st = ev("lotStats(db.lots[0])")
    check(st['sold']==2 and st['net']==40 and st['bal']==-10 and st['copies']==7 and st['left']==5, f'{tag}: lot stats {st["sold"],st["net"],st["bal"],st["copies"],st["left"]}')
    check(ev("aggregate('','').missing")==0, f'{tag}: lot sale not flagged missing cost')
    A = ev("aggregate(String(new Date().getFullYear()),'')")
    check(A['buy']==60 and A['net']==40, f'{tag}: register buy includes lot totals ({A["buy"]}) net {A["net"]}')
    # archive filter by lot
    pg.fill('#q',''); pg.wait_for_timeout(300)
    ev("ui.f.lot=db.lots[0].id; render()")
    check(pg.inner_text('#count').startswith('4 carte'), f'{tag}: archive lot filter {pg.inner_text("#count")}')
    ev("ui.f.lot=''; render()")
    # delete lot
    pg.click('#tabs button[data-v=sales]'); pg.click('[data-act=regPage][data-p=reg]'); pg.click('[data-act=regList][data-l=lots]')
    pg.click('.srow:has-text("Lotto due")'); pg.click('[data-act=lotEdit]'); pg.click('.mwrap [data-act=lotDel]'); pg.click('[data-r="1"]')
    check(ev("db.lots.length")==1 and ev("db.cards.find(c=>c.name==='Mirror Force').lot")=='', f'{tag}: lot deleted, card unlinked')
    # backup roundtrip keeps lots
    js = ev("backupJson()"); ev("db=emptyDb(); save()"); ev(f"importData({__import__('json').dumps(js)}, 'replace'); 0"); pg.click('[data-r="1"]'); pg.wait_for_timeout(100)
    check(ev("db.lots.length")==1 and ev("db.sales[0].lot")==ev("db.lots[0].id"), f'{tag}: backup keeps lots')
    b.close()
run({'width':1280,'height':850},'desk'); run({'width':390,'height':844},'mob')
print('errors', errs); print('FAILS', len(fails), fails)
