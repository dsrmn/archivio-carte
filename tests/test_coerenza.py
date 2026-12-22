"""Coerenza dei dati: lotti, unione delle righe, import CardTrader, immagini mancanti, ordini CardTrader eliminati."""
import os, json
APP = os.environ.get('APP_URL') or 'file://' + os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'index.html'))
from playwright.sync_api import sync_playwright
fails = []; errs = []
def check(c, m): print(('ok  : ' if c else 'FAIL: ') + m); c or fails.append(m)

CT_CSV = ("\ufeffGame;Set Name;Item Name;Price in EUR Cents;Quantity;Condition;Language\n"
          "Yu-Gi-Oh!;Maximum Crisis;Ash Blossom & Joyous Spring;1000;2;Near Mint;en\n"
          "Yu-Gi-Oh!;Maximum Crisis;Ash Blossom & Joyous Spring;1500;1;Near Mint;en\n"
          "Pokémon;Obsidian Flames;Charizard ex;4250;1;Slightly Played;it\n")

with sync_playwright() as p:
    b = p.chromium.launch()
    for tag, vp in (('desktop', {'width': 1280, 'height': 900}), ('phone', {'width': 390, 'height': 844})):
        ctx = b.new_context(viewport=vp, is_mobile=vp['width'] < 500, has_touch=vp['width'] < 500)
        ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith('file:') else r.abort())
        pg = ctx.new_page(); pg.on('pageerror', lambda e: errs.append(str(e))); ev = pg.evaluate
        pg.goto(APP); pg.wait_for_selector('#tabs button')

        # ---- 1. lotti: il guadagno è sul totale del lotto, non carta per carta
        r = ev("""(()=>{ db = emptyDb(); const L = normLot({desc:'Lotto Fiera', date:'2026-10-01', total:30}); db.lots.push(L);
          const a = normCard({game:'ygo', name:'Kalut', qty:3, lot:L.id}), c = normCard({game:'ygo', name:'Singola', qty:1, buy:4});
          db.cards.push(a, c);
          // vendita del lotto con un costo per carta rimasto dal vecchio archivio: non deve contare
          db.sales.push(normSale({cardId:a.id, date:'2026-11-01', qty:2, unit:12, platform:'Altro', fee:1, cost:5, lot:L.id, snap:snapOf(a)}));
          db.sales.push(normSale({cardId:c.id, date:'2026-11-02', qty:1, unit:10, platform:'Altro', fee:0, cost:4, snap:snapOf(c)}));
          save(); const s = lotStats(L), A = aggregate('2026-11');
          return {bal:s.bal, net:s.net, pct:s.pct, cogs:A.cogs, netAll:A.net}; })()""")
        check(r['net'] == 23 and r['bal'] == -7 and r['pct'] == 77, f'{tag}: lot balance = collected (24-1) minus lot total 30 {r}')
        check(r['cogs'] == 4 and r['netAll'] == 29, f'{tag}: register: lot sales carry no per-card cost (cost column {r["cogs"]}, net {r["netAll"]})')

        # ---- 2. unione righe: stessa carta, espansione e rarità -> una riga, anche con scritture diverse e dopo una modifica
        ev("""(()=>{ db = emptyDb(); const base = {game:'ygo', name:'Dark Magician Girl', rarity:'Secret Rare'};
          db.cards.push(normCard({...base, set:'Magician\u2019s Force', cond:'NM', qty:1, buy:20, buyDate:'2026-10-01'}),
                        normCard({...base, set:"Magician's Force", cond:'EX', qty:1, buy:15, buyDate:'2026-11-01'}),
                        normCard({...base, name:'Dark  Magician Girl ', set:"magician's force", rarity:'Secret\u00a0Rare', qty:2, buy:18}),
                        normCard({game:'ygo', name:'Blue\u2011Eyes White Dragon', set:'LOB', rarity:'Ultra Rare', qty:1}),
                        normCard({game:'ygo', name:'Blue-Eyes White Dragon', set:'LOB', rarity:'Ultra Rare', qty:1, buy:3}),
                        normCard({game:'ygo', name:'Dark Magician Girl', set:'Ghosts From the Past', rarity:'Secret Rare', qty:1}));
          ui.group = true; save(); go('arch'); })()""")
        n = ev("document.querySelectorAll('.cards .tile, .list .lrow').length")
        check(n == 3, f'{tag}: same card+set+rarity typed differently -> one row each ({n} rows, expected 3)')
        check(ev("db.cards.length") == 6, f'{tag}: purchases stay separate entries (prices kept)')
        # modifica di una carta esistente: la porto nella stessa espansione delle altre
        ev("""(()=>{ const c = db.cards.find(x => x.set === 'Ghosts From the Past'); formCard(c); })()""")
        pg.wait_for_selector('#f_set'); pg.fill('#f_set', 'Magician\u2019s  Force'); ev("saveForm()"); pg.wait_for_timeout(150); ev("closeAll(); go('arch')")
        n2 = ev("document.querySelectorAll('.cards .tile, .list .lrow').length")
        g = ev("groupCards(db.cards.filter(placeable)).map(x => x.items.length).sort((a,b)=>b-a)")
        check(n2 == 2 and g[0] == 4, f'{tag}: edited card joins the existing row ({n2} rows, groups {g})')

        # ---- 3. import CardTrader: riconosciuto da solo, ogni carta col suo costo (niente lotto)
        ev("db = emptyDb(); save(); render()")
        ev("t => importCsvText(t, 'cardtrader-ordine.csv', 'merge')", CT_CSV); pg.wait_for_selector('[data-act=planGo]')
        check('Ordine CardTrader' in pg.inner_text('.mwrap'), f'{tag}: CardTrader export recognised (semicolons, BOM)')
        pg.click('[data-act=planGo]'); pg.wait_for_selector('[data-act=oldApply]'); pg.click('[data-act=oldApply][data-m=merge]')
        cs = ev("db.cards.map(c => [c.name, c.qty, c.buy, c.lot, c.cond, c.lang]).sort()")
        check(ev("db.lots.length") == 0 and all(c[3] == '' for c in cs), f'{tag}: CardTrader import creates no lot')
        check(sorted([(c[1], c[2]) for c in cs if c[0].startswith('Ash')]) == [(1, 15), (2, 10)], f'{tag}: each line keeps its own unit cost {cs}')
        cz = [c for c in cs if c[0] == 'Charizard ex'][0]
        check(cz[2] == 42.5 and cz[4] == 'EX' and cz[5] == 'IT', f'{tag}: cents, condition and language read {cz}')

        # ---- 4. immagini mancanti o rotte: riquadro segnaposto
        ev("""(()=>{ db = emptyDb(); db.cards.push(normCard({game:'pkm', name:'Senza Immagine', qty:1}), normCard({game:'ygo', name:'Immagine Rotta', qty:1, img:'https://img.invalid/x.jpg'})); ui.group = false; save(); go('arch'); })()""")
        pg.wait_for_timeout(300)
        r = ev("""[...document.querySelectorAll('.cards .tile')].map(t => ({ph: !!t.querySelector('.art .ph'), broken: [...t.querySelectorAll('img')].length}))""")
        check(len(r) == 2 and all(x['ph'] and x['broken'] == 0 for x in r), f'{tag}: archive tiles show a placeholder, broken image removed {r}')
        # risultati di "Cerca online": senza immagine o con immagine rotta
        ev("""(()=>{ searchOnline = async () => [{name:'Charizard ex', set:'Obsidian Flames', rarity:'Double Rare', code:'125', thumb:'', src:'prova'},
            {name:'Charizard ex', set:'151', rarity:'Ultra Rare', code:'183', thumb:'https://img.invalid/c.png', src:'prova'}]; formCard(null); })()""")
        pg.wait_for_selector('#f_name'); pg.fill('#f_name', 'Charizard'); ev("formSearch()"); pg.wait_for_selector('#f_results .res')
        pg.wait_for_timeout(300)
        r = ev("""[...document.querySelectorAll('#f_results .res')].map(t => ({ph: !!t.querySelector('.ph'), imgs: t.querySelectorAll('img').length, w: t.querySelector('.art') ? t.querySelector('.art').getBoundingClientRect().width : 0}))""")
        check(len(r) == 2 and all(x['ph'] and x['imgs'] == 0 and x['w'] > 30 for x in r), f'{tag}: search results show a placeholder instead of a broken image {r}')
        ev("closeAll()")

        # ---- 5. ordine CardTrader eliminato a mano: ricordato, così la sincronizzazione non lo rimette
        r = ev("""(async ()=>{ db = emptyDb(); const c = normCard({game:'ygo', name:'Ash', qty:1, status:'sold'}); db.cards.push(c);
          const o = normOrder({platform:'CardTrader', date:'2026-12-10', status:'da_spedire', ext:'777'}); db.orders.push(o);
          db.sales.push(normSale({cardId:c.id, qty:1, unit:5, platform:'CardTrader', order:o.id, snap:snapOf(c)})); save();
          orderDelete(o.id); await new Promise(r => setTimeout(r, 150));
          const b = [...document.querySelectorAll('.mwrap button')].find(x => /solo l'ordine/.test(x.textContent)); b && b.click();
          await new Promise(r => setTimeout(r, 150));
          const again = normDb(JSON.parse(JSON.stringify(cloudPayload())));
          return {orders: db.orders.length, sales: db.sales.length, skip: db.settings.ctSkip, kept: again.settings.ctSkip}; })()""")
        check(r['orders'] == 0 and r['sales'] == 1 and r['skip'] == ['777'] and r['kept'] == ['777'], f'{tag}: deleted CardTrader order remembered (also after sync) {r}')
        ctx.close()
    b.close()
print('errors', errs); print('FAILS', len(fails), fails)
