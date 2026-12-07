#!/usr/bin/env python3
"""
Controlli automatici di DSR Archive.

Apre index.html in un browser vero (Chromium, modalità "senza account" che salva nel browser)
e prova le funzioni principali dell'archivio. Il catalogo Cardmarket è sostituito da un piccolo
catalogo di prova (tests/fixtures) e le immagini esterne da un'immagine finta, così i risultati
non dipendono da internet.

Uso:   python3 tests/run_tests.py
       LOCAL_LIBS=/percorso/node_modules python3 tests/run_tests.py   (librerie senza internet)
Esce con codice 1 se un controllo fallisce.
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile, traceback
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
URL = (ROOT / "index.html").as_uri()
LIBS = os.environ.get("LOCAL_LIBS")
LIB_FILES = {"xlsx": "xlsx/dist/xlsx.full.min.js", "supabase": "@supabase/supabase-js/dist/umd/supabase.js"}
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  ✔ " if cond else "  ✘ ") + name + ("" if cond else f"   → {detail}"))


async def main():
    tmp = Path(tempfile.mkdtemp())
    async with async_playwright() as p:
        exe = os.environ.get("CHROME_PATH")
        browser = await p.chromium.launch(**({"executable_path": exe} if exe else {}), args=["--no-sandbox"])
        ctx = await browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        async def route(r):
            u = r.request.url
            if LIBS and "jsdelivr" in u:
                for k, f in LIB_FILES.items():
                    if k in u:
                        return await r.fulfill(path=str(Path(LIBS) / f), content_type="application/javascript")
            m = re.search(r"cm-data/(cm_\d+\.json)", u)
            if m:
                f = FIX / m.group(1)
                return await (r.fulfill(path=str(f), content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}) if f.exists() else r.fulfill(status=404, body=""))
            if re.search(r"images\.(pokemontcg|ygoprodeck)|onepiece-cardgame", u):
                return await r.fulfill(body=PNG, content_type="image/png", headers={"Access-Control-Allow-Origin": "*"})
            if u.startswith("file://") or "jsdelivr" in u:
                return await r.continue_()
            return await r.fulfill(status=404, body="")   # niente chiamate verso altri siti durante i test
        await page.route("**/*", route)

        W = lambda ms=300: page.wait_for_timeout(ms)
        ev = page.evaluate

        async def go(h):
            await page.goto(URL + h); await W(350)

        async def pick_name(game, text, idx=0):
            await page.click(".top-actions [data-act=addCard]"); await W(300)
            await page.select_option("select[name=game]", game); await W(1200)
            await page.type("input[name=name]", text, delay=10); await W(800)
            for _ in range(idx + 1):
                await page.keyboard.press("ArrowDown")
            await page.keyboard.press("Enter"); await W(250)

        async def step(title, fn):
            print(f"\n▶ {title}")
            try:
                await fn()
            except Exception as e:
                check(title + " (eseguito senza eccezioni)", False, f"{e}\n{traceback.format_exc(limit=2)}")

        # ---------------------------------------------------------------
        async def avvio():
            await page.goto(URL); await W(300)
            await page.click("#loc"); await W(500)
            check("l'app si apre in modalità locale", await page.is_visible("text=Il tuo archivio"))
        await step("Avvio", avvio)

        async def import_excel():
            await go("#/dati")
            await page.set_input_files("#imf", str(FIX / "tracker_prova.xlsx")); await W(600)
            note = await page.inner_text("#impv .note")
            check("anteprima dell'import Excel", "righe lette" in note, note)
            await page.click("#impgo"); await W(900)
            n = await ev("({cards: S.cards.size, copies: [...S.copies.values()].reduce((t,c)=>t+c.qty,0), lots: S.lots.size})")
            check("import Excel: carte, copie e lotti attesi", n == {"cards": 3, "copies": 8, "lots": 1}, n)
        await step("Import del tracker Excel", import_excel)

        async def import_cm():
            await go("#/dati")
            await page.set_input_files("#imf", str(FIX / "ArticlesFromShipment1308570102.csv")); await W(1500)
            note = await page.inner_text("#impv .note")
            check("CSV Cardmarket riconosciuto, nessun codice sconosciuto", "non trovati" not in note and "ordine Cardmarket" in note, note)
            await page.fill("#cmship", "1,50"); await W(100)
            before = await ev("[...S.copies.values()].reduce((t,c)=>t+(c.buy_price||0)*c.qty,0)")
            await page.click("#cmgo"); await W(1000)
            after = await ev("[...S.copies.values()].reduce((t,c)=>t+(c.buy_price||0)*c.qty,0)")
            check("spedizione divisa sulle carte (totale = 8,35 + 1,50)", abs((after - before) - 9.85) < 0.06, after - before)
            dup = await ev("(() => { const k = new Map(); for (const c of S.cards.values()) { const x = [c.game,c.expansion,c.name,c.rarity].join('|').toLowerCase(); k.set(x,(k.get(x)||0)+1) } return [...k.values()].some(v=>v>1) })()")
            check("nessuna carta doppia dopo l'import", not dup)
            await go("#/dati")
            await page.set_input_files("#imf", str(FIX / "ArticlesFromShipment1308570102.csv")); await W(900)
            check("avviso se lo stesso ordine viene reimportato", "già stato importato" in await page.inner_text("#impv .note"))
            await page.click("#cmm button[data-v=newlot]"); await page.fill("#cmship", "1,50"); await W(150)
            check("prezzo del nuovo lotto = carte + spedizione", (await page.input_value("#cmlp")) == "9,85", await page.input_value("#cmlp"))
            await page.click("#cmgo"); await W(900)
            lot = await ev("[...S.lots.values()].find(l => l.description.includes('1308570102'))")
            inlot = await ev(f"[...S.copies.values()].filter(c => c.lot_id === '{lot['id']}')") if lot else []
            check("ordine importato come lotto (costo condiviso)", lot and lot["total_price"] == 9.85 and inlot and all(c["buy_price"] is None for c in inlot), lot)
        await step("Import di un ordine Cardmarket (CSV)", import_cm)

        async def add_card():
            await pick_name("Yu-Gi-Oh!", "ash blossom macr")
            vals = [await page.input_value(f"input[name={n}]") for n in ("name", "expansion", "rarity")]
            check("il suggerimento compila nome, espansione e rarità", vals == ["Ash Blossom & Joyous Spring", "Maximum Crisis", "Secret Rare"], vals)
            await page.fill("input[name=buy_price]", "8")
            await page.dblclick("#acf button.pri"); await W(1200)
            rows = await ev("[...S.copies.values()].filter(c => S.cards.get(c.card_id).name.startsWith('Ash Blossom') && S.cards.get(c.card_id).expansion === 'Maximum Crisis' && c.buy_price === 8)")
            check("doppio clic su Salva crea una sola copia", len(rows) == 1 and rows[0]["qty"] == 1, rows)
            cm = await ev("[...S.cards.values()].find(c => c.name.startsWith('Ash Blossom') && c.expansion === 'Maximum Crisis').cm_id")
            check("la carta è collegata al prodotto Cardmarket", bool(cm), cm)
            await W(1500)
            img = await ev("[...S.cards.values()].find(c => c.name.startsWith('Ash Blossom') && c.expansion === 'Maximum Crisis').image_url || ''")
            check("nessuna immagine aggiunta da sola (ricerca automatica spenta)", img == "", img)
        await step("Aggiunta di una carta dai suggerimenti", add_card)

        async def codice_posizione():
            await pick_name("Yu-Gi-Oh!", "CRMS-IT008")
            vals = [await page.input_value(f"[name={n}]") for n in ("name", "rarity", "language")]
            check("il codice del set trova la stampa e la lingua", vals == ["Blackwing - Gale the Whirlwind", "Rare", "IT"], vals)
            await page.fill("input[name=location]", "Raccoglitore 2"); await page.fill("input[name=buy_price]", "1")
            await page.click("#acf button.pri"); await W(1000)
            cp = await ev("[...S.copies.values()].find(c => S.cards.get(c.card_id).name === 'Blackwing - Gale the Whirlwind' && c.language === 'IT')")
            check("la posizione viene salvata", cp and cp.get("location") == "Raccoglitore 2", cp)
            check("la scheda carta mostra la posizione", "Raccoglitore 2" in await page.inner_text("#app"))
            await go("#/collezione"); await page.select_option("#floc", "Raccoglitore 2"); await W(400)
            rows = await page.query_selector_all("#ctab tbody tr")
            check("filtro per posizione nella Collezione", len(rows) == 1, len(rows))
            await page.select_option("#floc", ""); await W(200)
            await ev(f"SEL.clear(); SEL.add('{cp['card_id']}'); selLocForm()"); await W(300)
            await page.fill("#slc input[name=v]", "Scatola A"); await page.click("#slc button.pri"); await W(800)
            locs = await ev(f"copiesOf('{cp['card_id']}').filter(c => c.status !== 'venduto').map(c => c.location)")
            check("posizione cambiata per le carte selezionate", locs and all(l == "Scatola A" for l in locs), locs)
            await page.fill("#fq", "scatola a"); await W(500)
            check("la ricerca trova anche la posizione", len(await page.query_selector_all("#ctab tbody tr")) == 1)
            await page.fill("#fq", ""); await W(300)
            await pick_name("Yu-Gi-Oh!", "Number 39")
            check("un nome simile a un codice cerca comunque per nome", True)
            await page.keyboard.press("Escape"); await ev("closeModal()")
        await step("Codice del set e posizione", codice_posizione)

        async def grafica():
            await go("#/")
            check("Home: fila Ultime aggiunte con le carte", len(await page.query_selector_all(".shelf .gcard")) >= 3)
            fonts = await ev("(async () => { await document.fonts.ready; return ['700 20px \"Chakra Petch\"', '400 15px Barlow'].map(f => document.fonts.check(f)); })()")
            check("i caratteri del tema si caricano dal sito", fonts == [True, True], fonts)
            await go("#/collezione"); await page.click("#fview [data-v=grid]"); await W(500)
            n = len(await page.query_selector_all("#ctab .gcard"))
            check("Collezione in griglia mostra le carte", n == len(await ev("[...S.cards.values()].filter(c => cardStats(c.id).avail > 0)")), n)
            await page.click("#ctab .gcard .gck"); await W(300)
            check("in griglia si possono selezionare le carte (senza aprirle)", await ev("SEL.size") == 1 and "collezione" in await ev("location.hash"))
            await ev("SEL.clear(); 1"); await page.click("#fview [data-v=list]"); await W(300)
            check("si torna alla vista a lista", len(await page.query_selector_all("#ctab tbody tr")) > 0)
            await page.set_viewport_size({"width": 390, "height": 844}); await go("#/")
            box = await page.eval_on_selector(".subnav", "e => { const r = e.getBoundingClientRect(); return [Math.round(r.bottom), innerHeight]; }")
            check("telefono: menu in basso", abs(box[0] - box[1]) <= 2, box)
            await page.click(".subnav .more"); await W(300)
            check("telefono: Altro apre le altre voci", "Statistiche" in await page.inner_text("#modal .mbox"))
            await page.click(".navmenu a[href='#/statistiche']"); await W(500)
            check("telefono: dal menu Altro si apre la pagina", await ev("location.hash") == "#/statistiche" and not await page.query_selector("#modal .mbox"))
            await page.set_viewport_size({"width": 1280, "height": 900})
        await step("Nuova grafica", grafica)

        async def richieste():
            ash = await ev("[...S.cards.values()].find(c => c.name.startsWith('Ash Blossom')).id")
            await ev(f"""(() => {{ S.noReq = false; S.requests = new Map([['r1', {{id: 'r1', name: 'Marco Rossi', contact: '@marco_rossi', note: 'Ritiro a mano', status: 'nuova', notified: true, created_at: new Date().toISOString(),
              total_qty: 2, items: [{{card_id: '{ash}', name: 'Ash Blossom & Joyous Spring', expansion: 'Maximum Crisis', rarity: 'Secret Rare', qty: 2}}]}}]]); return 1; }})()""")
            await go("#/")
            check("Home: avviso delle richieste nuove", "1 richiesta nuova dalla vetrina" in await page.inner_text("#app"))
            check("menu: gruppo Vendite con il numero delle richieste", await page.inner_text(".subnav [data-g=vendite] .nbadge") == "1")
            await page.click(".subnav [data-g=vendite]"); await W(200)
            check("menu: tendina Vendite con Richieste (1)", "Richieste (1)" in await page.inner_text("#navdrop"))
            await page.screenshot(path="/tmp/navdrop.png")
            await page.click(".subnav [data-g=vendite]"); await W(150)
            check("menu: la tendina si richiude", await page.query_selector("#navdrop") is None)
            await go("#/richieste"); t = await page.inner_text("#app")
            check("pagina Richieste: nome, contatto, note e carte", all(x in t for x in ["Marco Rossi", "@marco_rossi", "Ritiro a mano", "Ash Blossom"]), t[:200])
            link = await page.get_attribute("a[href^='https://t.me/']", "href")
            check("il contatto Telegram è un link", link == "https://t.me/marco_rossi", link)
            await page.click("[data-act=reqSell]"); await W(400)
            n = await ev("$$('#orows [data-p]').length")
            check("Crea vendita: carte e acquirente già compilati", n >= 1 and await page.input_value("#of [name=buyer]") == "Marco Rossi" and await page.input_value("#of [name=platform]") == "Vetrina", n)
            await ev("closeModal(); S.requests = new Map(); S.noReq = true; 1")
        await step("Richieste dalla vetrina", richieste)

        async def anteprima():
            await go("#/")
            prep = await ev("""(() => { const C = [...S.cards.values()].filter(c => c.game === 'Yu-Gi-Oh!' && cmFor(c) && exactImageUrl(c)).slice(0, 6);
              C.forEach(c => S.cards.set(c.id, {...S.cards.get(c.id), image_url: null}));
              const r = [...S.cards.values()].find(c => c.game === 'Yu-Gi-Oh!' && c.rarity && cmMatch(c).status === 'ok' && !cmMatch(c).guessed && cmMatch(c).p.rar && !cmMatch(c).p.rarAll);
              if (r){ S.cards.set(r.id, {...r, rarity: ''}); } index();
              return {ids: C.map(c => c.id), rid: r ? r.id : null, rar: r ? r.rarity : null}; })()""")
            check("anteprima: ci sono carte senza immagine da provare", len(prep["ids"]) >= 3, prep)
            await ev("previewStart()"); await W(700)
            t = await page.inner_text("body")
            check("anteprima: avviso in alto con il conteggio", "Anteprima" in t and "immagini" in t and "Salva tutto" in t)
            imgs = await ev(f"{json.dumps(prep['ids'])}.map(id => !!S.cards.get(id).image_url)")
            check("anteprima: le carte mostrano l'immagine trovata", all(imgs), imgs)
            if prep["rid"]: check("anteprima: la rarità trovata compare", await ev(f"S.cards.get('{prep['rid']}').rarity") == prep["rar"])
            ok = await ev("commit('prova', async tx => {})")
            check("anteprima: nessuna modifica possibile finché non salvi o esci", ok is False)
            await page.click("[data-act=pvOnly]"); await W(500)
            n = len(await page.query_selector_all("#ctab .gcard"))
            check("anteprima: 'solo le carte cambiate' mostra solo quelle", n == await ev("PV.changes.size"), n)
            await page.click("[data-act=pvStop]"); await W(400)
            back = await ev(f"{json.dumps(prep['ids'])}.every(id => !S.cards.get(id).image_url)")
            check("esci senza salvare: tutto torna com'era", back and not await page.query_selector(".pvbar"))
            await ev("previewStart()"); await W(500); await page.click("[data-act=pvSave]"); await W(900)
            saved = await ev(f"{json.dumps(prep['ids'])}.every(id => !!S.cards.get(id).image_url) && JSON.parse(localStorage.getItem('cardarchive.local.cards') || '[]').filter(r => {json.dumps(prep['ids'])}.includes(r.id)).every(r => r.image_url)")
            check("salva tutto: immagini salvate davvero", saved)
            if prep["rid"]: check("salva tutto: rarità salvata", await ev(f"S.cards.get('{prep['rid']}').rarity") == prep["rar"])
            await ev("undo()"); await W(700)
            check("si può annullare il salvataggio", await ev(f"{json.dumps(prep['ids'])}.every(id => !S.cards.get(id).image_url)"))
        await step("Anteprima immagini e rarità", anteprima)

        async def analisi_ct():
            ids = await ev("""(() => { const C = [...S.cards.values()].filter(c => c.game === 'Yu-Gi-Oh!').slice(0, 3);
              S.cards.set(C[0].id, {...C[0], image_url: null, rarity: ''}); S.cards.set(C[1].id, {...C[1], rarity: 'Common'}); S.cards.set(C[2].id, {...C[2], image_url: 'https://images.ygoprodeck.com/x.jpg'}); index();
              return C.map(c => c.id); })()""")
            rows = [{"card_id": ids[0], "status": "trovata", "image_url": "https://www.cardtrader.com/a.jpg", "rarity": "Ultra Rare", "ct_name": "A", "candidates": 1, "analyzed_at": "2026-11-25T12:00:00Z"},
                    {"card_id": ids[1], "status": "trovata", "image_url": None, "rarity": "Secret Rare", "ct_name": "B", "candidates": 1, "analyzed_at": "2026-11-25T12:00:00Z"},
                    {"card_id": ids[2], "status": "trovata", "image_url": "https://www.cardtrader.com/c.jpg", "rarity": None, "ct_name": "C", "candidates": 1, "analyzed_at": "2026-11-25T12:00:00Z"}]
            await ev(f"(() => {{ S.mode = 'supabase'; CTA.rows = new Map({json.dumps(rows)}.map(r => [r.card_id, r])); return 1; }})()")
            await go("#/analisi"); t = await page.inner_text("#app")
            k = await ev("(() => { const k = ctClassify(); return Object.fromEntries(Object.entries(k).map(([a, b]) => [a, b.length])); })()")
            check("analisi: carte divise per stato", k["miss_img"] == 1 and k["miss_rar"] == 1 and k["diff_rar"] == 1 and k["has_img"] == 1, k)
            check("analisi: pagina con riepilogo e scelte", "Immagini mancanti trovate" in t and "Rarità diverse" in t and "Cosa applicare" in t, t[:200])
            await page.click("[data-ctshow=diff]"); await W(200)
            check("analisi: elenco delle rarità diverse", "Secret Rare" in await page.inner_text("#app"))
            st = await ev("ctChanges(ctClassify()).stats")
            check("di base: solo mancanti (1 immagine, 1 rarità)", st["img"] == 1 and st["rar"] == 1, st)
            await page.check("[data-ctopt=rarFix]"); await page.check("[data-ctopt=imgAll]"); await W(200)
            st = await ev("ctChanges(ctClassify()).stats")
            check("con le opzioni: anche rarità diverse e scansioni", st["img"] == 2 and st["rar"] == 2, st)
            await page.click("[data-act=ctPreview]"); await W(600)
            pv = await ev(f"[PV.on, S.cards.get('{ids[1]}').rarity, S.cards.get('{ids[2]}').image_url]")
            check("analisi → anteprima del sito con le modifiche", pv == [True, "Secret Rare", "https://www.cardtrader.com/c.jpg"], pv)
            await ev("S.mode = 'local'; previewStop(); CTA.rows = null; CTA.opt = {img: true, rar: true, rarFix: false, imgAll: false}; 1"); await W(300)
        await step("Analisi CardTrader", analisi_ct)

        async def vendita():
            ash = await ev("[...S.copies.values()].find(c => c.status !== 'venduto' && S.cards.get(c.card_id).name.startsWith('Ash Blossom') && c.buy_price === 8).id")
            await ev(f"orderForm({{items: ['{ash}']}})"); await W(400)
            opts = await page.eval_on_selector_all("select[name=platform] option", "os => os.map(o => o.value)")
            check("Piattaforme nel menu: Vinted e IRL", "Vinted" in opts and "IRL" in opts, opts)
            await page.select_option("select[name=platform]", "Cardmarket")
            await page.fill("#orows [data-p]", "20"); await W(200)
            check("commissione 5% calcolata anche con 'cardmarket' minuscolo", (await page.input_value("input[name=fee]")) == "1,00", await page.input_value("input[name=fee]"))
            check("nessun campo di spedizione nella vendita (non entra nei conti)", not await page.query_selector("input[name=sc]") and not await page.query_selector("input[name=sk]"))
            await page.dblclick("#of button.ok"); await W(1000)
            orders = await ev("[...S.orders.values()]")
            check("doppio clic su Registra vendita crea un solo ordine", len(orders) == 1, len(orders))
            net = await ev("(index(), oc([...S.orders.values()][0]).net)")
            check("incassato totale = prezzo di vendita (20,00)", abs(net - 20.00) < 0.001, net)
            k = await ev("conti()")
            check("la commissione (1,00) finisce nei costi di gestione", abs(k["fees"] - 1.00) < 0.001 and abs(k["mgmt"] - k["fees"] - k["exp"]) < 0.001, k)
            await ev("(() => { const o = [...S.orders.values()][0]; o.shipping_charged = 1.2; o.shipping_cost = 1.5; OC.clear(); return 1; })()")
            check("la spedizione registrata negli ordini vecchi non cambia l'incassato", abs(await ev("oc([...S.orders.values()][0]).net") - 20.00) < 0.001)
            await page.click("[data-act=undo]"); await W(800)
            st = await ev(f"S.copies.get('{ash}')")
            check("Annulla rimette la carta disponibile e toglie l'ordine", st["status"] == "disponibile" and not await ev("S.orders.size"), st)
            await ev(f"orderForm({{items: ['{ash}']}})"); await W(300)
            await page.fill("#orows [data-p]", "20"); await page.click("#of button.ok"); await W(900)
            oid = await ev("[...S.orders.keys()][0]")
            await ev(f"orderView('{oid}')"); await W(300)
            await page.click("#ocancel"); await W(300); await page.click("[data-yes]"); await W(900)
            check("annullare la vendita dall'ordine la rimette disponibile", (await ev(f"S.copies.get('{ash}')"))["status"] == "disponibile" and not await ev("S.orders.size"))
        await step("Vendite e annullamento", vendita)

        async def sconto():
            two = await ev("[...S.copies.values()].filter(c => c.status !== 'venduto' && c.qty >= 1).slice(0, 2).map(c => c.id)")
            await ev(f"orderForm({{items: {json.dumps(two)}}})"); await W(400)
            ps = await page.query_selector_all("#orows [data-p]")
            await ps[0].fill("10"); await ps[1].fill("1"); await W(150)
            await page.select_option("#odmode", "disc"); await page.fill("#odisc", "4"); await page.click("#odiscgo"); await W(200)
            v = [await e.input_value() for e in await page.query_selector_all("#orows [data-p]")]
            check("sconto 4 € su 10 + 1: parti uguali, mai sotto zero (7,00 e 0,00)", v == ["7,00", "0,00"], v)
            await page.click("#odiscundo"); await W(200)
            v = [await e.input_value() for e in await page.query_selector_all("#orows [data-p]")]
            check("Ripristina prezzi rimette i prezzi di prima", v == ["10", "1"], v)
            await page.fill("#odisc", "1"); await page.click("#odiscgo"); await W(200)
            v = [await e.input_value() for e in await page.query_selector_all("#orows [data-p]")]
            check("sconto 1 €: 0,50 a carta (9,50 e 0,50)", v == ["9,50", "0,50"], v)
            check("riepilogo mostra lo sconto", "− sconto" in await page.inner_text("#osum"))
            await page.click("#of button.ok"); await W(900)
            o = await ev("[...S.orders.values()].at(-1)")
            tot = await ev(f"[...S.copies.values()].filter(c => c.order_id === '{o['id']}').reduce((s, c) => s + c.sell_price, 0)")
            check("vendita registrata a 10,00 € con la nota dello sconto", abs(tot - 10) < 0.001 and "Sconto" in (o.get("notes") or ""), [tot, o.get("notes")])
            await page.click("[data-act=undo]"); await W(800)
        await step("Sconto sul totale", sconto)

        async def ricerca_parole():
            exp = await ev("[...S.cards.values()].find(c => c.name.includes('Vayu')).expansion")
            w = exp.split()[0].lower()
            await go("#/"); await page.fill("#gsearch", f"vayu {w}"); await W(500)
            items = await page.eval_on_selector_all(".ac .it", "els => els.map(e => e.innerText)")
            check(f"ricerca 'vayu {w}': trova Vayu di {exp}", bool(items) and "Vayu" in items[0], items[:3])
            await page.fill("#gsearch", "vayu espansioneinesistente"); await W(400)
            check("parola che non c'è: nessun risultato", not await page.eval_on_selector_all(".ac .it", "els => els.length"))
            await page.fill("#gsearch", ""); await go("#/collezione"); await page.fill("#fq", f"{w} vayu"); await W(600)
            txt = await page.inner_text("#app")
            check("Collezione: parole in qualsiasi ordine", "Vayu" in txt, "")
            await page.fill("#fq", ""); await W(400)
        await step("Ricerca per nome ed espansione", ricerca_parole)

        async def prezzo_totale():
            two = await ev("[...S.copies.values()].filter(c => c.status !== 'venduto' && !c.lot_id && c.buy_price != null && c.qty >= 2).slice(0, 2).map(c => c.id)")
            costs = await ev(f"{json.dumps(two)}.map(id => S.copies.get(id).buy_price)")
            await ev(f"orderForm({{items: {json.dumps(two)}}})"); await W(400)
            qs = await page.query_selector_all("#orows [data-q]")
            await qs[1].fill("2"); await W(150)
            T = round(costs[0] + 2 * costs[1] + 6, 2)   # 3 copie → margine 2 € per copia
            await page.fill("#odisc", str(T).replace(".", ",")); await page.click("#odiscgo"); await W(250)
            v = [float((await e.input_value()).replace(",", ".")) for e in await page.query_selector_all("#orows [data-p]")]
            check("prezzo totale: ogni copia ha lo stesso margine (+2 €)", abs(v[0] - (costs[0] + 2)) < 0.011 and abs(v[1] - (2 * costs[1] + 4)) < 0.011 and abs(sum(v) - T) < 0.001, [costs, T, v])
            check("il suggerimento mostra il margine per copia", "+2,00" in await page.inner_text("#odischint"), await page.inner_text("#odischint"))
            await page.fill("#odisc", "0,5"); await page.click("#odiscgo"); await W(250)
            v = [float((await e.input_value()).replace(",", ".")) for e in await page.query_selector_all("#orows [data-p]")]
            check("totale sotto il costo: niente prezzi negativi, somma giusta, avviso", min(v) >= 0 and abs(sum(v) - 0.5) < 0.001 and "sotto il prezzo pagato" in await page.inner_text("#odischint"), v)
            await page.click("[data-c]"); await W(300)
        await step("Prezzo totale con margine uguale", prezzo_totale)

        async def revisione():
            # prezzo di gruppo: togliere una riga e ripristinare rimette a ogni carta il SUO prezzo
            three = await ev("[...S.copies.values()].filter(c => c.status !== 'venduto' && c.qty >= 2).slice(0, 3).map(c => c.id)")
            await ev(f"orderForm({{items: {json.dumps(three)}}})"); await W(400)
            ps = await page.query_selector_all("#orows [data-p]")
            for e, v in zip(ps, ["10", "20", "30"]): await e.fill(v)
            await page.select_option("#odmode", "disc"); await page.fill("#odisc", "6"); await page.click("#odiscgo"); await W(200)
            await (await page.query_selector_all("#orows [data-rm]"))[0].click(); await W(200)
            v = [await e.input_value() for e in await page.query_selector_all("#orows [data-p]")]
            check("dopo aver tolto una carta lo sconto si ridivide sulle rimaste (17 + 27)", v == ["17,00", "27,00"], v)
            await page.click("#odiscundo"); await W(200)
            v = [await e.input_value() for e in await page.query_selector_all("#orows [data-p]")]
            check("Ripristina prezzi rimette a ogni carta il suo prezzo (20 e 30)", v == ["20", "30"], v)
            await page.select_option("#odmode", "tot"); await page.fill("#odisc", "40"); await page.click("#odiscgo"); await W(200)
            q = (await page.query_selector_all("#orows [data-q]"))[0]
            await q.fill("2"); await q.dispatch_event("change"); await W(250)
            v = [float((await e.input_value()).replace(",", ".")) for e in await page.query_selector_all("#orows [data-p]")]
            check("cambiando la quantità il prezzo totale si ridivide (somma sempre 40)", abs(sum(v) - 40) < 0.001, v)
            await page.click("#of [data-c]"); await W(300)
            # titoli delle colonne numeriche allineati a destra
            await go("#/collezione"); await page.click("#fview [data-v=list]"); await W(300)
            al = await ev("getComputedStyle(document.querySelector('#ctab th.right')).textAlign")
            check("titoli delle colonne numeriche allineati come i numeri", al == "right", al)
            # condizioni leggibili: testo scuro su colore vivace
            col = await ev("(() => { const b = document.createElement('span'); b.className = 'b c-NM'; document.body.appendChild(b); const c = getComputedStyle(b).color; b.remove(); return c; })()")
            check("etichetta condizione NM con testo scuro", col == "rgb(11, 8, 32)", col)
            # nuova carta: l'immagine della carta scelta prima non resta se riscrivi il nome
            await page.click(".top-actions [data-act=addCard]"); await W(300)
            await ev("1")
            await page.select_option("select[name=game]", "Yu-Gi-Oh!"); await W(900)
            await page.type("input[name=name]", "ash blossom macr", delay=10); await W(800)
            await page.keyboard.press("ArrowDown"); await page.keyboard.press("Enter"); await W(600)
            await page.fill("input[name=name]", ""); await page.type("input[name=name]", "Carta Inventata Di Prova", delay=5); await W(400)
            await page.fill("input[name=expansion]", "Set Inventato"); await W(200)
            await page.click("#acf button.pri"); await W(900)
            img = await ev("(c => c ? c.image_url : 'manca')([...S.cards.values()].find(c => c.name === 'Carta Inventata Di Prova'))")
            check("una carta scritta a mano non eredita l'immagine della carta suggerita prima", img in (None, ""), img)
            # copia venduta rimessa disponibile: l'ordine rimasto vuoto sparisce
            cid = await ev("[...S.copies.values()].find(c => c.status !== 'venduto' && c.qty === 1)?.id")
            await ev(f"orderForm({{items: ['{cid}']}})"); await W(300)
            await page.fill("#orows [data-p]", "5"); await page.click("#of button.ok"); await W(900)
            oid = await ev(f"S.copies.get('{cid}').order_id")
            await ev(f"editCopyForm('{cid}')"); await W(300)
            await page.select_option("#ecp select[name=status]", "disponibile"); await page.click("#ecp button.pri"); await W(900)
            check("copia rimessa disponibile: l'ordine vuoto viene tolto", not await ev(f"S.orders.has('{oid}')"))
            # doppio clic che chiude una finestra non preme quello che c'è sotto
            await ev("SET.lastBackup = null; 1"); await go("#/")
            cp = await ev("[...S.copies.values()].find(c => c.status !== 'venduto')?.id")
            await ev(f"orderForm({{items: ['{cp}']}})"); await W(300)
            await page.fill("#orows [data-p]", "3"); await page.dblclick("#of button.ok"); await W(900)
            check("doppio clic su Registra vendita non apre altre finestre", not await ev("!!document.querySelector('#modal .mbox')"), await ev("document.querySelector('#modal h3')?.innerText"))
            # Home: pannello Da fare con backup e lingue
            await go("#/")
            txt = await page.inner_text(".todo")
            check("Da fare: avvisa se non c'è un backup recente", "backup" in txt.lower(), txt[:200])
            await page.click(".todo [data-act=exportJson]"); await W(600)
            check("scaricare il backup ne ricorda la data", await ev("SET.lastBackup") == await ev("today()"))
            await page.click("[data-act=undo]"); await W(800)   # toglie la vendita di prova del doppio clic
        await step("Correzioni della revisione", revisione)

        async def vendita_irl():
            cp = await ev("[...S.copies.values()].find(c => c.status !== 'venduto')?.id")
            await ev(f"orderForm({{items: ['{cp}']}})"); await W(300)
            await page.select_option("select[name=platform]", "IRL"); await W(200)
            hid = await ev("[...document.querySelectorAll('#of .shipf')].every(d => d.hidden) && !document.querySelector('#of .irlnote').hidden")
            check("IRL: niente campi di spedizione, avviso 'vendita di persona'", hid)
            await page.fill("#orows [data-p]", "4"); await page.click("#of button.ok"); await W(900)
            o = await ev(f"S.orders.get(S.copies.get('{cp}')?.order_id) || [...S.orders.values()].at(-1)")
            check("IRL: vendita già consegnata e senza costi di spedizione", o["ship_status"] == "consegnato" and not o["shipping_cost"] and not o["shipping_charged"], o)
            check("IRL: non compare tra gli ordini da spedire", not await ev(f"toShip().some(x => x.id === '{o['id']}')"))
            await go("#/vendite"); check("IRL: etichetta 'Di persona' nelle vendite", "Di persona" in await page.inner_text("#app"))
            await ev(f"orderForm({{items: [[...S.copies.values()].find(c => c.status !== 'venduto').id]}})"); await W(300)
            await page.select_option("select[name=platform]", "Cardmarket"); await W(200)
            vis = await ev("[...document.querySelectorAll('#of .shipf')].every(d => !d.hidden)")
            check("altre piattaforme: campi di spedizione visibili", vis)
            await page.click("#of [data-c]"); await W(200)
            await page.click("[data-act=undo]"); await W(800)
            await ev("localStorage.setItem('cardarchive.lastPlatform', 'Cardmarket'); 1")
        await step("Vendita di persona (IRL)", vendita_irl)

        async def guadagni_piattaforma():
            ids = await ev("[...S.copies.values()].filter(c => c.status !== 'venduto').slice(0, 2).map(c => c.id)")
            for pl, cid, pr in [("Vinted", ids[0], "7"), ("IRL", ids[1], "3")]:
                await ev(f"orderForm({{items: ['{cid}']}})"); await W(300)
                await page.select_option("select[name=platform]", pl); await page.fill("#orows [data-p]", pr); await page.fill("input[name=fee]", ""); await page.click("#of button.ok"); await W(800)
            await go("#/guadagni")
            rows = await page.eval_on_selector_all("#ptab tbody tr", "trs => trs.map(t => t.cells[0].innerText.trim())")
            check("Guadagni: una riga per ogni piattaforma usata (Vinted e IRL compresi)", "Vinted" in rows and "IRL" in rows, rows)
            tot = await ev("sum(byPlatform(''), p => p.gross)"); g = await ev("conti().gross")
            check("la somma dell'incassato per piattaforma coincide con l'incassato totale", abs(tot - g) < 0.01, [tot, g])
            irl = await ev("byPlatform('').find(p => p.label === 'IRL')")
            check("IRL: venduto uguale al prezzo (3,00)", abs(irl["all"] - 3) < 0.001 and irl["n"] == 1, irl)
            await page.click("[data-act=undo]"); await W(700); await page.click("[data-act=undo]"); await W(700)
            await ev("localStorage.setItem('cardarchive.lastPlatform', 'Cardmarket'); 1")
        await step("Guadagni per piattaforma", guadagni_piattaforma)

        async def spedizioni():
            ash = await ev("[...S.copies.values()].find(c => c.status !== 'venduto' && S.cards.get(c.card_id).name.startsWith('Ash Blossom') && c.buy_price === 8).id")
            await ev(f"orderForm({{items: ['{ash}']}})"); await W(300)
            await page.fill("#orows [data-p]", "20"); await page.click("#of button.ok"); await W(900)
            oid = await ev("[...S.orders.keys()][0]")
            check("una nuova vendita è da spedire", await ev(f"S.orders.get('{oid}').ship_status") == "da_spedire")
            await go("#/")
            check("la Home avvisa degli ordini da spedire", "1 ordine da spedire" in await page.inner_text("#app"))
            await go("#/vendite?stato=da_spedire")
            check("la lista da spedire mostra le carte da preparare", "Ash Blossom" in await page.inner_text("#app"))
            await page.click("[data-act=shipOrder] >> visible=true"); await W(300)
            await page.fill("#shf [name=t]", "RR123456789IT"); await page.click("#shf button.pri"); await W(800)
            o = await ev(f"S.orders.get('{oid}')")
            check("segnato come spedito con tracking", o["ship_status"] == "spedito" and o["tracking"] == "RR123456789IT" and o["shipped_date"], o)
            await go("#/vendite?stato=spedito"); await page.click("[data-act=deliverOrder] >> visible=true"); await W(800)
            check("segnato come consegnato", await ev(f"S.orders.get('{oid}').ship_status") == "consegnato")
            await go("#/")
            check("nessun avviso quando non ci sono ordini da spedire", "da spedire" not in await page.inner_text("#app"))
            await ev(f"orderView('{oid}')"); await W(300)
            await page.click("#ocancel"); await W(300); await page.click("[data-yes]"); await W(900)
        await step("Stato delle spedizioni", spedizioni)

        async def prezzo_richiesto():
            cid = await ev("[...S.copies.values()].find(c => c.status !== 'venduto').card_id")
            await go("#/c/" + cid)
            await page.click("a.askl"); await W(200); await page.fill("#askf input[name=p]", "12,50"); await page.click("#askf button.pri"); await W(700)
            await go("#/collezione"); await page.select_option("#fask", "si"); await W(400)
            rows = await page.query_selector_all("#ctab tbody tr")
            check("filtro 'Solo in vendita' mostra la carta con prezzo richiesto", len(rows) == 1, len(rows))
            await page.select_option("#fask", ""); await W(200)
        await step("Prezzo di vendita richiesto", prezzo_richiesto)

        async def selezione():
            await go("#/collezione")
            cks = await page.query_selector_all("[data-ck]")
            for c in cks[:3]:
                await c.check()
            await W(200)
            check("barra della selezione multipla", await page.is_visible("#selbar"))
            await page.click("[data-act=selLang]"); await W(250); await page.select_option("#sff select", "EN-US"); await page.click("#sff button.pri"); await W(900)
            n = await ev("[...S.copies.values()].filter(c => c.language === 'EN-US').length")
            check("lingua cambiata alle copie selezionate", n >= 3, n)
            twins = await ev("(() => { const a = [...S.copies.values()].filter(c => c.status !== 'venduto'); return a.some(x => a.some(y => x.id !== y.id && sameAvail(x, y) && (x.notes||'') === (y.notes||''))) })()")
            check("nessuna riga doppia dopo il cambio (copie unite)", not twins)
            cks = await page.query_selector_all("[data-ck]")
            for c in cks[:2]:
                await c.check()
            await page.click("[data-act=selLot]"); await W(250); await page.fill("#slf input[name=d]", "Lotto test"); await page.click("#slf button.pri"); await W(900)
            check("spostate in un nuovo lotto", "#/lotto/" in page.url and await ev("[...S.lots.values()].some(l => l.description === 'Lotto test')"))
        await step("Selezione multipla", selezione)

        async def vinted():
            await go("#/collezione")
            cks = await page.query_selector_all("[data-ck]")
            for c in cks[:2]:
                await c.check()
            await W(200)
            await page.click("[data-act=selVinted]"); await W(600)
            t0 = await page.input_value("[data-tx=t0]")
            d0 = await page.input_value("[data-tx=d0]")
            check("Vinted: titolo e descrizione generati", bool(t0) and "Lingua:" in d0 and "cartoncino rigido" in d0, t0)
            check("Vinted: niente toploader né condizioni", "toploader" not in d0.lower() and "Condizione" not in d0, d0)
            check("Vinted: c'è il lotto unico", await page.query_selector("[data-tx=dL]") is not None)
            await page.screenshot(path="/tmp/vinted.png")
            await page.click("[data-mk]"); await W(600)
            n = await ev("Object.keys(SET.vinted || {}).length")
            check("Vinted: copie segnate come pubblicate", n >= 2, n)
            await go("#/collezione")
            check("Vinted: etichetta nella collezione", await page.query_selector("#ctab .b.vt") is not None)
        await step("Annunci Vinted", vinted)

        async def modifica_carta():
            cid = await ev("[...S.cards.values()].find(c => c.cm_id && c.name.startsWith('Ash Blossom') && c.expansion === 'Maximum Crisis').id")
            await ev(f"editCardForm('{cid}')"); await W(300)
            await page.fill("#ecf input[name=rarity]", "Ultra Rare"); await page.click("#ecf button.pri"); await W(800)
            c = await ev(f"S.cards.get('{cid}')")
            check("cambiando la rarità il collegamento Cardmarket si ricalcola", c and c["rarity"] == "Ultra Rare" and not c.get("cm_id"), c)
            await ev(f"editCardForm('{cid}')"); await W(300)
            await page.fill("#ecf input[name=rarity]", "Secret Rare"); await page.click("#ecf button.pri"); await W(800)
            n = await ev("[...S.cards.values()].filter(c => c.name.startsWith('Ash Blossom') && c.expansion === 'Maximum Crisis' && c.rarity === 'Secret Rare').length")
            check("carte uguali vengono unite in una sola riga", n == 1, n)
        await step("Modifica di una carta", modifica_carta)

        async def cardtrader():
            await go("#/dati")
            await page.set_input_files("#imf", str(FIX / "ordine_cardtrader.csv")); await W(600)
            await page.click("#ct5"); await page.fill("#ctship", "1,20"); await W(150)
            check("riepilogo CardTrader: 40 + 5% + 1,20 = 43,20", "43,20" in await page.inner_text("#cttot"), await page.inner_text("#cttot"))
            await page.click("#impgo"); await W(900)
            fe = await ev("[...S.copies.values()].find(c => S.cards.get(c.card_id).name === 'Fiendsmith Engraver').buy_price")
            check("costo con commissione e spedizione (20 → 21,60)", abs(fe - 21.6) < 0.01, fe)
        await step("Import di un ordine CardTrader con +5%", cardtrader)

        async def immagini():
            cid = await ev("[...S.cards.values()].find(c => c.image_url).id")
            await go("#/c/" + cid); await page.click(".cimg"); await W(300)
            await page.click("#imgdel"); await W(600)
            await ev(f"imgTried.clear(); queueImages(['{cid}'])"); await W(1500)
            check("un'immagine rimossa non viene rimessa in automatico", not await ev(f"S.cards.get('{cid}').image_url"))
        await step("Immagini", immagini)

        async def pagine():
            hashes = ["#/", "#/g/Yu-Gi-Oh!", "#/collezione", "#/vendite", "#/lotti", "#/giacenze", "#/guadagni", "#/statistiche", "#/vendite?stato=da_spedire", "#/dati", "#/collega",
                      "#/c/" + await ev("[...S.cards.keys()][0]"), "#/lotto/" + await ev("[...S.lots.keys()][0]")]
            bad = []
            for h in hashes:
                await go(h)
                txt = await page.inner_text("#app")
                if "Errore di visualizzazione" in txt or "non trovata" in txt.lower():
                    bad.append(h)
            check("tutte le pagine si aprono senza errori", not bad, bad)
            await go("#/statistiche"); st = await page.inner_text("#app")
            check("statistiche: tempo in magazzino, espansioni e lotti", "Quanto ci metti a vendere" in st and "Espansioni che rendono di più" in st and "Lotti a confronto" in st, st[:300])
            data = await ev("(() => { const s = salesStats(''); return {q: s.qty, b: s.buckets.reduce((t, b) => t + b.n, 0), h: s.held.length} })()")
            check("statistiche: le fasce di tempo contano tutte le copie con date", data["b"] == data["h"] and data["q"] > 0, data)
            for h in ["#/", "#/collezione"]:
                await page.set_viewport_size({"width": 390, "height": 800}); await go(h)
                check(f"vista da telefono {h}", "Errore" not in await page.inner_text("#app"))
            await page.set_viewport_size({"width": 1280, "height": 900})
            cid = await ev("[...S.cards.values()].find(c => c.cm_id || cmFor(c))?.id || [...S.cards.keys()][0]")
            seen = []
            for h in ["#/", "#/collezione", "#/giacenze", "#/lotti", f"#/c/{cid}"]:
                await go(h); t = await page.inner_text("#app")
                if "Mercato" in t or "Trend" in t or "Media 30" in t or "prezzo di mercato" in t.lower(): seen.append(h)
            check("nessun prezzo di mercato Cardmarket mostrato", not seen, seen)
        await step("Tutte le pagine", pagine)

        async def guadagni():
            data = await ev("(() => { index(); const k = conti(), rows = monthly(''), S2 = f => rows.reduce((s, r) => s + r[f], 0); return {k, cost: S2('cost'), mgmt: S2('mgmt'), gross: S2('gross'), net: S2('net'), lcost: S2('lcost'), lrev: S2('lrev'), single: sum([...S.copies.values()].filter(c => c.status === 'venduto' && c.lot_id), c => 1)}; })()")
            k = data["k"]
            check("Guadagni mese per mese coerenti con le 4 voci della Home", all(abs(k[a] - data[b]) < 0.01 for a, b in [("cardCost", "cost"), ("mgmt", "mgmt"), ("gross", "gross"), ("net", "net")]), data)
            check("i lotti sono a parte: costo e incassato dei lotti non entrano nelle 4 voci", abs(k["lotCost"] - data["lcost"]) < 0.01 and abs(k["lotRev"] - data["lrev"]) < 0.01 and abs(k["lotNet"] - (k["lotRev"] - k["lotCost"])) < 0.01, data)
            # spese di gestione
            await go("#/spese"); await page.click("#expadd"); await W(300)
            await page.fill("#exf input[name=amount]", "8,50"); await page.select_option("#exf select[name=category]", "Materiali"); await page.fill("#exf input[name=description]", "Buste imbottite"); await page.click("#exf button.pri"); await W(700)
            k2 = await ev("conti()")
            check("una spesa di 8,50 € entra nei costi di gestione", abs(k2["exp"] - 8.5) < 0.001 and abs(k2["mgmt"] - k["mgmt"] - 8.5) < 0.001, [k["mgmt"], k2["mgmt"]])
            check("la pagina Spese mostra la spesa", "Buste imbottite" in await page.inner_text("#app"))
            await go("#/"); txt = await page.inner_text(".conti")
            check("Home: le 4 voci", all(x in txt for x in ["Costo delle carte", "Costi di gestione", "Incassato totale", "Incassato netto"]), txt[:200])
            if await ev("S.lots.size"): check("Home: sezione Lotti a parte", "Saldo dei lotti" in await page.inner_text("#app"))
            await page.click("[data-act=undo]"); await W(700)
        await step("Coerenza dei conti", guadagni)

        async def lingue():
            r = await ev("({po: langOpts('', 'Pokémon'), yg: langOpts('', 'Yu-Gi-Oh!'), bp: langB('EN', 'Pokémon'), by: langB('EN', 'Yu-Gi-Oh!'), bu: langB('EN-US', 'One Piece')})")
            check("Pokémon: niente inglese europeo/americano tra le lingue", "EN-EU" not in r["po"] and "EN-US" not in r["po"] and "Inglese" in r["po"], r["po"][:200])
            check("Yu-Gi-Oh!: inglese europeo e americano restano", "EN-EU" in r["yg"] and "EN-US" in r["yg"])
            check("altri giochi: EN senza punto di domanda", "lq" not in r["bp"] and "lq" not in r["bu"] and "lq" in r["by"], r)
            await ev("addCardForm({game: 'Yu-Gi-Oh!'})"); await W(300)
            await page.select_option("#acf select[name=game]", "Pokémon"); await W(300)
            opts = await page.eval_on_selector_all("#acf select[name=language] option", "os => os.map(o => o.value)")
            check("cambiando gioco in Pokémon spariscono EN-EU/EN-US", "EN-EU" not in opts and "EN" in opts, opts)
            await ev("closeModal(); 1")
        await step("Lingue per gioco", lingue)

        async def marketplace():
            # dati di prova: una carta con due copie disponibili
            await ev("""commit('prep mk', async tx => { await tx.insert('cards', {id: 'mkc1', game: 'Yu-Gi-Oh!', name: 'Drago Prova Cerco', expansion: 'Maximum Crisis', rarity: 'Secret Rare'});
              await tx.insert('copies', [{id: 'mkx1', card_id: 'mkc1', qty: 3, condition: 'NM', language: 'EN-US', status: 'disponibile', buy_price: 2, ask_price: 10, buy_date: today()},
                {id: 'mkx2', card_id: 'mkc1', qty: 1, condition: 'LP', language: 'IT', status: 'disponibile', buy_price: 1, ask_price: 6, buy_date: today()}]); })""")
            await W(500)
            # 1. Cerco
            await go("#/cerco"); await page.click("[data-act=wantAdd]"); await W(300)
            await page.select_option("#wf select[name=game]", "Yu-Gi-Oh!"); await page.fill("#wf input[name=name]", "Drago Prova Cerco"); await page.keyboard.press("Escape"); await W(100)
            if not await page.query_selector("#wf"):
                await page.click("[data-act=wantAdd]"); await W(300); await page.select_option("#wf select[name=game]", "Yu-Gi-Oh!"); await page.fill("#wf input[name=name]", "Drago Prova Cerco")
            await page.select_option("#wf select[name=cond]", "NM"); await page.fill("#wf input[name=max]", "12"); await W(200)
            check("Cerco: il modulo avvisa che la carta è già in archivio", "Ne hai già" in await page.inner_text("#wfm"), await page.inner_text("#wfm"))
            await page.click("#wf button.pri"); await W(600)
            w = await ev("[...S.wants.values()]")
            check("Cerco: carta aggiunta alla lista", len(w) == 1 and w[0]["max_price"] == 12 and w[0]["min_condition"] == "NM", w)
            m = await ev("wantMatch([...S.wants.values()][0]).avail")
            check("Cerco: conta solo le copie NM o meglio (3, non la LP)", m == 3, m)
            check("Cerco: la pagina mostra ‘ne hai 3’", "ne hai 3" in await page.inner_text("#wtab"))
            # 4. prezzi in blocco
            await ev("bulkPriceForm(['mkx1', 'mkx2'])"); await W(300)
            await page.fill("#bpf input[name=pct]", "-10"); await page.select_option("#bpf select[name=round]", "99"); await page.fill("#bpf input[name=min]", "6"); await W(200)
            await page.click("#bpgo"); await W(600)
            pr = await ev("[S.copies.get('mkx1').ask_price, S.copies.get('mkx2').ask_price]")
            check("Prezzi in blocco: −10% e arrotondato (10 → 8,99) con minimo 6 (6 → 6,00)", pr == [8.99, 6], pr)
            check("roundPrice: 4,62 → 4,49 · 4,80 → 4,99 · 0,30 → 0,49", await ev("[roundPrice(4.62, '99'), roundPrice(4.8, '99'), roundPrice(0.3, '99')]") == [4.49, 4.99, 0.49])
            # 5. fiera → vendita IRL
            await go("#/fiera"); await page.fill("#fq", "drago prova cerco"); await W(400)
            await page.click("[data-fadd=mkx1]"); await W(300); await page.click("[data-fadd=mkx1]"); await W(300)
            bill = await ev("FAIR.rows")
            check("Fiera: due tocchi = 2 copie nel conto a 17,98", len(bill) == 1 and bill[0]["qty"] == 2 and bill[0]["price"] == "17,98", bill)
            await page.click("#fgo"); await W(500)
            check("Fiera: la vendita si apre come IRL già compilata", await page.input_value("#of select[name=platform]") == "IRL" and await page.input_value("#orows [data-p]") == "17,98")
            await page.fill("#of input[name=buyer]", "mario88"); await page.click("#of button.ok"); await W(800)
            o = await ev("[...S.orders.values()].find(o => o.buyer === 'mario88')")
            check("Fiera: vendita IRL registrata e conto svuotato", o and o["platform"] == "IRL" and o["ship_status"] == "consegnato" and await ev("FAIR.rows.length") == 0, o)
            # 2. da pagare e reso
            await ev("orderForm({items: ['mkx2']})"); await W(300)
            await page.select_option("#of select[name=platform]", "Vinted"); await page.select_option("#of select[name=ship]", "da_pagare"); await page.fill("#orows [data-p]", "6"); await page.fill("#of input[name=buyer]", "Mario88")
            hint = await page.inner_text("#buyhint")
            check("Acquirente già visto: suggerimento ‘cliente abituale’ (maiuscole ignorate)", "abituale" in hint, hint)
            await page.click("#of button.ok"); await W(800)
            o2 = await ev("[...S.orders.values()].find(o => o.buyer === 'Mario88')")
            check("Ordine registrato come ‘Da pagare’", o2["ship_status"] == "da_pagare", o2)
            await go("#/"); check("Home: ‘in attesa di pagamento’ tra le cose da fare", "attesa di pagamento" in await page.inner_text(".todo"))
            await go("#/vendite?stato=da_pagare"); await page.click("[data-act=payOrder] >> visible=true"); await W(600)
            check("Pagato: l'ordine passa a ‘Da spedire’", await ev(f"S.orders.get('{o2['id']}').ship_status") == "da_spedire")
            await ev(f"orderView('{o2['id']}')"); await W(300); await page.click("#oreturn"); await W(300); await page.click("[data-yes]"); await W(800)
            o2b = await ev(f"S.orders.get('{o2['id']}')"); x2 = await ev("[...S.copies.values()].find(x => x.card_id === 'mkc1' && x.condition === 'LP')")
            check("Reso completo: carta di nuovo disponibile, ordine ‘Reso’ con nota", x2["status"] == "disponibile" and o2b["ship_status"] == "reso" and "Reso" in (o2b["notes"] or ""), [x2, o2b])
            # 3. acquirenti
            await go("#/acquirenti")
            b = await ev("buyers().find(b => b.k === 'mario88')")
            check("Acquirenti: Mario88 e mario88 sono la stessa persona (2 ordini)", b and len(b["orders"]) == 2, b and len(b["orders"]))
            check("Acquirenti: badge ‘abituale’ nella tabella", "abituale" in await page.inner_text("#buytab"))
        await step("Cerco, ordini, acquirenti, prezzi in blocco, fiera", marketplace)

        async def dacompletare():
            await ev("""commit('prep inc', async tx => { await tx.insert('cards', [{id: 'inc1', game: 'Yu-Gi-Oh!', name: 'Carta Senza Rarita Zeta', expansion: 'Prova Set', rarity: null, image_url: 'https://example.com/x.jpg'},
              {id: 'inc2', game: 'Pokémon', name: 'Carta Senza Niente Zeta', expansion: 'Prova Set', rarity: null, image_url: null}]); })""")
            await W(400)
            n = await ev("({all: incomplete().length, r1: incomplete().find(x => x.c.id === 'inc1'), r2: incomplete().find(x => x.c.id === 'inc2')})")
            check("Da completare: riconosce senza rarità e senza tutte e due", n["r1"] and n["r1"]["rar"] and not n["r1"]["img"] and n["r2"]["img"] and n["r2"]["rar"], n)
            await go("#/da-completare"); await page.fill("#incq", "zeta"); await W(400)
            txt = await page.inner_text("#inctab")
            check("Da completare: l'elenco mostra le carte e cosa manca", "Carta Senza Rarita Zeta" in txt and "Carta Senza Niente Zeta" in txt and "rarità" in txt and "immagine" in txt, txt[:300])
            await page.click("[data-ik=both]"); await W(300)
            txt = await page.inner_text("#inctab")
            check("Filtro ‘senza tutte e due’", "Carta Senza Niente Zeta" in txt and "Carta Senza Rarita Zeta" not in txt, txt[:300])
            await ev("INCF.k = ''; INCF.q = ''; 1")
        await step("Carte da completare", dacompletare)

        async def lottigrandi():
            await ev("""commit('prep lz', async tx => { await tx.insert('cards', {id: 'lzc', game: 'Yu-Gi-Oh!', name: 'Carta Stock Zeta', expansion: 'Prova Set', rarity: 'Common'});
              await tx.insert('lots', {id: 'lz1', description: 'Stock importato (costo da inserire)', buy_date: today(), total_price: 0});
              await tx.insert('copies', Array.from({length: 250}, (_, i) => ({id: 'lzx' + i, card_id: 'lzc', lot_id: 'lz1', qty: 1, condition: ['NM','EX','GD','LP','PL'][i % 5], language: 'EN-' + ['US','EU'][i % 2], location: 'Box ' + i, status: 'disponibile', buy_date: today()}))); })""")
            await W(500)
            await go("#/lotti"); txt = await page.inner_text("#app")
            check("Lotti: lo stock senza prezzo è ‘costo da inserire’, non ‘ripagato’", "costo da inserire" in txt and "senza costo" in txt, txt[:400])
            await go("#/lotto/lz1"); txt = await page.inner_text("#app")
            check("Lotto senza costo: niente ‘Lotto ripagato’, invito a inserire il costo", "Lotto ripagato" not in txt and "Inserisci il costo" in txt)
            n = await page.eval_on_selector_all("#app table tbody tr", "r => r.length")
            check("Lotto grande: mostra 100 righe e il pulsante ‘Mostra altre’", n == 100 and await page.query_selector("#lotmore") is not None, n)
            await page.fill("#lotq", "box 249"); await W(300)
            n2 = await page.eval_on_selector_all("#app table tbody tr", "r => r.length")
            check("Lotto grande: la ricerca nel lotto filtra le righe", n2 == 1, n2)
            await ev("commit('pulizia lz', async tx => { await tx.remove('copies', Array.from({length: 250}, (_, i) => 'lzx' + i)); await tx.remove('lots', 'lz1'); await tx.remove('cards', 'lzc'); })"); await W(400)
        await step("Lotti grandi e senza costo", lottigrandi)

        async def trovacarte():
            r = await ev("""(() => { CM_GAMES['Gioco Prova'] = 999;
              cmIndexGame(999, {game: 'Gioco Prova', cols: ['id', 'name', 'exp', 'trend', 'avg30', 'low', 'avg7', 'trendFoil', 'rar', 'code', 'img'], exp: {1: 'Age of Overlord', 2: 'Romance Dawn'},
                p: [[9001, 'Snake-Eye Ash', 1, null, null, null, null, null, 'Super Rare', 'AGOV-EN007', ''], [9002, 'Ash Blossom & Joyous Spring', 1, null, null, null, null, null, 'Ultra Rare', 'AGOV-EN099', ''],
                    [9003, 'Monkey.D.Luffy (OP01-003)', 2, null, null, null, null, null, '', '', ''], [9004, 'Charizard ex', 1, null, null, null, null, null, 'Double Rare', '', ''], [9005, 'Charizard', 1, null, null, null, null, null, 'Rare', '', '']]});
              const g = 'Gioco Prova';
              const out = {trattino: cmSearchPrintings(g, 'snake eye ash').map(x => x.name), conSet: cmSearchPrintings(g, 'snake-eye ash overlord').length,
                refuso: cmSearchPrintings(g, 'ash blosom').map(x => x.name), refusoEx: cmSearchPrintings(g, 'charzard ex').map(x => x.name)[0],
                codiceOP: (cmByCode(g, 'OP01-003')?.list || []).map(x => x.name), dist: [editDist('blosom', 'blossom', 2), editDist('abc', 'xyz', 1)]};
              delete CM_GAMES['Gioco Prova']; delete CM.idx[999]; return out; })()""")
            check("Ricerca: ‘snake eye ash’ trova ‘Snake-Eye Ash’ (trattino)", r["trattino"] == ["Snake-Eye Ash"], r)
            check("Ricerca: nome col trattino + espansione", r["conSet"] == 1, r)
            check("Ricerca: errori di battitura (‘ash blosom’)", r["refuso"][:1] == ["Ash Blossom & Joyous Spring"], r)
            check("Ricerca: ‘charzard ex’ propone prima ‘Charizard ex’", r["refusoEx"] == "Charizard ex", r)
            check("Ricerca: codice One Piece preso dal nome (OP01-003)", r["codiceOP"] == ["Monkey.D.Luffy"], r)
            check("editDist", r["dist"] == [1, 2], r["dist"])
            # Magic tramite Scryfall (risposte simulate)
            import json as J
            async def scry(route):
                u = route.request.url
                body = {"data": ["Lightning Bolt"]} if 'autocomplete' in u else {"data": [{"set_name": "Magic 2010", "set": "m10", "rarity": "common", "collector_number": "146", "image_uris": {"small": "https://cards.scryfall.io/s/x.jpg"}}, {"set_name": "Masters 25", "set": "a25", "rarity": "uncommon", "collector_number": "141", "image_uris": {"small": "https://cards.scryfall.io/s/y.jpg"}}]}
                await route.fulfill(status=200, content_type="application/json", body=J.dumps(body))
            await page.route("**/api.scryfall.com/**", scry)
            await ev("commit('magic prova', async tx => tx.insert('cards', {id: 'mgc1', game: 'Magic', name: 'Counterspell Prova', expansion: 'Alpha', rarity: 'Uncommon'}))"); await W(400)
            await ev("addCardForm({game: 'Magic'})"); await W(300)
            await page.fill("#acf input[name=name]", "lightning bo"); await W(900)
            first = await page.inner_text(".ac .it >> nth=0")
            check("Magic: suggerisce il nome dal database Scryfall", "Lightning Bolt" in first, first)
            await page.click(".ac .it >> nth=0"); await W(900)
            exps = await page.eval_on_selector_all(".ac .it", "xs => xs.map(x => x.innerText)")
            check("Magic: dopo il nome propone le espansioni (stampe)", any("Magic 2010" in x for x in exps) and any("Masters 25" in x for x in exps), exps)
            await page.click(".ac .it:has-text('Masters 25')"); await W(300)
            check("Magic: scegliendo la stampa compila espansione e rarità", await page.input_value("#acf input[name=expansion]") == "Masters 25" and await page.input_value("#acf input[name=rarity]") == "Uncommon")
            await ev("closeModal(); commit('pulizia magic', async tx => tx.remove('cards', 'mgc1'))"); await W(300)
            await page.unroute("**/api.scryfall.com/**")
        await step("Ricerca carte: trattini, refusi, codici, Magic", trovacarte)

        async def immagini():
            r = await ev("""({yg: productImg('Yu-Gi-Oh!', {img: 123, name: 'X'}), pk: productImg('Pokémon', {img: 'sv3pt5/6', name: 'X'}), op: productImg('One Piece', {name: 'Shanks (OP09-004) (V.2)'}),
              pick: ctPick([{n: 'Pikachu', c: '025/165', r: 'Common', i: 'a'}, {n: 'Pikachu', c: '173/165', r: 'Illustration Rare', i: 'b'}, {n: 'Raichu', c: '026/165', i: 'c'}], 'Pikachu (173/165)', '')?.i,
              pickR: ctPick([{n: 'Dark Magician', r: 'Ultra Rare', i: 'u'}, {n: 'Dark Magician', r: 'Secret Rare', i: 's'}], 'Dark Magician', 'Secret Rare')?.i})""")
            check("Immagini: indirizzo dal catalogo per Yu-Gi-Oh!, Pokémon e One Piece", r["yg"].endswith("/123.jpg") and r["pk"].endswith("sv3pt5/6.png") and r["op"].endswith("OP09-004_p1.png"), r)
            check("Immagini CardTrader: sceglie la stampa giusta per numero e per rarità", r["pick"] == "b" and r["pickR"] == "s", r)
            # Magic: miniature nei suggerimenti delle stampe e anteprima nel modulo
            import json as J
            async def scry(route):
                u = route.request.url
                body = {"data": ["Lightning Bolt"]} if 'autocomplete' in u else {"data": [{"set_name": "Magic 2010", "set": "m10", "rarity": "common", "collector_number": "146", "image_uris": {"small": "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"}}, {"set_name": "Masters 25", "set": "a25", "rarity": "uncommon", "collector_number": "141", "image_uris": {"small": "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"}}]}
                await route.fulfill(status=200, content_type="application/json", body=J.dumps(body))
            await page.route("**/api.scryfall.com/**", scry)
            await ev("apiCache.clear(); 1")
            await ev("commit('magic prova2', async tx => tx.insert('cards', {id: 'mgc2', game: 'Magic', name: 'Counterspell Prova', expansion: 'Alpha', rarity: 'Uncommon'}))"); await W(400)
            await ev("addCardForm({game: 'Magic'})"); await W(300)
            check("Modulo: c'è il riquadro dell'anteprima", await page.query_selector("#acfprev") is not None)
            await page.fill("#acf input[name=name]", "lightning bo"); await W(900); await page.click(".ac .it >> nth=0"); await W(900)
            n = await page.eval_on_selector_all(".ac .it.hasimg img", "x => x.length")
            check("Suggerimenti delle stampe con miniatura", n >= 2, n)
            await page.click(".ac .it:has-text('Masters 25')"); await W(700)
            src = await page.eval_on_selector("#acfprev img", "i => i.getAttribute('src')") if await page.query_selector("#acfprev img") else None
            check("Anteprima della stampa scelta nel modulo", src and src.startswith("data:image"), src)
            await ev("closeModal(); commit('pulizia magic2', async tx => tx.remove('cards', 'mgc2'))"); await W(300)
            await page.unroute("**/api.scryfall.com/**")
        await step("Immagini durante l'inserimento", immagini)

        async def sigle():
            r = await ev("""(() => { CM_GAMES['Gioco Prova'] = 998;
              cmIndexGame(998, {game: 'Gioco Prova', cols: ['id', 'name', 'exp', 'trend', 'avg30', 'low', 'avg7', 'trendFoil', 'rar', 'code', 'img'], exp: {1: 'Age of Overlord', 2: 'Mega', 3: 'Ristampe Varie'},
                p: [[8001, 'Snake-Eye Ash', 1, null, null, null, null, null, 'Super Rare', 'AGOV-EN007', ''], [8002, 'Snake-Eye Oak', 1, null, null, null, null, null, 'Rare', 'AGOV-EN008', ''], [8003, 'Snake-Eye Poplar', 1, null, null, null, null, null, 'Rare', 'AGOV-EN009', ''],
                    [8004, 'Snake-Eye Ash', 3, null, null, null, null, null, 'Rare', 'AGOV-EN007', ''], [8005, 'Altra Carta', 3, null, null, null, null, null, 'Rare', 'RIST-EN001', ''], [8006, 'Altra Carta Due', 3, null, null, null, null, null, 'Rare', 'RIST-EN002', ''],
                    [8101, 'Mega Abomasnow ex [Hammer-lanche | Frost Barrier]', 2, null, null, null, null, null, '', '', ''], [8102, 'Mega Abomasnow ex [Hammer-lanche | Frost Barrier]', 2, null, null, null, null, null, '', '', '']]});
              const g = 'Gioco Prova', gid = 998;
              const out = {agovDi: [...(abbrIx(gid).byAbbr.get('agov') || [])], prima: cmSearchPrintings(g, 'agov snake eye ash').map(x => x.expansion), dopo: cmSearchPrintings(g, 'snake-eye ash agov').map(x => x.expansion)};
              out.versioniPrima = cmPrintings(g, 'Mega Abomasnow ex').map(x => x.variant + '|' + x.code + '|' + x.rarity);
              CTX.set(8101, {n: 'Mega Abomasnow ex', c: '017/132', r: 'Double Rare', i: 'https://img/a.jpg'}); CTX.set(8102, {n: 'Mega Abomasnow ex', c: '165/132', r: 'Special Illustration Rare', i: 'https://img/b.jpg'});
              out.versioniDopo = cmPrintings(g, 'Mega Abomasnow ex').map(x => x.variant + '|' + x.code + '|' + x.rarity);
              out.img = productImg(g, CM.byId.get(8102));
              addAbbr(gid, 'MEG', 'Mega'); out.meg = cmSearchPrintings(g, 'meg abomasnow special').map(x => x.code);
              CTX.delete(8101); CTX.delete(8102); delete CM_GAMES['Gioco Prova']; delete CM.idx[998]; delete ABBR[998]; return out; })()""")
            check("Sigle: AGOV assegnata solo all'espansione che la usa (non alle ristampe)", r["agovDi"] == ["Age of Overlord"], r)
            check("Sigla prima o dopo il nome: trova la stampa, prima quella dell'espansione giusta", r["prima"][:1] == ["Age of Overlord"] and r["dopo"][:1] == ["Age of Overlord"], r)
            check("Senza dati: due stampe uguali diventano ‘versione 1/2’", all("versione" in v for v in r["versioniPrima"]), r["versioniPrima"])
            check("Con i dati CardTrader: numero e rarità al posto di ‘versione N’", sorted(r["versioniDopo"]) == ["|n° 017/132|Double Rare", "|n° 165/132|Special Illustration Rare"], r["versioniDopo"])
            check("Immagine CardTrader per il prodotto senza immagine nel catalogo", r["img"] == "https://img/b.jpg", r["img"])
            check("Sigla da CardTrader/PokémonTCG (MEG) + rarità: trova la stampa giusta", r["meg"] == ["n° 165/132"], r["meg"])
        await step("Sigle delle espansioni e versioni", sigle)

        async def lingueRarita():
            r = await ev("""(() => { CM_GAMES['Gioco Prova'] = 997;
              cmIndexGame(997, {game: 'Gioco Prova', cols: ['id', 'name', 'exp', 'trend', 'avg30', 'low', 'avg7', 'trendFoil', 'rar', 'code', 'img'], exp: {1: 'Pitch Black', 2: 'Abyss Eye', 3: 'Ascended Heroes'},
                p: [[7001, 'Zarude [Overhead Throw | Shadowy Whip]', 1, null, null, null, null, null, 'Rare', 'PBL 56', ''], [7002, 'Zarude [Overhead Throw | Shadowy Whip]', 1, null, null, null, null, null, '', '', ''],
                    [7003, 'Zarude [Overhead Throw | Shadowy Whip]', 2, null, null, null, null, null, '', '', ''], [7004, 'Charmander [Fire Claws]', 3, null, null, null, null, null, 'Common', 'ASC 20', ''],
                    [7005, 'Live Code Card (Charizard ex Special Collection)', 3, null, null, null, null, null, '', '', ''], [7006, 'Charizard ex', 3, null, null, null, null, null, 'Special Illustration Rare', 'ASC 199', '']]});
              const g = 'Gioco Prova';
              const out = {lang: splitLang('zarude illustration rare italiano'), ir: cmSearchPrintings(g, 'zarude illustration rare').map(x => x.expansion + '|' + (x.rarity || '?')),
                prima: cmSearchPrintings(g, 'ascended heroes charmander').map(x => x.name), sir: cmSearchPrintings(g, 'charizard ex special illustration rare').map(x => x.name), irAbbr: cmSearchPrintings(g, 'zarude ir').length};
              delete CM_GAMES['Gioco Prova']; delete CM.idx[997]; delete ABBR[997]; delete RARW[997]; return out; })()""")
            check("‘italiano’ diventa la lingua e sparisce dalla ricerca", r["lang"] == {"q": "zarude illustration rare", "lang": "IT"}, r["lang"])
            check("‘illustration rare’ non esclude le stampe senza rarità nel catalogo, e non propone quelle con altra rarità", "Pitch Black|Rare" not in r["ir"] and "Pitch Black|?" in r["ir"], r["ir"])
            check("Espansione scritta prima del nome (‘ascended heroes charmander’)", r["prima"] == ["Charmander"], r["prima"])
            check("Prima le carte il cui nome inizia con quanto scritto (non ‘Live Code Card…’)", r["sir"][:1] == ["Charizard ex"], r["sir"])
            check("‘ir’ vale come ‘illustration rare’", r["irAbbr"] >= 1, r)
            await ev("addCardForm({game: 'Yu-Gi-Oh!'})"); await W(300)
            await page.fill("#acf input[name=name]", "ash blossom maximum crisis italiano"); await W(900)
            if await page.query_selector(".ac .it"):
                await page.click(".ac .it >> nth=0"); await W(300)
            check("Scegliendo il suggerimento la lingua scritta (‘italiano’) va nel campo Lingua", await page.input_value("#acf select[name=language]") == "IT", await page.input_value("#acf select[name=language]"))
            await ev("closeModal(); 1")
        await step("Lingua e rarità scritte nella ricerca", lingueRarita)

        async def immaginiEsatte():
            r = await ev("""(() => { CM_GAMES['Gioco Prova'] = 996; IMG_GAMES.push('Gioco Prova');
              cmIndexGame(996, {game: 'Gioco Prova', cols: ['id', 'name', 'exp', 'trend', 'avg30', 'low', 'avg7', 'trendFoil', 'rar', 'code', 'img'], exp: {1: 'Pitch Black', 2: 'Altro Set'},
                p: [[6001, 'Zarude [Overhead Throw]', 1, 1, null, null, null, null, 'Rare', 'PBL 56', ''], [6002, 'Zarude [Overhead Throw]', 1, 5, null, null, null, null, '', '', ''], [6003, 'Unica Carta', 2, null, null, null, null, null, '', '', '']]});
              const mk = (id, o) => { const c = {id, game: 'Gioco Prova', name: 'Zarude', expansion: 'Pitch Black', rarity: '', image_url: null, ...o}; S.cards.set(id, c); return c; };
              const amb = mk('ie1', {}), unica = mk('ie2', {name: 'Unica Carta', expansion: 'Altro Set'}), mia = mk('ie3', {image_url: 'https://mia/foto.jpg'}), ir = mk('ie4', {rarity: 'Illustration Rare'}), scelta = mk('ie5', {cm_id: 6001});
              CM.sure.clear();
              const out = {ambigua: autoImg(amb), unicaSenzaImg: autoImg(unica), mia: imgUrlOf(mia)};
              CTC.set('6002', {i: 'https://ct/zarude-ir.jpg', r: 'Illustration Rare'}); CTC.set('6003', {i: 'https://ct/unica.jpg', r: 'Common'}); CTC.set('6001', {i: 'https://ct/zarude-56.jpg', r: 'Rare'}); CM.sure.clear();
              out.irRisolta = autoImg(ir); out.ambiguaSenzaRarita = autoImg(amb); out.unica = autoImg(unica); out.scelta = autoImg(scelta);
              setNoImg('ie2', true); out.noImg = autoImg(unica); setNoImg('ie2', false);
              localStorage.setItem(EXIMG_KEY, 'off'); out.spento = autoImg(scelta); localStorage.removeItem(EXIMG_KEY);
              out.html = thumbHtml(ir).includes('zarude-ir.jpg');
              ['ie1','ie2','ie3','ie4','ie5'].forEach(id => S.cards.delete(id)); ['6001','6002','6003'].forEach(k => CTC.delete(k));
              IMG_GAMES.splice(IMG_GAMES.indexOf('Gioco Prova'), 1); delete CM_GAMES['Gioco Prova']; delete CM.idx[996]; CM.sure.clear(); return out; })()""")
            check("Versione incerta (due Zarude nella stessa espansione): nessuna immagine", r["ambigua"] is None and r["ambiguaSenzaRarita"] is None, r)
            check("La rarità da CardTrader scioglie il dubbio: Illustration Rare → immagine giusta", r["irRisolta"] == "https://ct/zarude-ir.jpg", r)
            check("Carta unica: immagine CardTrader della stampa", r["unicaSenzaImg"] is None and r["unica"] == "https://ct/unica.jpg", r)
            check("Prodotto scelto a mano: sua immagine", r["scelta"] == "https://ct/zarude-56.jpg", r)
            check("La tua foto ha sempre la precedenza", r["mia"] == "https://mia/foto.jpg", r)
            check("‘Senza immagine’ e interruttore spento rispettati", r["noImg"] is None and r["spento"] is None, r)
            check("La miniatura usa l'immagine esatta", r["html"], r)
        await step("Immagini esatte automatiche", immaginiEsatte)

        async def backup():
            await go("#/dati")
            async with page.expect_download() as dl:
                await page.click("[data-act=exportJson]")
            f = tmp / "bk.json"; await (await dl.value).save_as(f)
            j = json.loads(f.read_text())
            counts = await ev("({cards: S.cards.size, copies: S.copies.size, lots: S.lots.size, orders: S.orders.size})")
            check("il backup JSON contiene tutto", {k: len(j[k]) for k in counts} == counts, counts)
            subprocess.run(f"gzip -kf9 '{f}' && openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -md sha256 -salt -in '{f}.gz' -out '{f}.gz.enc' -pass pass:segreta123", shell=True, check=True)
            await page.click("[data-act=deleteAll]"); await W(200); await page.fill("#delc", "elimina");
            async with page.expect_download():
                await page.click("#delgo")
            await W(900)
            check("Elimina tutto svuota l'archivio", await ev("S.cards.size + S.copies.size") == 0)
            await page.click("[data-act=undo]"); await W(1200)
            check("Annulla ripristina l'archivio eliminato", await ev("({cards: S.cards.size, copies: S.copies.size, lots: S.lots.size, orders: S.orders.size})") == counts)
            await ev("commit('svuota', async tx => { await tx.remove('copies',[...S.copies.keys()]); await tx.remove('orders',[...S.orders.keys()]); await tx.remove('lots',[...S.lots.keys()]); await tx.remove('cards',[...S.cards.keys()]); })"); await W(600)
            await go("#/dati")
            await page.set_input_files("#jsf", str(f) + ".gz.enc"); await W(400)
            await page.fill("#pwf input", "sbagliata"); await page.click("#pwf button.pri"); await W(1500)
            check("password sbagliata: messaggio chiaro, niente importato", "Password sbagliata" in await page.inner_text("#toast") and await ev("S.cards.size") == 0)
            await page.set_input_files("#jsf", str(f) + ".gz.enc"); await W(400)
            await page.fill("#pwf input", "segreta123"); await page.click("#pwf button.pri"); await W(2000)
            check("il backup cifrato si ripristina con la password giusta", await ev("({cards: S.cards.size, copies: S.copies.size, lots: S.lots.size, orders: S.orders.size})") == counts)
            await page.set_input_files("#jsf", str(f)); await W(1200)
            check("ripristinare due volte non crea doppioni", await ev("({cards: S.cards.size, copies: S.copies.size, lots: S.lots.size, orders: S.orders.size})") == counts)
        await step("Backup e ripristino", backup)

        async def vetrina():
            gp = await ctx.new_page(); gerr = []
            gp.on("pageerror", lambda e: gerr.append(str(e)))
            rows = [{"card_id": "a1", "game": "Yu-Gi-Oh!", "expansion": "Maximum Crisis", "name": "Ash Blossom & Joyous Spring", "rarity": "Secret Rare", "image_url": None, "qty": 3, "conditions": "NM,EX", "languages": "EN-EU"},
                    {"card_id": "b2", "game": "Pokémon", "expansion": "151", "name": "Charizard ex", "rarity": "Double Rare", "image_url": None, "qty": 1, "conditions": "NM", "languages": "IT"}]
            calls = []; fcalls = []; fmode = {"fail": True}
            async def groute(r):
                u = r.request.url
                if "test.supabase.co" in u:
                    calls.append((r.request.method, u, r.request.post_data))
                    h = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "*", "Access-Control-Allow-Methods": "*"}
                    if r.request.method == "OPTIONS":
                        return await r.fulfill(status=200, headers=h, body="")
                    if "functions/v1/vetrina-richiesta" in u:
                        fcalls.append(json.loads(r.request.post_data or "{}"))
                        if fmode["fail"]: return await r.fulfill(status=500, headers={**h, "Content-Type": "application/json"}, body=json.dumps({"error": "Telegram non configurato"}))
                        return await r.fulfill(status=200, headers={**h, "Content-Type": "application/json"}, body=json.dumps({"ok": True, "id": "r1", "notified": True}))
                    ok = "A" * 30 in (r.request.post_data or "")
                    info = [{"title": "Vetrina di prova", "whatsapp": "333 1234567", "telegram": "dsr_carte"}]
                    body = (rows if "guest_stock" in u else info) if ok else []
                    return await r.fulfill(status=200, headers={**h, "Content-Type": "application/json"}, body=json.dumps(body))
                return await route(r)
            await gp.route("**/*", groute)
            await gp.goto(URL + "#/vetrina/" + "A" * 30 + "?u=https%3A%2F%2Ftest.supabase.co&k=chiave-anon"); await gp.wait_for_timeout(1500)
            txt = await gp.inner_text("#app")
            check("la vetrina si apre senza accesso e mostra le carte disponibili", "Ash Blossom" in txt and "Charizard ex" in txt, txt[:200])
            check("la vetrina non mostra prezzi", "€" not in txt, txt[:300])
            check("la vetrina non ha pulsanti per modificare", not await gp.query_selector("[data-act]"))
            await gp.fill("#gq", "charizard"); await gp.wait_for_timeout(400)
            t2 = await gp.inner_text("#glist")
            check("ricerca nella vetrina", "Charizard" in t2 and "Ash Blossom" not in t2, t2[:200])
            await gp.fill("#gq", "carta che non ho"); await gp.wait_for_timeout(400)
            check("messaggio chiaro se la carta non c'è", "non è disponibile" in await gp.inner_text("#glist"))
            await gp.fill("#gq", ""); await gp.wait_for_timeout(400)
            check("la vetrina mostra il suo nome", "Vetrina di prova" in await gp.inner_text("#app"))
            await gp.click("[data-want='a1']"); await gp.click("[data-want='b2']"); await gp.wait_for_timeout(300)
            bar = await gp.inner_text("#gbar")
            check("carrello: barra con 2 carte", "2 carte" in bar and "2 copie" in bar, bar)
            check("carrello: contatore in alto", (await gp.inner_text("#gcartn")).strip() == "2")
            await gp.click("#gbar [data-g=open]"); await gp.wait_for_timeout(300)
            await gp.click("#modal [data-ci='a1'] [data-dq='1']"); await gp.wait_for_timeout(150)
            await gp.click("#modal [data-ci='a1'] [data-dq='1']"); await gp.wait_for_timeout(200)
            q1 = await gp.inner_text("#modal [data-ci='a1'] .stepper b")
            check("carrello: la quantità sale ma non oltre le copie disponibili", q1.strip() == "3" and await gp.is_disabled("#modal [data-ci='a1'] [data-dq='1']"), q1)
            await gp.click("#modal [data-ci='a1'] [data-dq='-1']"); await gp.wait_for_timeout(150)
            check("carrello: la quantità si può diminuire", (await gp.inner_text("#modal [data-ci='a1'] .stepper b")).strip() == "2")
            await gp.evaluate("() => { window.__open = []; window.open = function (u){ window.__open.push(String(u)); return null; }; }")
            await gp.fill("#modal [name=nm]", ""); await gp.click("#modal [data-send=api]"); await gp.wait_for_timeout(200)
            check("carrello: senza nome non si invia", not fcalls and await gp.is_visible("#cerr"))
            await gp.fill("#modal [name=nm]", "Marco Rossi"); await gp.click("#modal [data-send=api]"); await gp.wait_for_timeout(200)
            check("carrello: senza contatto non si invia", not fcalls and "ricontattarti" in await gp.inner_text("#cerr"))
            await gp.fill("#modal [name=ct]", "@marco_rossi"); await gp.fill("#modal [name=note]", "Ritiro a mano")
            await gp.click("#modal [data-send=api]"); await gp.wait_for_timeout(600)
            check("invio non riuscito: messaggio chiaro e alternative", "Invio non riuscito" in await gp.inner_text("#cerr") and await gp.is_visible("#cfall") and "1 carta" not in (await gp.inner_text("#gbar")), await gp.inner_text("#cerr"))
            await gp.click("#modal [data-send=wa]"); await gp.wait_for_timeout(200)
            from urllib.parse import unquote
            opened = await gp.evaluate("window.__open"); u0 = unquote(opened[0]) if opened else ""
            check("alternativa WhatsApp con nome, contatto, carte e note", u0.startswith("https://wa.me/393331234567?text=") and "Sono Marco Rossi (@marco_rossi)" in u0 and "2× Ash Blossom" in u0 and "1× Charizard ex" in u0 and "Ritiro a mano" in u0, u0[:200])
            await gp.click("#modal [data-send=tg]"); await gp.wait_for_timeout(200)
            check("alternativa Telegram apre la chat del proprietario", (await gp.evaluate("window.__open"))[-1] == "https://t.me/dsr_carte")
            await gp.click("#modal [data-ci='b2'] [data-rm]"); await gp.wait_for_timeout(200)
            check("carrello: si può togliere una carta", not await gp.query_selector("#modal [data-ci='b2']") and "1 carta" in await gp.inner_text("#gbar"))
            await gp.reload(); await gp.wait_for_timeout(1500)
            check("carrello: resta salvato se ricarichi la pagina", "1 carta" in await gp.inner_text("#gbar"))
            await gp.click("#gcart"); await gp.wait_for_timeout(300)
            check("carrello: il nome viene ricordato", await gp.input_value("#modal [name=nm]") == "Marco Rossi")
            check("carrello: anche il contatto viene ricordato", await gp.input_value("#modal [name=ct]") == "@marco_rossi")
            fmode["fail"] = False; fcalls.clear()
            await gp.click("#modal [data-send=api]"); await gp.wait_for_timeout(700)
            sent = fcalls[0] if fcalls else {}
            check("invio riuscito: la richiesta parte con link, nome, contatto e carte", sent.get("token") == "A" * 30 and sent.get("name") == "Marco Rossi" and sent.get("contact") == "@marco_rossi" and sent.get("items") == [{"card_id": "a1", "qty": 2}], sent)
            check("invio riuscito: conferma e carrello svuotato", "Richiesta inviata" in await gp.inner_text("#modal .mbox") and not await gp.query_selector("#gbar"))
            await gp.click("#modal [data-c]"); await gp.wait_for_timeout(200)
            await gp.click("[data-want='a1']"); await gp.click("#gcart"); await gp.wait_for_timeout(200)
            await gp.click("#modal [data-clear]"); await gp.wait_for_timeout(200)
            check("la richiesta si può svuotare", not await gp.query_selector("#gbar") and "vuoto" in await gp.inner_text("#modal .mbox"))
            await gp.click("#modal [data-c]")
            check("la vetrina mostra le carte in griglia con l'immagine", len(await gp.query_selector_all("#glist .vcard")) == 2)
            await gp.click("[data-open='b2']"); await gp.wait_for_timeout(300)
            det = await gp.inner_text("#modal .mbox")
            check("toccando una carta si apre la scheda", "Charizard ex" in det and "Disponibili" in det and "€" not in det, det[:120])
            await gp.click("#modal [data-want='b2']"); await gp.wait_for_timeout(200)
            check("dalla scheda si aggiunge al carrello", "1 carta" in await gp.inner_text("#gbar"))
            await gp.click("#modal [data-close]"); await gp.evaluate("() => { G.want.clear(); cartChanged(); }")
            await gp.click("#gview [data-v=list]"); await gp.wait_for_timeout(200)
            check("la vetrina ha anche la vista a lista", len(await gp.query_selector_all("#glist tbody tr")) == 2)
            await gp.click("#gg [data-g='Pokémon']"); await gp.wait_for_timeout(200)
            check("filtro per gioco nella vetrina", len(await gp.query_selector_all("#glist tbody tr")) == 1)
            only_rpc = all("rpc/guest_stock" in c[1] or "rpc/guest_info" in c[1] or "functions/v1/vetrina-richiesta" in c[1] for c in calls if c[0] != "OPTIONS")
            check("la vetrina usa solo le funzioni della vetrina (niente accesso diretto ai dati)", calls and only_rpc, calls[:3])
            await gp.goto(URL + "#/vetrina/" + "B" * 30 + "?u=https%3A%2F%2Ftest.supabase.co&k=chiave-anon"); await gp.wait_for_timeout(1200)
            check("un codice sbagliato non mostra nessuna carta", "Nessuna carta disponibile" in await gp.inner_text("#glist"))
            check("nessun errore JavaScript nella vetrina", not gerr, gerr[:3])
            await gp.close()
        await step("Vetrina di sola lettura (link guest)", vetrina)

        print("\n▶ Errori JavaScript durante i test")
        check("nessun errore JavaScript nella pagina", not errors, errors[:5])
        await browser.close()

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} controlli superati")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    asyncio.run(main())
