import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
SHOTS = os.environ.get('SHOTS_DIR', '/tmp')
import json
from playwright.sync_api import sync_playwright
import dettagli  # riquadri "Altri dettagli" già aperti
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
def run(vp, tag):
  with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context(viewport=vp, is_mobile=vp['width']<500, has_touch=vp['width']<500).new_page()
    pg.on('pageerror', lambda e: errs.append(f'{tag} {e}'))
    pg.on('console', lambda m: errs.append(f'{tag} console {m.text}') if m.type=='error' and 'Failed to load' not in m.text else None)
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto(APP)
    pg.click('text=Carica dati di esempio'); pg.evaluate('ui.group=false; saveLocal()')
    ev = pg.evaluate
    # register totals consistency
    pg.click('#tabs button[data-v=sales]')
    pg.screenshot(path=f'{SHOTS}/{tag}_sales.png', full_page=True)
    y = ev("new Date().getFullYear()")
    tot = ev(f"aggregate('{y}','')")
    manual = ev("""(()=>{const y=String(new Date().getFullYear()); let net=0,rev=0; db.sales.filter(x=>x.date.startsWith(y)).forEach(x=>{rev+=x.unit*x.qty+x.shipIn; net+=x.unit*x.qty+x.shipIn-x.fee-x.shipOut-(x.cost||0)*x.qty}); return [Math.round(rev*100)/100, Math.round(net*100)/100]})()""")
    check([tot['rev'], tot['net']] == manual, f'{tag}: aggregate matches manual {tot["rev"],tot["net"]} vs {manual}')
    months_sum = ev(f"Math.round(Array.from({{length:12}},(_, i)=>aggregate('{y}-'+pad2(i+1),'').net).reduce((a,b)=>a+b,0)*100)/100")
    # sales from previous year (daysAgo 70 could be prev year in early year) -> compare against year total
    check(abs(months_sum - tot['net']) < 0.01, f'{tag}: months sum = year total ({months_sum} vs {tot["net"]})')
    check(ev("aggregate('','').n") == 4, f'{tag}: 4 sales overall')
    # cardmarket fee 5%
    ac = ev("db.sales.find(x=>x.snap.name==='Accesscode Talker')")
    check(ac['fee'] == 0.7, f'{tag}: CM fee 5% of 14 = 0.7 ({ac["fee"]})')
    # sell from detail
    pg.click('#tabs button[data-v=arch]')
    pg.fill('#q', 'Mew ex'); pg.wait_for_timeout(300)
    pg.click('.cards .tile')
    pg.click('[data-act=sell]')
    pg.fill('#x_unit', '10')
    check(pg.input_value('#x_fee') == '0,5', f'{tag}: fee auto 5% on default Cardmarket ({pg.input_value("#x_fee")})')
    pg.select_option('#x_plat', 'Vinted')
    check(pg.input_value('#x_fee') == '0', f'{tag}: fee recalculated for Vinted')
    pg.fill('#x_shipOut', '2,5')
    s = pg.inner_text('#x_sum')
    check('+3,50' in s.replace('\xa0',' '), f'{tag}: summary net 10-2.5-4 = 3.5 ({s!r})')
    pg.click('[data-act=sellSave]')
    d = ev("db.cards.find(c=>c.name==='Mew ex')")
    check(d['status'] == 'sold' and d['loc']['s'] is None, f'{tag}: card sold out')
    sale = ev("db.sales.find(x=>x.snap.name==='Mew ex')")
    check(sale and sale['platform']=='Vinted' and sale['cost']==4 and sale['shipOut']==2.5, f'{tag}: sale saved')
    # partial sale
    pg.fill('#q', 'Bulbasaur'); pg.wait_for_timeout(300)
    pg.click('.cards .tile'); pg.click('[data-act=sell]')
    pg.fill('#x_qty', '1'); pg.fill('#x_unit', '0,4'); pg.click('[data-act=sellSave]')
    bu = ev("db.cards.find(c=>c.name==='Bulbasaur')")
    check(bu['qty'] == 1 and bu['status'] == 'coll', f'{tag}: partial sale reduces qty')
    # too many copies
    pg.click('.cards .tile'); pg.click('[data-act=sell]'); ev("$('#x_qty').value='5'"); pg.fill('#x_unit', '1'); pg.click('[data-act=sellSave]')
    check(len(pg.query_selector_all('.mwrap')) == 1, f'{tag}: over-qty blocked'); pg.click('.mh [data-act=close]')
    # missing price blocked
    pg.click('.cards .tile'); pg.click('[data-act=sell]'); pg.click('[data-act=sellSave]')
    check(len(pg.query_selector_all('.mwrap')) == 1, f'{tag}: missing price blocked'); pg.click('.mh [data-act=close]')
    pg.fill('#q', ''); pg.wait_for_timeout(300)
    # bought qty consistent: Bulbasaur bought 2
    check(ev("boughtQty(db.cards.find(c=>c.name==='Bulbasaur'), soldMap())") == 2, f'{tag}: bought qty stays 2')
    check(ev("boughtQty(db.cards.find(c=>c.name==='Pikachu'), soldMap())") == 4, f'{tag}: pikachu bought 4')
    # delete sale with restore
    pg.click('#tabs button[data-v=sales]')
    pg.select_option('[data-rg=month]', '0')
    pg.click('.srow:has-text("Mew ex")')
    pg.click('[data-act=saleDel]'); pg.click('[data-c="2"]')
    d = ev("db.cards.find(c=>c.name==='Mew ex')")
    check(d['status'] == 'coll' and d['qty'] == 1 and not ev("db.sales.some(x=>x.snap.name==='Mew ex')"), f'{tag}: delete+restore')
    # edit sale
    pg.click('.srow:has-text("Bulbasaur")')
    check(pg.is_disabled('#x_qty'), f'{tag}: qty locked on edit')
    pg.fill('#x_unit', '0,6'); pg.click('[data-act=sellSave]')
    check(ev("db.sales.find(x=>x.snap.name==='Bulbasaur').unit") == 0.6, f'{tag}: sale edited')
    # register sale via picker
    pg.click('#view [data-act=sellPickOpen]'); pg.fill('#unq', 'zoro'); pg.click('#unlist .lrow:visible >> nth=0')
    pg.fill('#x_unit', '3'); pg.fill('#x_cost', '1'); pg.click('[data-act=sellSave]')
    check(ev("db.cards.find(c=>c.name==='Roronoa Zoro').buy") == 1, f'{tag}: cost back-filled to card')
    # expense
    pg.click('[data-act=expNew]'); pg.fill('#e_amount', '12,30'); pg.fill('#e_desc', 'Raccoglitore'); pg.click('[data-act=expSave]')
    check(any(x['amount']==12.3 for x in ev("db.expenses")), f'{tag}: expense added')
    pg.click('[data-act=regList][data-l=exp]'); pg.click('.srow:has-text("Raccoglitore")'); pg.click('[data-act=expDel]'); pg.click('[data-r="1"]')
    check(not any(x['desc']=='Raccoglitore' for x in ev("db.expenses")), f'{tag}: expense deleted')
    # purchases list
    pg.click('[data-act=regList][data-l=buy]')
    check(len(pg.query_selector_all('.srow')) > 0 or 'Nessun acquisto' in pg.inner_text('#view'), f'{tag}: purchases list renders')
    # month click + platform filter
    pg.click('.bars .b >> nth=0'); check(ev("ui.reg.month") == 1, f'{tag}: bar selects month')
    pg.select_option('[data-rg=month]', '0')
    pg.select_option('[data-rg=plat]', 'Cardmarket')
    check(ev("ui.reg.plat") == 'Cardmarket', f'{tag}: platform filter')
    pg.select_option('[data-rg=plat]', '')
    # settings
    pg.click('[data-act=saleSettings]')
    pg.fill('#platRows [data-pi="1"] .p_pct', '6,5')
    pg.click('[data-act=platAdd]'); pg.fill('#platRows > :last-child .p_name', 'eBay'); pg.fill('#platRows > :last-child .p_pct', '5'); pg.fill('#platRows > :last-child .p_fix', '0,35')
    pg.fill('#st_margin', '40')
    pg.click('[data-act=saleSettingsSave]')
    S = ev("db.settings.sale")
    check(any(p['name']=='CardTrader' and p['pct']==6.5 for p in S['platforms']) and any(p['name']=='eBay' and p['fix']==0.35 for p in S['platforms']) and S['margin']==40, f'{tag}: settings saved')
    check(ev("feeFor('eBay',2,10)") == 1.35, f'{tag}: fee with fixed part')
    # bad number
    pg.click('[data-act=saleSettings]'); pg.fill('#platRows [data-pi="0"] .p_pct', 'abc'); pg.click('[data-act=saleSettingsSave]')
    check(len(pg.query_selector_all('.mwrap')) == 1, f'{tag}: settings validation'); pg.click('.mh [data-act=close]')
    # card form hint
    pg.click('header [data-act=add]'); pg.fill('#f_name','X'); pg.fill('#f_buy','10'); pg.fill('#f_sell','15')
    h = pg.inner_text('#f_sellhint').replace('\xa0',' ')
    check('14,00' in h and 'guadagno' in h, f'{tag}: sell hint {h!r}')
    pg.select_option('#f_status','sale'); pg.select_option('#f_plat','Cardmarket'); pg.fill('#f_bsrc','Negozio')
    pg.click('.mf [data-act=fSave]:not([data-again])')
    x = ev("db.cards.find(c=>c.name==='X')")
    check(x['plat']=='Cardmarket' and x['buySrc']=='Negozio' and x['buyDate'], f'{tag}: card sale fields saved')
    # archive plat filter
    pg.click('#tabs button[data-v=arch]')
    ev("ui.f.plat='Cardmarket'; render()")
    check(pg.inner_text('#count').startswith('1 carta'), f'{tag}: plat filter in archive')
    ev("ui.f.plat=''; render()")
    # home tile
    pg.click('#tabs button[data-v=home]'); pg.click('[data-act=goSalesNow]')
    check(ev("ui.view")=='sales' and ev("ui.reg.month")>0, f'{tag}: home tile opens month')
    # CSV
    csv = ev("salesCsv('','')")
    check(csv.count('\r\n') == ev("db.sales.length"), f'{tag}: sales csv rows')
    # backup round trip with sales
    js = ev("backupJson()"); n = ev("db.sales.length")
    ev("db=emptyDb(); save()")
    ev(f"importData({json.dumps(js)}, 'merge')")
    pg.wait_for_timeout(200)
    check(ev("db.sales.length")==n and ev("db.settings.sale.margin")==40, f'{tag}: backup restores sales+settings')
    check(ev("db.sales.every(x=>!x.cardId || db.cards.some(c=>c.id===x.cardId))"), f'{tag}: sale links intact')
    # merge duplicate import doesn't duplicate sales
    ev(f"importData({json.dumps(js)}, 'merge')"); pg.wait_for_timeout(200)
    check(ev("db.sales.length")==n, f'{tag}: re-import no dup sales')
    check(ev("db.sales.every(x=>!x.cardId || db.cards.some(c=>c.id===x.cardId))"), f'{tag}: links intact after merge')
    pg.click('#tabs button[data-v=sales]')
    ow = ev("document.documentElement.scrollWidth - window.innerWidth")
    check(ow <= 0, f'{tag}: no page overflow on sales ({ow})')
    pg.screenshot(path=f'{SHOTS}/{tag}_sales2.png', full_page=True)
    b.close()
run({'width':1280,'height':850},'desk'); run({'width':390,'height':844},'mob')
print('errors', errs); print('FAILS', len(fails), fails)
