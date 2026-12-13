import os
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails=[]; errs=[]
def check(c,m): print(('ok  : ' if c else 'FAIL: ')+m); c or fails.append(m)
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
    pg.goto(APP); pg.click('text=Carica dati di esempio'); ev=pg.evaluate
    r = ev("""(()=>{ db.cards=[]; db.sales=[];
      const base={game:'ygo', name:'Merge Test', set:'S', rarity:'R', cond:'NM', lang:'EN'};
      const a=normCard({...base, qty:1, buy:2, buyDate:'2026-11-01'}), b=normCard({...base, qty:2, buy:3, buyDate:'2026-11-01'}),
            c=normCard({...base, qty:1, buy:2, buyDate:'2026-11-20'}), d=normCard({...base, qty:1, lot:'L1', buyDate:'2026-11-01'}),
            e=normCard({...base, qty:4, buy:2, buyDate:'2026-11-01'});
      db.cards.push(a,b,c,d,e);
      db.sales.push(normSale({cardId:e.id, qty:1, unit:5, cost:2, snap:snapOf(e)}));
      const g=duplicates(); const n=g.length, size=g[0]?g[0].length:0;
      g.forEach(mergeGroup);
      const keep=db.cards.find(x=>x.buy===2 && x.buyDate==='2026-11-01');
      return {n, size, cards:db.cards.length, keepQty:keep.qty, saleLinked: db.sales[0].cardId===keep.id};
    })()""")
    print('   ', r)
    check(r['n']==1 and r['size']==2, 'only same price+lot+date entries count as duplicates')
    check(r['cards']==4 and r['keepQty']==5, 'different purchases stay separate, true duplicates summed')
    check(r['saleLinked'], 'sales follow the merged entry')
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
