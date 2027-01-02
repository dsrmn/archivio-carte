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

export type Sosta = { ext: string; data: string; dati: Any };

/** ordini pagati dopo `since`, una volta sola anche se CardTrader li ripete fra una pagina e l'altra, dal più vecchio */
function paidOrders(orders: Any[], since: number): Any[] {
  const seen = new Set<string>();
  return orders.filter((o) => o.paid_at && new Date(o.paid_at).getTime() >= since && !seen.has(String(o.id)) && seen.add(String(o.id)))
    .sort((a, b) => new Date(a.paid_at).getTime() - new Date(b.paid_at).getTime());
}
const isCancelled = (o: Any) => /^cancel+ed$/i.test(String(o.state ?? ""));

/** vendite CardTrader nuove da mettere in sosta: non toccano l'archivio, le conferma la persona nell'app.
 *  `cancelled`: ordini annullati su CardTrader (se sono ancora in sosta si tolgono da lì) */
export function toPending(data: Any, orders: Any[], since: number): { rows: Sosta[]; cancelled: string[] } {
  const known = new Set<string>([...(data.orders ?? []).map((o: Any) => String(o.ext ?? "")), ...(data.settings?.ctSkip ?? []).map(String)]);   // già registrati, o eliminati a mano
  const rows: Sosta[] = [], cancelled: string[] = [];
  for (const o of paidOrders(orders, since)) {
    const ext = String(o.id);
    if (isCancelled(o)) { cancelled.push(ext); continue; }
    if (known.has(ext)) continue;
    const voci = (o.order_items ?? []).filter((i: Any) => !i.deleted_at).map((i: Any) => {
      const ph: Any = i.properties ?? i.properties_hash ?? {}, lg = prop(ph, /language/i), fe = prop(ph, /first_edition/i);
      return { nome: String(i.name ?? ""), espansione: String(i.expansion ?? ""), qta: Number(i.quantity || 1) * Number(i.bundle_size || 1), prezzo: money(i.seller_price),
        ct: Number(i.blueprint_id) || null, ctp: Number(i.product_id) || null, cond: COND[fold(prop(ph, /condition/i))] ?? null, lingua: lg === undefined ? null : ctLang(lg), prima: fe === undefined ? null : truthy(fe),
        speciale: truthy(prop(ph, /^signed$/i)) || truthy(prop(ph, /^altered$/i)) };
    });
    rows.push({ ext, data: romeDate(o.paid_at), dati: { codice: String(o.code ?? ext), zero: !!o.via_cardtrader_zero, acquirente: o.buyer?.username ?? "", stato: SHIP[o.state] ?? "da_spedire", tracking: o.order_shipping_method?.tracking_code ?? "",
      spedito: o.sent_at ? romeDate(o.sent_at) : "", spedizione: money(o.order_shipping_method?.seller_price), commissione: money(o.seller_fee_amount), voci } });
  }
  return { rows, cancelled };
}

/** ordini già confermati: aggiorna spedizione e tracking. Gli annullati non li tocca: li segnala, decide la persona */
export function updateOrders(data: Any, orders: Any[], since: number, apply: boolean): Report & { annullati: string[] } {
  const items: Item[] = [], annullati: string[] = []; let changes = 0;
  const byExt = new Map(((data.orders ?? []) as Any[]).filter((o) => o.ext).map((o) => [String(o.ext), o]));
  const mine = paidOrders(orders, since);
  for (const o of mine) {
    const prev = byExt.get(String(o.id)), code = o.code ?? o.id;
    if (!prev || prev.status === "reso") continue;
    if (isCancelled(o)) { annullati.push(String(o.id)); items.push({ name: `Ordine ${code}`, detail: "già nell'archivio", result: "annullato su CardTrader" }); continue; }
    const status = SHIP[o.state] ?? "da_spedire", tracking = o.order_shipping_method?.tracking_code ?? "", shipDate = o.sent_at ? romeDate(o.sent_at) : prev.shipDate || "";
    if (prev.status === status && (!tracking || prev.tracking === tracking) && (!shipDate || prev.shipDate === shipDate)) continue;
    if (prev.status === "perso" && status !== "perso") continue;
    changes++; items.push({ name: `Ordine ${code}`, detail: `${prev.status} → ${status}`, result: "stato aggiornato" });
    if (apply) Object.assign(prev, { status, tracking: tracking || prev.tracking || "", shipDate });
  }
  return { changes, items, annullati, summary: `${mine.length} ordini CardTrader letti` };
}
