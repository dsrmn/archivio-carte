// Conti della spesa su CardTrader, giorno per giorno (ora italiana). Tutto in centesimi, nessuna chiamata esterna.
// Come funziona CardTrader Zero per chi compra:
//  - le carte si pagano subito e finiscono nella "box" (elenco ct0_box_items, con paid_at);
//  - quando si chiede la spedizione a casa nasce un ordine che le raccoglie: buyer_total comprende carte GIÀ pagate.
//    Di quell'ordine si conta quindi solo la spedizione; ogni carta va nel giorno in cui era stata pagata (created_at della riga).
//  - finché quell'ordine non parte, le stesse carte potrebbero risultare anche nella box: si contano una volta sola;
//  - una carta "missing" non è più disponibile ed è stata rimborsata: non è spesa.
export type Day = { e: number; n: number; p: number; r?: number; s?: number };   // e = speso in carte, n = copie, p = pagamenti, r = rimborsi, s = spedizioni
const fmt = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit" });
export const dayOf = (iso: unknown) => { const t = Date.parse(String(iso ?? "")); return Number.isFinite(t) ? fmt.format(t) : ""; };
const cents = (m: any) => { const c = Number(m?.cents); return Number.isFinite(c) ? c : 0; };
const CANCELED = /^cancell?ed$/;

/** ogni carta comprata, una riga per voce. st: "p" in viaggio verso CardTrader, "k" pronta da CardTrader, "w" spedizione in preparazione, "s" spedita a casa, "m" rimborsata */
type Line = { iso: unknown; b: number; g: number; name: string; exp: string; price: any; q: number; o: number; st: "p" | "k" | "w" | "s" | "m" };
function lines(orders: any[], box: any[]): Line[] {
  const out: Line[] = [];
  const add = (i: any, iso: unknown, q: number, o: number, st: Line["st"]) => out.push({ iso, b: Number(i.blueprint_id) || 0, g: Number(i.game_id) || 0, name: String(i.name ?? ""), exp: String(i.expansion ?? ""), price: i.buyer_price, q, o, st });
  for (const o of orders) {
    const off = CANCELED.test(String(o.state)) || !!o.cancelled_at, zero = o.via_cardtrader_zero === true;
    // ordine diretto: il giorno è quello del pagamento dell'ordine; Zero: quello di ogni carta
    for (const i of o.order_items ?? []) add(i, zero ? i.created_at ?? o.paid_at : o.paid_at, Number(i.quantity) || 1, Number(o.id) || 0, off || i.deleted_at ? "m" : o.sent_at ? "s" : "w");
  }
  const waiting: any[] = orders.filter((o) => o.via_cardtrader_zero === true && !o.sent_at && !o.cancelled_at && !CANCELED.test(String(o.state)))
    .flatMap((o) => (o.order_items ?? []).filter((i: any) => !i.deleted_at));
  const twin = (b: any) => {
    const k = waiting.findIndex((i) => i.product_id === b.product_id && cents(i.buyer_price) === cents(b.buyer_price) && Math.abs(Date.parse(i.created_at) - Date.parse(b.paid_at)) <= 5000);
    if (k >= 0) waiting.splice(k, 1); return k >= 0;
  };
  for (const b of box) {
    const q = b.quantity && typeof b.quantity === "object" ? b.quantity : { ok: Number(b.quantity) || 1 };
    if (Number(q.ok) > 0 && waiting.length && twin(b)) continue;
    for (const [state, n] of Object.entries(q)) if (Number(n) > 0) add(b, b.paid_at, Number(n), 0, state === "missing" || b.cancelled_at ? "m" : state === "ok" ? "k" : "p");
  }
  return out;
}
const isEur = (m: any) => String(m?.currency ?? m?.currency_iso ?? "EUR") === "EUR";

export function spese(orders: any[], box: any[]) {
  const days: Record<string, Day> = {}, times: Record<string, number[]> = {}; let other = 0;
  const day = (iso: unknown) => { const g = dayOf(iso); return g ? (days[g] ??= { e: 0, n: 0, p: 0 }) : null; };
  for (const l of lines(orders, box)) {
    if (!isEur(l.price)) { other++; continue; }
    const d = day(l.iso); if (!d) continue;
    if (l.st === "m") d.r = (d.r ?? 0) + cents(l.price) * l.q; else { d.e += cents(l.price) * l.q; d.n += l.q; }
    (times[dayOf(l.iso)] ??= []).push(Date.parse(String(l.iso)));
  }
  for (const o of orders) {
    const m = o.order_shipping_method?.buyer_price; if (CANCELED.test(String(o.state)) || o.cancelled_at || !o.paid_at || !cents(m)) continue;
    if (!isEur(m)) { other++; continue; }
    const d = day(o.paid_at); if (d) d.s = (d.s ?? 0) + cents(m);
  }
  // pagamenti: le carte pagate insieme hanno lo stesso orario, o quasi
  for (const [g, t] of Object.entries(times)) { t.sort((a, b) => a - b); days[g].p = t.filter((x, i) => !i || x - t[i - 1] > 60_000).length; }
  return { days, other };
}

/** le carte comprate, senza i rimborsi. prints: blueprint -> [nome, espansione, gioco]; rows: [giorno, blueprint, copie, prezzo di una copia in centesimi, numero di spedizione o 0, stato] */
export function bought(orders: any[], box: any[]) {
  const prints: Record<string, [string, string, number]> = {}, m = new Map<string, any[]>();
  for (const l of lines(orders, box)) {
    const d = dayOf(l.iso); if (l.st === "m" || !d || !l.b || !isEur(l.price)) continue;
    prints[l.b] ??= [l.name, l.exp, l.g];
    const p = cents(l.price), k = [d, l.b, p, l.o, l.st].join("|"), r = m.get(k);
    if (r) r[2] += l.q; else m.set(k, [d, l.b, l.q, p, l.o, l.st]);
  }
  return { prints, rows: [...m.values()].sort((a, b) => b[0].localeCompare(a[0]) || a[1] - b[1]) };
}

/** ordini arrivati o in viaggio verso casa, dal più recente: i = numero, d = giorno del pagamento, sent = giorno di partenza ("" se non ancora partito), n = copie, e = carte, s = spedizione */
export function shipments(orders: any[]) {
  return orders.filter((o) => !o.cancelled_at && !CANCELED.test(String(o.state)) && o.paid_at).map((o) => {
    const it = (o.order_items ?? []).filter((i: any) => !i.deleted_at);
    return { i: Number(o.id), d: dayOf(o.paid_at), sent: dayOf(o.sent_at), state: String(o.state ?? ""), zero: o.via_cardtrader_zero === true, n: it.reduce((a: number, i: any) => a + (Number(i.quantity) || 1), 0), e: it.reduce((a: number, i: any) => a + cents(i.buyer_price) * (Number(i.quantity) || 1), 0), s: cents(o.order_shipping_method?.buyer_price) };
  }).sort((a, b) => b.d.localeCompare(a.d) || b.i - a.i);
}
/** le carte di una spedizione, una per riga: b = blueprint, p = prezzo di una copia in centesimi, d = giorno in cui è stata pagata */
export function shipCards(o: any) {
  const zero = o.via_cardtrader_zero === true;
  return (o.order_items ?? []).filter((i: any) => !i.deleted_at).map((i: any) => ({ b: Number(i.blueprint_id) || 0, g: Number(i.game_id) || 0, c: Number(i.category_id) || 0, name: String(i.name ?? ""), exp: String(i.expansion ?? ""), q: Number(i.quantity) || 1, p: cents(i.buyer_price), d: dayOf(zero ? i.created_at ?? o.paid_at : o.paid_at), props: i.properties ?? {}, graded: i.graded === true }));
}
