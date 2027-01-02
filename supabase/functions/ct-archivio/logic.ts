// Logica pura di ct-archivio (senza rete né database), così si può provare anche fuori da Supabase.
// Lavora sul documento JSON del nuovo DSR Archive (tabella "archivio": {cards, sales, orders, ...}).
type Any = Record<string, any>;
export type Item = { name: string; detail: string; result: string };
export type Report = { changes: number; items: Item[]; summary: string };

export const COND: Record<string, string> = { "mint": "NM", "near mint": "NM", "slightly played": "EX", "moderately played": "GD", "played": "LP", "heavily played": "PL", "poor": "PO" };
export const SHIP: Record<string, string> = { paid: "da_spedire", hub_pending: "da_spedire", request_for_cancel: "da_spedire", sent: "spedito", arrived: "consegnato", done: "consegnato", lost: "perso" };
export const fold = (s: unknown) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
export const ctLang = (s: unknown) => { const x = String(s ?? "").trim().toLowerCase().slice(0, 2); return ({ ja: "JP", jp: "JP", ko: "KR", kr: "KR", zh: "CN", cn: "CN" } as Record<string, string>)[x] ?? x.toUpperCase(); };
const baseLang = (l: unknown) => { const u = String(l ?? "").toUpperCase(); return u.startsWith("EN") ? "EN" : u; };
const prop = (p: Any, re: RegExp) => { for (const [k, v] of Object.entries(p || {})) if (re.test(k) && v !== null && v !== "") return v; return undefined; };
const truthy = (v: unknown) => v === true || v === "true" || v === 1 || v === "1";
export const money = (x: any) => x == null ? 0 : typeof x === "number" ? x / 100 : Number(x.cents ?? 0) / 100;
export const romeDate = (iso?: string | null) => new Date(iso || Date.now()).toLocaleDateString("sv-SE", { timeZone: "Europe/Rome" });
const r2 = (n: number) => Math.round(n * 100) / 100;
const placeable = (c: Any) => c.status === "coll" || c.status === "sale";
const uid = () => crypto.randomUUID();
const snap = (c: Any) => ({ name: c.name, game: c.game, set: c.set || "", code: c.code || "", rarity: c.rarity || "", lang: c.lang || "EN", cond: c.cond || "NM", edition: c.edition || "", foil: !!c.foil, img: c.img || "" });

/** collega le inserzioni CardTrader (products/export) alle carte dell'archivio con la stessa stampa (blueprint) */
export function linkProducts(data: Any, products: Any[], apply: boolean): Report {
  const cards: Any[] = Array.isArray(data.cards) ? data.cards : [];
  const items: Item[] = []; let changes = 0;
  const linked = new Set(cards.filter((c) => c.ctp).map((c) => Number(c.ctp)));
  const taken = new Set<string>();
  const fifo = (a: Any, b: Any) => String(a.buyDate || "9999").localeCompare(String(b.buyDate || "9999")) || (a.added || 0) - (b.added || 0);
  const ids = new Set(products.map((p) => Number(p.id)));
  for (const p of [...products].sort((a, b) => Number(a.blueprint_id) - Number(b.blueprint_id) || Number(a.id) - Number(b.id))) {
    const name = String(p.name_en ?? p.name ?? p.blueprint_id);
    if (linked.has(Number(p.id))) { items.push({ name, detail: `inserzione ${p.id}`, result: "già collegata" }); continue; }
    const ph: Any = p.properties_hash ?? {};
    const cond = COND[fold(prop(ph, /condition/i))];
    const lg = prop(ph, /language/i) !== undefined ? ctLang(prop(ph, /language/i)) : undefined;
    const fe = prop(ph, /first_edition/i);
    const price = typeof p.price_cents === "number" ? p.price_cents : p.price_cents?.cents ?? p.price?.cents ?? null;
    const detail = [`${p.quantity}×`, prop(ph, /condition/i), prop(ph, /language/i), fe === undefined ? null : truthy(fe) ? "1ª ed." : null, price != null ? (price / 100).toFixed(2).replace(".", ",") + " €" : null].filter(Boolean).join(" · ");
    const same = cards.filter((c) => Number(c.ct) === Number(p.blueprint_id));
    if (!same.length) { items.push({ name, detail, result: "carta non in archivio" }); continue; }
    const cands = same.filter((c) => placeable(c) && !c.ctp && !taken.has(c.id));
    if (!cands.length) { items.push({ name, detail, result: "nessuna copia libera in archivio" }); continue; }
    const known = [cond, lg, fe].filter((x) => x !== undefined).length;
    const scored = cands.map((c) => {
      let s = 0;
      if (cond && c.cond === cond) s++;
      if (lg !== undefined && baseLang(c.lang) === baseLang(lg)) s++;
      if (fe !== undefined && truthy(fe) === (c.edition === "1st")) s++;
      return { c, s };
    }).sort((a, b) => b.s - a.s || fifo(a.c, b.c));
    const full = scored.filter((x) => x.s === known).map((x) => x.c);
    if (!full.length) { items.push({ name, detail, result: "nessuna copia con condizione/lingua/edizione uguali" }); continue; }
    const c = full[0]; taken.add(c.id); changes++;
    const note = Number(p.quantity || 0) > Number(c.qty || 0) ? ` (su CardTrader ${p.quantity}, in archivio ${c.qty})` : "";
    items.push({ name, detail, result: "da collegare" + note });
    if (apply) { c.ctp = Number(p.id); c.status = "sale"; c.plat = "CardTrader"; if (price != null) c.sell = r2(price / 100); c.updated = Date.now(); }
  }
  for (const c of cards) if (c.ctp && !ids.has(Number(c.ctp))) items.push({ name: c.name, detail: `inserzione ${c.ctp}`, result: "non è più su CardTrader (venduta o tolta)" });
  const n = (r: string) => items.filter((x) => x.result.startsWith(r)).length;
  return { changes, items, summary: `${products.length} inserzioni lette: ${changes} da collegare, ${n("già collegata")} già collegate, ${n("carta non in archivio")} senza carta in archivio, ${items.length - changes - n("già collegata") - n("carta non in archivio")} da controllare.` };
}

function restoreSale(data: Any, sale: Any) {
  const c = (data.cards as Any[]).find((x) => x.id === sale.cardId);
  if (c) { if (c.status === "sold" || c.status === "wish") { c.status = "coll"; c.qty = sale.qty; } else c.qty = Math.min(9999, Number(c.qty || 0) + sale.qty); c.updated = Date.now(); }
  else data.cards.push({ ...sale.snap, id: uid(), qty: sale.qty, buy: sale.cost ?? null, lot: sale.lot || "", status: "coll", loc: { s: null, p: null, sl: null }, added: Date.now(), updated: Date.now() });
}

/** la carta venduta è proprio questa? stessa stampa (blueprint) e stessa condizione, lingua ed edizione, per quello che CardTrader dice */
function samePrint(c: Any, it: Any): boolean {
  if (!it.blueprint_id || Number(c.ct) !== Number(it.blueprint_id)) return false;
  const ph: Any = it.properties ?? it.properties_hash ?? {};
  const cond = COND[fold(prop(ph, /condition/i))], lg = prop(ph, /language/i), fe = prop(ph, /first_edition/i);
  if (!cond || truthy(prop(ph, /^signed$/i)) || truthy(prop(ph, /^altered$/i))) return false;   // senza condizione, o firmata/alterata: non indovino
  return (c.cond === "MT" ? "NM" : c.cond || "NM") === cond && (lg === undefined || baseLang(c.lang || "EN") === baseLang(ctLang(lg))) && (fe === undefined || truthy(fe) === (c.edition === "1st"));
}

/** registra nell'archivio gli ordini CardTrader (come venditore) pagati dopo `since` */
export function applyOrders(data: Any, orders: Any[], since: number, apply: boolean): Report {
  if (!Array.isArray(data.cards)) data.cards = [];
  if (!Array.isArray(data.sales)) data.sales = [];
  if (!Array.isArray(data.orders)) data.orders = [];
  const items: Item[] = []; let changes = 0;
  const byExt = new Map((data.orders as Any[]).filter((o) => o.ext).map((o) => [String(o.ext), o]));
  // ordini CardTrader eliminati a mano nell'app: non vanno registrati di nuovo
  const skip = new Set((Array.isArray(data.settings?.ctSkip) ? data.settings.ctSkip : []).map(String));
  // lo stesso ordine può arrivare due volte (pagine di CardTrader che si spostano mentre arrivano ordini nuovi): lo teniamo una volta sola
  const seen = new Set<string>();
  const mine = orders.filter((o) => o.paid_at && new Date(o.paid_at).getTime() >= since && !seen.has(String(o.id)) && seen.add(String(o.id)))
    .sort((a, b) => new Date(a.paid_at).getTime() - new Date(b.paid_at).getTime());
  // vendite CardTrader registrate a mano (senza ordine, o in un ordine creato a mano): se arriva lo stesso ordine le colleghiamo invece di duplicarle
  const manualUsed = new Set<string>();
  const handOrder = (x: Any) => !x.order || (data.orders as Any[]).some((o) => o.id === x.order && !o.ext);
  const dayDiff = (a: string, b: string) => Math.abs(new Date(a + "T00:00:00Z").getTime() - new Date(b + "T00:00:00Z").getTime()) / 864e5;
  const isManualTwin = (x: Any, q: number, unit: number, date: string) =>
    /^cardtrader$/i.test(String(x.platform ?? "")) && Number(x.qty) === q && Math.abs(Number(x.unit) - unit) < 0.005 && dayDiff(String(x.date), date) <= 3;
  const dryLeft = new Map<string, number>();   // in anteprima le copie non si tolgono davvero: le conto qui, da un ordine all'altro
  for (const o of mine) {
    const ext = String(o.id), prev = byExt.get(ext), code = o.code ?? ext;
    if (!prev && skip.has(ext)) { items.push({ name: `Ordine ${code}`, detail: "eliminato nell'archivio", result: "ignorato (non lo registro di nuovo)" }); continue; }
    const cancelled = /^cancel+ed$/i.test(String(o.state ?? ""));
    const status = SHIP[o.state] ?? "da_spedire";
    const tracking = o.order_shipping_method?.tracking_code ?? "";
    if (cancelled) {
      if (prev) {
        changes++; items.push({ name: `Ordine ${code}`, detail: "annullato su CardTrader", result: "carte rimesse in archivio, ordine tolto" });
        if (apply) { const xs = (data.sales as Any[]).filter((x) => x.order === prev.id); xs.forEach((x) => restoreSale(data, x)); data.sales = (data.sales as Any[]).filter((x) => x.order !== prev.id); data.orders = (data.orders as Any[]).filter((x) => x.id !== prev.id); }
      }
      continue;
    }
    if (prev) {
      const shipDate = o.sent_at ? romeDate(o.sent_at) : prev.shipDate || "";
      if (prev.status !== status || (tracking && prev.tracking !== tracking) || (shipDate && prev.shipDate !== shipDate)) {
        if (!["reso", "perso"].includes(prev.status) || status === "perso") {
          changes++; items.push({ name: `Ordine ${code}`, detail: `${prev.status} → ${status}`, result: "stato aggiornato" });
          if (apply) Object.assign(prev, { status, tracking: tracking || prev.tracking || "", shipDate });
        }
      }
      continue;
    }
    // nuovo ordine
    const id = uid(), date = romeDate(o.paid_at);
    const notes = [`Ordine CardTrader ${code}`, o.via_cardtrader_zero ? "CT Zero" : ""].filter(Boolean);
    const missing: string[] = []; const sales: Any[] = []; let first = true;
    const left = apply ? new Map<string, number>() : dryLeft;
    for (const it of o.order_items ?? []) {
      if (it.deleted_at) continue;
      const n = Number(it.quantity || 1) * Number(it.bundle_size || 1), unit = money(it.seller_price);
      // già registrata a mano nell'app (stessa carta collegata, stessa quantità e prezzo, data vicina)? la collego all'ordine, senza toglierla di nuovo dall'archivio
      const linkedIds = new Set((data.cards as Any[]).filter((x) => Number(x.ctp) === Number(it.product_id) || samePrint(x, it)).map((x) => x.id));
      const manual = linkedIds.size ? (data.sales as Any[]).find((x) => !manualUsed.has(x.id) && handOrder(x) && linkedIds.has(x.cardId) && isManualTwin(x, n, unit, date)) : undefined;
      if (manual) {
        manualUsed.add(manual.id);
        sales.push({ manual, first });
        items.push({ name: manual.snap?.name ?? it.name ?? String(it.product_id), detail: `${n}× ${unit.toFixed(2).replace(".", ",")} € · ordine ${code}`, result: "già registrata a mano: la collego all'ordine" });
        first = false; continue;
      }
      // prima la carta collegata all'inserzione, poi le altre copie identiche (stessa stampa, condizione, lingua, edizione): prima quelle in vendita su CardTrader, poi le più vecchie
      const free = (x: Any) => left.get(x.id) ?? Number(x.qty);
      const isLinked = (x: Any) => Number(x.ctp) === Number(it.product_id);
      const onCt = (x: Any) => /^cardtrader$/i.test(String(x.plat ?? "")) ? 0 : 1;
      const pool = (data.cards as Any[]).filter((x) => placeable(x) && free(x) > 0 && (isLinked(x) || (!x.ctp && samePrint(x, it))))
        .sort((a, b) => Number(isLinked(b)) - Number(isLinked(a)) || onCt(a) - onCt(b) || String(a.buyDate || "9999").localeCompare(String(b.buyDate || "9999")) || (a.added || 0) - (b.added || 0));
      if (!pool.length) {
        const other = it.blueprint_id && (data.cards as Any[]).some((x) => Number(x.ct) === Number(it.blueprint_id) && placeable(x));
        missing.push(`${it.name ?? it.product_id} ×${n}`);
        items.push({ name: it.name ?? String(it.product_id), detail: [`${n}× ${unit.toFixed(2).replace(".", ",")} €`, it.expansion, `ordine ${code}`].filter(Boolean).join(" · "), result: other ? "in archivio solo con condizione, lingua o edizione diverse" : "carta non trovata in archivio" });
        continue;
      }
      let need = n;
      for (const c of pool) {
        if (!need) break;
        const have = free(c), q = Math.min(need, have);
        left.set(c.id, have - q); need -= q;
        sales.push({ c, q, unit, first });
        items.push({ name: c.name, detail: [`${q}× ${unit.toFixed(2).replace(".", ",")} €`, c.set, c.rarity, c.lang, c.cond, `ordine ${code}`].filter(Boolean).join(" · "), result: "vendita da registrare" });
        first = false;
      }
      if (need) missing.push(`${it.name ?? it.product_id}: ${need} in più di quelle in archivio`);
    }
    if (missing.length) notes.push(`Non trovate in archivio: ${missing.join(", ")}`);
    changes++;
    if (!apply) continue;
    // se le vendite già registrate stanno in un ordine creato a mano, uso quello (gli do il codice CardTrader) invece di crearne un altro
    const handId = sales.map((s) => s.manual?.order).find(Boolean);
    const hand = handId ? (data.orders as Any[]).find((x) => x.id === handId) : null;
    if (hand) {
      Object.assign(hand, { ext, status, tracking: tracking || hand.tracking || "", shipDate: o.sent_at ? romeDate(o.sent_at) : hand.shipDate || "", buyer: hand.buyer || (o.buyer?.username ?? ""),
        notes: [hand.notes, ...notes].filter(Boolean).join(" · ").slice(0, 1000) });
      byExt.set(ext, hand);
    } else {
      const ord = { id, date, platform: "CardTrader", buyer: o.buyer?.username ?? "", status, tracking, shipDate: o.sent_at ? romeDate(o.sent_at) : "", notes: notes.join(" · ").slice(0, 1000), created: Date.now(), ext };
      data.orders.push(ord); byExt.set(ext, ord);
    }
    const oid = hand ? hand.id : id;
    for (const s of sales) {
      if (s.manual) {
        s.manual.order = oid;
        // commissione e spedizione dell'ordine solo se a mano non erano state scritte
        if (s.first && !Number(s.manual.fee) && !Number(s.manual.shipIn)) { s.manual.fee = money(o.seller_fee_amount); s.manual.shipIn = money(o.order_shipping_method?.seller_price); }
        continue;
      }
      const c = s.c;
      data.sales.push({ id: uid(), cardId: c.id, date, qty: s.q, unit: s.unit, platform: "CardTrader", shipIn: s.first ? money(o.order_shipping_method?.seller_price) : 0, shipOut: 0, fee: s.first ? money(o.seller_fee_amount) : 0,
        cost: c.lot ? null : (c.buy ?? null), lot: c.lot || "", order: oid, notes: "", created: Date.now(), snap: snap(c) });
      if (s.q >= Number(c.qty)) { c.status = "sold"; c.qty = s.q; c.loc = { s: null, p: null, sl: null }; c.ctp = null; }
      else c.qty = Number(c.qty) - s.q;
      c.updated = Date.now();
    }
  }
  const nNew = items.filter((x) => x.result === "vendita da registrare").length;
  return { changes, items, summary: `${mine.length} ordini CardTrader letti: ${changes} cambiamenti (${nNew} carte vendute da registrare${items.some((x) => /^(carta non trovata|in archivio solo)/.test(x.result)) ? ", alcune non le ho trovate in archivio" : ""}).` };
}
