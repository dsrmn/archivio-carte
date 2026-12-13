import { linkProducts, applyOrders } from "../supabase/functions/ct-archivio/logic.ts";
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
// --- vendite
const since = new Date("2026-11-30T00:00:00Z").getTime();
const orders = [
  { id: 1, code: "A1", state: "paid", paid_at: "2026-12-10T10:00:00Z", buyer: { username: "luca" }, seller_fee_amount: { cents: 60 }, order_shipping_method: { seller_price: { cents: 150 } },
    order_items: [{ product_id: 9001, quantity: 2, seller_price: { cents: 1100 }, name: "Ash Blossom" }, { product_id: 9003, quantity: 1, seller_price: { cents: 2400 }, name: "Fiendsmith" }, { product_id: 7777, quantity: 1, seller_price: { cents: 100 }, name: "Non collegata" }] },
  { id: 2, code: "B2", state: "sent", paid_at: "2026-12-11T10:00:00Z", sent_at: "2026-12-12T09:00:00Z", buyer: { username: "anna" }, seller_fee_amount: { cents: 45 }, order_shipping_method: { seller_price: { cents: 0 }, tracking_code: "RR1" },
    order_items: [{ product_id: 9002, quantity: 1, seller_price: { cents: 900 }, name: "Ash Blossom" }] },
  { id: 3, code: "OLD", state: "done", paid_at: "2026-11-01T10:00:00Z", order_items: [{ product_id: 9001, quantity: 1, seller_price: { cents: 1 } }] },
];
const dry = applyOrders(d, orders, since, false);
check(dry.changes === 2 && d.sales.length === 0, "dry run orders: 2 new, nothing written");
const r1 = applyOrders(d, orders, since, true);
check(d.orders.length === 2 && d.sales.length === 3, "2 orders, 3 sales (old order before 'since' ignored)");
const o1 = d.orders.find((o: any) => o.ext === "1"), o2 = d.orders.find((o: any) => o.ext === "2");
check(o1.status === "da_spedire" && o1.buyer === "luca" && /Non trovate in archivio: Non collegata/.test(o1.notes), "order 1 status, buyer, missing note");
check(o2.status === "spedito" && o2.tracking === "RR1" && o2.shipDate === "2026-12-12", "order 2 shipped with tracking");
const s1 = d.sales.filter((x: any) => x.order === o1.id);
check(s1[0].fee === 0.6 && s1[0].shipIn === 1.5 && s1[1].fee === 0 && s1[0].unit === 11 && s1[0].qty === 2 && s1[0].cost === 10, "fee & shipping on first line, cost from card");
check(s1[1].cost === null && s1[1].lot === "L1", "lot card sale has lot, no cost");
check(A.qty === 1 && A.status === "sale" && C.status === "sold" && C.ctp === null && B.status === "sold", "stock updated (partial and full)");
// rerun: idempotent; then status update and cancellation
check(applyOrders(d, orders, since, true).changes === 0, "re-run creates nothing");
orders[0].state = "arrived";
check(applyOrders(d, orders, since, true).changes === 1 && o1.status === "consegnato", "status updated to delivered");
orders[1].state = "canceled";
applyOrders(d, orders, since, true);
check(!d.orders.some((o: any) => o.ext === "2") && B.status === "coll" && B.qty === 1 && d.sales.length === 2, "cancelled order removed, card restored");
// oversold: product sold more than in archive
const d2 = base(); linkProducts(d2, products, true);
const r3 = applyOrders(d2, [{ id: 5, code: "X", state: "paid", paid_at: "2026-12-12T10:00:00Z", order_items: [{ product_id: 9002, quantity: 3, seller_price: { cents: 900 }, name: "Ash" }] }], since, true);
check(d2.sales[0].qty === 1 && /2 in più/.test(d2.orders[0].notes), "oversold quantity capped and noted");
console.log(fails ? `FAILS ${fails}` : "FAILS 0");
if (fails) (globalThis as any).process?.exit?.(1);
