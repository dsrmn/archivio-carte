import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch()
    for vp,tag in (({'width':1280,'height':850},'desk'),({'width':390,'height':844},'mob')):
        ctx=b.new_context(viewport=vp,is_mobile=vp['width']<500,has_touch=vp['width']<500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg=ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); pg.goto(APP); ev=pg.evaluate
        pg.click('text=Carica dati di esempio')
        ev("""(()=>{ const base={game:'ygo', name:'Storico Test', set:'Set Prova', rarity:'Rare'};
          const lot=normLot({desc:'Lotto Fiera', date:'2026-10-01', total:50}); db.lots.push(lot);
          const a=normCard({...base, cond:'NM', lang:'IT', qty:1, buy:2, buyDate:'2026-09-01', buySrc:'Cardmarket'});
          const b2=normCard({...base, cond:'EX', lang:'EN', qty:2, buyDate:'2026-10-01', lot:lot.id});
          db.cards.push(a,b2);
          const o=normOrder({date:'2026-11-05', platform:'Vinted', buyer:'mario88', status:'consegnato'}); db.orders.push(o);
          db.sales.push(normSale({cardId:a.id, date:'2026-11-05', qty:2, unit:5, platform:'Vinted', fee:0.5, shipOut:1, shipIn:2, cost:2, order:o.id, snap:snapOf(a)}),
                        normSale({cardId:b2.id, date:'2026-11-10', qty:1, unit:4, platform:'Cardmarket', fee:0.2, lot:lot.id, snap:snapOf(b2)}),
                        normSale({cardId:null, date:'2026-08-01', qty:1, unit:3, platform:'Altro', cost:null, snap:snapOf({...a, cond:'PL'})}));
          save(); window._a=a.id; window._b=b2.id; })()""")
        h = ev("(()=>{const h=cardHistory(grpKey(db.cards.find(c=>c.id===_a))); return {avail:h.avail, bought:h.bought, sold:h.sold, buys:h.buys.length, sales:h.sales.length, avgBuy:h.avgBuy, avgSell:h.avgSell, income:h.income, margin:h.margin, noCost:h.noCost}})()")
        print('   ', h)
        check(h == {'avail':3,'bought':6,'sold':4,'buys':2,'sales':3,'avgBuy':2,'avgSell':4.25,'income':17.3,'margin':6.5,'noCost':1}, f'{tag}: totals for all versions incl. deleted-card sale')
        ev("ui.cardTab='info'; showCard(_a)"); pg.wait_for_timeout(200)
        check(not pg.is_visible('.mwrap .hist'), f'{tag}: history behind its tab')
        pg.click('.mwrap [data-act=cdTab][data-t=hist]'); pg.wait_for_timeout(100)
        t = pg.inner_text('.mwrap .hist')
        for s in ['Storico della carta','tutte le 2 versioni','Comprate','Acquisti · 6 copie','Vendite · 4 copie','Lotto Fiera (50,00 € il lotto)','da Cardmarket','mario88 · Consegnato','sul lotto','costo ?','+6,50 €','commissioni e spedizione −1,50 €','netto 10,50 €']:
            check(s.lower() in t.replace('\u00a0',' ').lower(), f'{tag}: shows "{s}"')
        check(pg.query_selector('.mwrap .hchart svg') is not None and len(pg.query_selector_all('.mwrap .hchart circle')) == 4, f'{tag}: price chart with 4 points')
        paid = pg.eval_on_selector_all('.mwrap .hpaid .big', 'els => els.map(e => [e.textContent.replace(/\\u00a0/g, " "), parseFloat(getComputedStyle(e).fontSize)])')
        print('   ', paid)
        check(['2,00 €', 20.0] in [list(x) for x in paid] and any(x[0] == 'Lotto' for x in paid), f'{tag}: paid price big on the right')
        check(pg.query_selector('.mwrap .hrow.cur') is not None, f'{tag}: current version highlighted')
        pg.click('.mwrap .hrow[data-act=card]')
        check(ev("topModal()._cardId") == ev("_b"), f'{tag}: tap a purchase opens that version')
        pg.click('.mwrap .hrow[data-act=saleEdit] >> nth=0'); pg.wait_for_timeout(150)
        check(pg.query_selector('#x_unit') is not None, f'{tag}: tap a sale opens it')
        ev("while(modals.length) closeModal()")
        pg.fill('#q','storico test') if pg.query_selector('#q') else None; ev("ui.view='arch'; render()"); pg.wait_for_timeout(300)
        ev("grpView(grpKey(db.cards.find(c=>c.id===_a)))")
        check('Storico della carta' in pg.inner_text('.mwrap'), f'{tag}: history in grouped view')
        ow = ev("document.querySelector('.mwrap .modal').scrollWidth - document.querySelector('.mwrap .modal').clientWidth"); check(ow <= 0, f'{tag}: no sideways overflow')
        ev("while(modals.length) closeModal(); showCard(db.cards.find(c=>c.status!=='wish' && !db.sales.some(s=>s.cardId===c.id) && c.buy==null && !c.lot).id)")
        check(pg.query_selector('.mwrap') is not None, f'{tag}: card without history still opens')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
