import { linkProducts, toPending, updateOrders } from "../supabase/functions/ct-archivio/logic.ts";
let fails = 0; const check = (c: boolean, m: string) => { console.log((c ? "ok  : " : "FAIL: ") + m); if (!c) fails++; };
const base = () => ({ cards: [
  { id: "a", name: "Ash Blossom", game: "ygo", ct: 100, qty: 3, status: "coll", cond: "NM", lang: "EN-US", edition: "1st", buy: 10, buyDate: "2026-11-01", added: 1 },
  { id: "b", name: "Ash Blossom", game: "ygo", ct: 100, qty: 1, status: "coll", cond: "EX", lang: "EN", edition: "", buy: 8, buyDate: "2026-10-01", added: 2 },
  { id: "c", name: "Fiendsmith", game: "ygo", ct: 200, qty: 1, status: "coll", cond: "NM", lang: "IT", edition: "", lot: "L1", buyDate: "2026-11-02", added: 3 },
  { id: "d", name: "Mew ex", game: "pkm", ct: 300, qty: 1, status: "sold", cond: "NM", lang: "EN" },
], sales: [], orders: [] as any[] });
const products = [
  { id: 9001, blueprint_id: 100, name_en: "Ash Blossom", quantity: 2, price_cents: 1200, properties_hash: { condition: "Near Mint", mtg_language: "en", first_edition: true } },
  { id: 9002, blueprint_id: 100, name_en: "Ash Blossom", quantity: 1, price_cents: 900, properties_hash: { condition: "Slightly Played", yugioh_language: "en", first_edition: false } },
  { id: 9003, blueprint_id: 200, name_en: "Fiendsmith", quantity: 1, price_cents: { cents: 2500 }, properties_hash: { condition: "Near Mint", yugioh_language: "it" } },
  { id: 9004, blueprint_id: 300, name_en: "Mew ex", quantity: 1, price_cents: 500, properties_hash: { condition: "Near Mint", pokemon_language: "en" } },
  { id: 9005, blueprint_id: 999, name_en: "Sconosciuta", quantity: 1, price_cents: 100, properties_hash: { condition: "Played" } },
  { id: 9006, blueprint_id: 100, name_en: "Ash Blossom", quantity: 1, price_cents: 1100, properties_hash: { condition: "Near Mint", yugioh_language: "it", first_edition: true } },
];
// --- collega (anteprima e applica)
let d = base(); const pre = linkProducts(d, products, false);
check(pre.changes === 3 && d.cards.every((c: any) => !c.ctp), "dry run: 3 links, nothing written");
const res = linkProducts(d, products, true);
const A = d.cards.find((c: any) => c.id === "a"), B = d.cards.find((c: any) => c.id === "b"), C = d.cards.find((c: any) => c.id === "c");
check(A.ctp === 9001 && A.status === "sale" && A.plat === "CardTrader" && A.sell === 12, "NM 1st EN listing -> card a (EN-US counts as EN)");
check(B.ctp === 9002 && B.sell === 9, "SP listing -> EX card b");
check(C.ctp === 9003 && C.sell === 25, "price in {cents} object");
check(res.items.find((x) => x.name === "Mew ex")!.result.startsWith("nessuna copia libera"), "sold card not linked");
check(res.items.find((x) => x.name === "Sconosciuta")!.result === "carta non in archivio", "unknown blueprint reported");
check(res.items.filter((x) => x.name === "Ash Blossom" && x.result.startsWith("nessuna copia")).length === 1, "IT listing without matching free copy reported");
check(linkProducts(d, products, true).changes === 0, "second run: nothing new to link");
check(linkProducts(d, products.filter((p) => p.id !== 9001), false).items.some((x) => x.result.startsWith("non è più su CardTrader")), "missing listing reported");
// --- vendite: in sosta, mai nell'archivio
const since = new Date("2026-11-30T00:00:00Z").getTime();
const orders: any[] = [
  { id: 1, code: "A1", state: "paid", paid_at: "2026-12-10T10:00:00Z", buyer: { username: "luca" }, seller_fee_amount: { cents: 60 }, order_shipping_method: { seller_price: { cents: 150 } },
    order_items: [{ product_id: 9001, blueprint_id: 100, quantity: 2, seller_price: { cents: 1100 }, name: "Ash Blossom", expansion: "MACR", properties: { condition: "Near Mint", yugioh_language: "en", first_edition: true } }, { product_id: 7, quantity: 1, seller_price: { cents: 1 }, name: "Tolta", deleted_at: "x" }] },
  { id: 2, code: "B2", state: "sent", paid_at: "2026-12-11T23:30:00Z", sent_at: "2026-12-12T09:00:00Z", order_shipping_method: { tracking_code: "RR1" }, order_items: [{ product_id: 9002, quantity: 1, bundle_size: 3, seller_price: { cents: 900 }, name: "Ash", properties: { signed: true } }] },
  { id: 3, code: "OLD", state: "done", paid_at: "2026-11-01T10:00:00Z", order_items: [] },
  { id: 4, code: "C4", state: "canceled", paid_at: "2026-12-13T10:00:00Z", order_items: [] },
];
const d0: any = base(), before = JSON.stringify(d0), p0 = toPending(d0, [...orders, orders[0]], since);
check(JSON.stringify(d0) === before, "pending: archive untouched");
check(p0.rows.map((r) => r.ext).join() === "1,2" && p0.cancelled.join() === "4", "pending: new orders once, old ignored, cancelled apart");
const v1 = p0.rows[0].dati, i1 = v1.voci[0];
check(v1.voci.length === 1 && i1.qta === 2 && i1.prezzo === 11 && i1.ct === 100 && i1.ctp === 9001 && i1.cond === "NM" && i1.lingua === "EN" && i1.prima === true && !i1.speciale, "pending: item data");
check(v1.commissione === 0.6 && v1.spedizione === 1.5 && v1.acquirente === "luca" && v1.stato === "da_spedire", "pending: fee, shipping, buyer");
check(p0.rows[1].data === "2026-12-12" && p0.rows[1].dati.voci[0].qta === 3 && p0.rows[1].dati.voci[0].speciale && p0.rows[1].dati.voci[0].cond === null && p0.rows[1].dati.tracking === "RR1", "pending: Rome date, bundle, signed");
check(toPending({ orders: [{ ext: "1" }], settings: { ctSkip: ["2"] } }, orders, since).rows.length === 0, "pending: registered or deleted orders do not come back");
// --- ordini già confermati
const d1: any = { orders: [{ id: "o1", ext: "1", status: "da_spedire" }, { id: "o4", ext: "4", status: "da_spedire" }], sales: [{ id: "s", order: "o4" }] };
orders[0].state = "sent"; orders[0].sent_at = "2026-12-14T10:00:00Z"; orders[0].order_shipping_method.tracking_code = "T1";
check(updateOrders(d1, orders, since, false).changes === 1 && d1.orders[0].status === "da_spedire", "update: dry run writes nothing");
const u = updateOrders(d1, orders, since, true);
check(d1.orders[0].status === "spedito" && d1.orders[0].tracking === "T1" && d1.orders[0].shipDate === "2026-12-14", "update: shipped with tracking");
check(u.annullati.join() === "4" && d1.orders.length === 2 && d1.sales.length === 1, "update: cancelled order only reported");
check(updateOrders(d1, orders, since, true).changes === 0, "update: second run changes nothing");
d1.orders[1].status = "reso"; check(updateOrders(d1, orders, since, true).annullati.length === 0, "update: returned order no longer reported");
console.log(fails ? `FAILS ${fails}` : "FAILS 0");
if (fails) (globalThis as any).process?.exit?.(1);
