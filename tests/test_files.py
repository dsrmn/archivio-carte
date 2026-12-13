import os, sys, json, gzip, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
FX = os.environ.get('FIXTURES') or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
from playwright.sync_api import sync_playwright
from cloudmock import Cloud
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
cloud = Cloud()
def router(r):
    u = r.request.url
    if u.startswith('file:'): return r.continue_()
    if 'raw.githubusercontent.com' in u and '/cm-data/' in u:
        f = os.path.join(FX, os.path.basename(u))
        if os.path.exists(f): return r.fulfill(status=200, content_type='application/json', body=open(f).read())
        return r.fulfill(status=404, body='404')
    if 'cdn.jsdelivr.net/npm/xlsx' in u:
        return r.fulfill(status=200, content_type='application/javascript', body=open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xlsx.full.min.js')).read())
    if cloud.handle(r) is None: r.abort()
tmp = tempfile.mkdtemp()
def enc(obj, name, pw='segreta'):
    gz = os.path.join(tmp, name + '.json.gz'); open(gz, 'wb').write(gzip.compress(json.dumps(obj).encode()))
    out = os.path.join(tmp, name)
    subprocess.run(['openssl','enc','-aes-256-cbc','-pbkdf2','-iter','200000','-md','sha256','-salt','-in',gz,'-out',out,'-pass','pass:'+pw], check=True)
    return out
with sync_playwright() as p:
    b = p.chromium.launch()
    def page():
        ctx = b.new_context(viewport={'width':1280,'height':850}); ctx.route('**/*', router)
        pg = ctx.new_page(); pg.set_default_timeout(10000); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); return pg
    def pick(pg, path, mode='merge'):
        pg.click('#tabs button[data-v=data]')
        with pg.expect_file_chooser() as fc: pg.click(f'[data-act=imp][data-m={mode}]')
        fc.value.set_files(path)
    # ---------- 1. backup cifrato settimanale con la tabella archivio (nuovo formato)
    pg = page(); ev = pg.evaluate
    pg.click('text=Carica dati di esempio')
    newdata = json.loads(ev("backupJson()"))
    ev("db=emptyDb(); save(); render()")
    bk = {'app':'DSR Archive','version':1,'exported_at':'2026-12-14T03:41:00Z','cards':[{'id':'k1','game':'Yu-Gi-Oh!','expansion':'X','name':'Vecchia','rarity':'Rare','image_url':None,'cm_id':None}],
          'copies':[{'id':'c1','card_id':'k1','qty':1,'status':'disponibile','buy_price':'2.00','condition':'NM','language':'EN','created_at':'2026-11-01T00:00:00Z'}],'lots':[],'orders':[],'expenses':[],'wants':[],'settings':None,
          'archivio':[{'user_id':'user-1','version':5,'data':newdata}]}
    f1 = enc(bk, 'dsr-archive-2026-12-14.json.gz.enc')
    pick(pg, f1, 'replace')
    pg.wait_for_selector('#pw_in'); pg.fill('#pw_in', 'sbagliata'); pg.click('[data-pw="1"]')
    pg.wait_for_selector('.toast div:has-text("password sbagliata")')
    check(ev("db.cards.length")==0, 'wrong password: nothing imported')
    pick(pg, f1, 'replace'); pg.wait_for_selector('#pw_in'); pg.fill('#pw_in', 'segreta'); pg.keyboard.press('Enter')
    pg.wait_for_selector('[data-r="1"]'); pg.click('[data-r="1"]')
    pg.wait_for_function("db.cards.length===17")
    check(ev("db.sales.length")==4 and ev("db.orders.length")==4, 'encrypted backup (new format) restored with sales & orders')
    # ---------- 2. backup cifrato con sole vecchie tabelle
    del bk['archivio']
    f2 = enc(bk, 'vecchio.enc')
    pick(pg, f2); pg.wait_for_selector('#pw_in'); pg.fill('#pw_in','segreta'); pg.click('[data-pw="1"]')
    pg.wait_for_selector('[data-act=oldApply]')
    check('Ripristina backup del vecchio archivio' in pg.inner_text('.mwrap') and 'tutto torna' in pg.inner_text('.mwrap'), 'encrypted old backup -> old preview, reconciled')
    pg.click('[data-act=oldApply][data-m=merge]')
    check(ev("db.cards.some(c=>c.name==='Vecchia')") and ev("db.cards.length")==18, 'old backup merged')
    # plain gzip json
    gz = os.path.join(tmp,'plain.json.gz'); open(gz,'wb').write(gzip.compress(json.dumps(newdata).encode()))
    ev("db=emptyDb(); save(); render()")
    pick(pg, gz); pg.wait_for_function("db.cards.length===17")
    check(True, 'gzip json backup')
    # ---------- 3. Excel tracker
    import openpyxl
    wb = openpyxl.load_workbook(os.path.join(FX,'tracker_prova.xlsx'), data_only=True)
    ws = wb['Yu-Gi-Oh!']; hdr=[c.value for c in ws[1]]; rows=[[c.value for c in r] for r in ws.iter_rows(min_row=2) if r[0].value]
    q = hdr.index('Quantità'); stt = hdr.index('Stato')
    exp_av = sum(int(r[q] or 1) for r in rows if not str(r[stt] or '').lower().startswith('vend'))
    exp_sold = sum(int(r[q] or 1) for r in rows if str(r[stt] or '').lower().startswith('vend'))
    ev("db=emptyDb(); save(); render()")
    pick(pg, os.path.join(FX,'tracker_prova.xlsx'))
    pg.wait_for_selector('[data-act=planGo]')
    check('Tracker Excel (con lotti)' in pg.inner_text('.mwrap'), 'excel tracker recognised')
    pg.click('[data-act=planGo]'); pg.wait_for_selector('[data-act=oldApply]')
    check('tutto torna' in pg.inner_text('.mwrap'), 'excel reconciliation ok')
    pg.click('[data-act=oldApply][data-m=merge]')
    check(ev("db.cards.filter(placeable).reduce((t,c)=>t+c.qty,0)")==exp_av and ev("db.sales.reduce((t,x)=>t+x.qty,0)")==exp_sold, f'excel copies {exp_av} avail / {exp_sold} sold')
    check(ev("db.lots.length")>=1 and ev("db.cards.some(c=>c.lot)"), 'excel lots linked')
    # ---------- 4. CardTrader CSV with +5% and shipping
    ev("db=emptyDb(); save(); render()")
    pick(pg, os.path.join(FX,'ordine_cardtrader.csv'))
    pg.wait_for_selector('[data-act=planGo]')
    check('Ordine CardTrader' in pg.inner_text('.mwrap'), 'cardtrader csv recognised')
    pg.check('#pl_ct'); pg.fill('#pl_ship','3')
    check('45,00' in pg.inner_text('#pl_tot').replace('\xa0',' '), f"total 40+2+3 ({pg.inner_text('#pl_tot')!r})")
    pg.click('[data-act=planGo]'); pg.wait_for_selector('[data-act=oldApply]'); pg.click('[data-act=oldApply][data-m=merge]')
    ash = ev("db.cards.find(c=>c.name.startsWith('Ash'))"); fe = ev("db.cards.find(c=>c.name.startsWith('Fiendsmith'))")
    check(ash['qty']==2 and abs(ash['buy']-11.25)<0.001 and fe['lang']=='IT' and abs(fe['buy']-22.5)<0.001, f"CT costs with fee+ship {ash['buy']} {fe['buy']}")
    # ---------- 5. Cardmarket CSV: buy, then sell
    ev("db=emptyDb(); save(); render()")
    cmf = os.path.join(FX,'ArticlesFromShipment1308570102.csv')
    pick(pg, cmf); pg.wait_for_selector('[data-act=cmGo]')
    txt = pg.inner_text('.mwrap'); print('   ', txt[:160].replace('\n',' | '))
    check('n. 1308570102' in txt, 'cardmarket shipment recognised')
    pg.fill('#cm_ship','2'); pg.click('#cm_go'); pg.wait_for_selector('[data-act=oldApply]')
    check('tutto torna' in pg.inner_text('.mwrap'), 'cardmarket buy reconciled'); pg.click('[data-act=oldApply][data-m=merge]')
    nbuy = ev("db.cards.reduce((t,c)=>t+c.qty,0)"); spent = ev("Math.round(purchases().reduce((t,x)=>t+x.amount,0)*100)/100")
    tot = ev("Math.round(cmParse(parseCSV(%s)).reduce((t,x)=>t+x.unit*x.qty,0)*100)/100" % json.dumps(open(cmf).read()))
    check(nbuy>0 and ev("db.cards.every(c=>c.cm && /CM #1308570102/.test(c.notes))"), f'cards added with CM id & tag ({nbuy})')
    print('    spent', spent, 'tot', tot)
    check(abs(spent-(tot+2))<0.05, 'shipping spread on costs')
    pick(pg, cmf); pg.wait_for_selector('[data-act=cmGo]')
    check('già stato importato' in pg.inner_text('.mwrap'), 'duplicate warning')
    pg.click('[data-act=cmKind][data-k=sell]'); pg.wait_for_timeout(100)
    check('non trovata' not in pg.inner_text('#cm_tbl'), 'all sold cards found in stock')
    pg.click('#cm_go')
    o = ev("db.orders[0]")
    check(o and o['platform']=='Cardmarket' and o['status']=='da_spedire' and ev("db.cards.filter(placeable).length")==0, 'sale order created, stock emptied')
    check(abs(ev("db.sales.reduce((t,x)=>t+x.fee,0)") - round(tot*0.05,2))<0.011, 'cardmarket fee 5%')
    # ---------- 6. orders flow
    ev("db=emptyDb(); save(); render()")
    pg.click('#tabs button[data-v=home]'); pg.click('text=Carica dati di esempio')
    pg.click('#tabs button[data-v=sales]'); pg.click('[data-act=regPage][data-p=ord]')
    check('1 da spedire' in pg.inner_text('#view'), 'orders tab shows to-ship count')
    pg.click('[data-act=ordShip] >> nth=0'); pg.fill('#sh_t','RR123IT'); pg.click('[data-act=ordShipGo]')
    o = ev("db.orders.find(o=>o.tracking==='RR123IT')"); check(o and o['status']=='spedito' and o['shipDate'], 'ship with tracking')
    pg.click('[data-act=ordFilter][data-s=spedito]'); pg.click('[data-act=ordDeliver] >> nth=0')
    check(ev("db.orders.find(o=>o.tracking==='RR123IT').status")=='consegnato', 'delivered')
    # sale into existing order
    pg.click('[data-act=regPage][data-p=reg]'); pg.click('[data-act=sellPickOpen]'); pg.fill('#unq','mew'); pg.click('#unlist .lrow:visible >> nth=0')
    pg.fill('#x_unit','10'); pg.select_option('#x_plat','Vinted'); pg.select_option('#x_status','da_pagare'); pg.fill('#x_buyer','mario'); pg.click('[data-act=sellSave]')
    oid = ev("db.sales.find(x=>x.snap.name==='Mew ex').order"); check(ev(f"orderById('{oid}').status")=='da_pagare' and ev(f"orderById('{oid}').buyer")=='mario', 'new order with status & buyer')
    pg.click('[data-act=sellPickOpen]'); pg.fill('#unq','bulba'); pg.click('#unlist .lrow:visible >> nth=0')
    pg.select_option('#x_order', oid); pg.fill('#x_unit','1'); pg.click('[data-act=sellSave]')
    check(ev(f"orderSales(orderById('{oid}')).length")==2, 'second card added to same order')
    pg.click('[data-act=regPage][data-p=ord]'); pg.click('[data-act=ordFilter][data-s=da_pagare]'); pg.click('[data-act=ordPay] >> nth=0')
    check(ev(f"orderById('{oid}').status")=='da_spedire', 'paid -> to ship')
    pg.click('[data-act=ordFilter][data-s=""]')
    pg.click(f'[data-act=ordOpen][data-id="{oid}"]'); pg.click('[data-act=ordReturn]'); pg.click('[data-c="2"]')
    check(ev(f"orderById('{oid}').status")=='reso' and ev("db.cards.find(c=>c.name==='Mew ex').status")=='coll' and ev(f"orderSales(orderById('{oid}')).length")==0, 'full return restores cards and cancels income')
    pg.click(f'[data-act=ordOpen][data-id="{oid}"]'); pg.click('[data-act=ordDel]'); pg.click('[data-r="1"]')
    check(not ev(f"orderById('{oid}')"), 'empty order deleted')
    # home alert
    ev("db.orders[0].status='da_spedire'; save()"); pg.click('#tabs button[data-v=home]')
    check('da spedire' in pg.inner_text('#view'), 'home alert for orders to ship')
    pg.click('[data-act=goOrders]'); check(ev("ui.reg.page")=='ord', 'alert opens orders')
    pg.screenshot(path=os.path.join(os.environ.get('SHOTS_DIR', tempfile.gettempdir()), 'orders.png'), full_page=True)
    b.close()
shutil.rmtree(tmp)
print('errors', errs); print('FAILS', len(fails), fails)
