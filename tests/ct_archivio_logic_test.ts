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
// --- doppioni (compito "stessa vendita due volte")
{
  // 1) lo stesso ordine due volte nella stessa risposta (pagine che si spostano)
  const d3 = base(); linkProducts(d3, products, true);
  const o9 = { id: 9, code: "DUP", state: "paid", paid_at: "2026-12-12T10:00:00Z", order_items: [{ product_id: 9001, quantity: 1, seller_price: { cents: 1100 }, name: "Ash" }] };
  const rd = applyOrders(d3, [o9, structuredClone(o9)], since, false);
  check(rd.changes === 1, "same order twice in one response: preview counts it once");
  applyOrders(d3, [o9, structuredClone(o9)], since, true);
  check(d3.orders.length === 1 && d3.sales.length === 1 && d3.cards.find((c: any) => c.id === "a").qty === 2, "same order twice in one response: one order, one sale, stock down by 1");
  check(applyOrders(d3, [o9], since, true).changes === 0 && d3.sales.length === 1, "same order on the next run: nothing new");
  // 2) ordine eliminato a mano nell'app (le vendite restano): non torna al giro dopo
  d3.orders = []; d3.sales.forEach((x: any) => { x.order = ""; }); (d3 as any).settings = { ctSkip: ["9"] };
  const rs = applyOrders(d3, [o9], since, true);
  check(rs.changes === 0 && d3.sales.length === 1 && d3.orders.length === 0 && rs.items.some((x) => x.result.startsWith("ignorato")), "order deleted in the app is not registered again");
  // 3) vendita CardTrader già registrata a mano: collegata all'ordine, non duplicata
  const d4 = base(); linkProducts(d4, products, true);
  const A4 = d4.cards.find((c: any) => c.id === "a"); A4.qty = 2;   // una copia già venduta a mano
  d4.sales.push({ id: "m1", cardId: "a", date: "2026-12-11", qty: 1, unit: 11, platform: "CardTrader", fee: 0, shipIn: 0, shipOut: 0, cost: 10, lot: "", order: "", snap: { name: "Ash Blossom" } });
  const rm = applyOrders(d4, [o9], since, true);
  check(d4.sales.length === 1 && d4.sales[0].order === d4.orders[0].id && A4.qty === 2 && rm.items[0].result.startsWith("già registrata a mano"), "manual CardTrader sale linked to the order, stock untouched");
  // 3b) a mano dentro un ordine creato a mano: lo stesso ordine prende il codice CardTrader
  const d5 = base(); linkProducts(d5, products, true);
  d5.orders.push({ id: "h1", date: "2026-12-12", platform: "CardTrader", buyer: "", status: "da_spedire", notes: "", ext: "" });
  d5.sales.push({ id: "m2", cardId: "a", date: "2026-12-12", qty: 1, unit: 11, platform: "CardTrader", fee: 0.5, shipIn: 0, shipOut: 0, cost: 10, lot: "", order: "h1", snap: { name: "Ash Blossom" } });
  applyOrders(d5, [{ ...o9, seller_fee_amount: { cents: 60 } }], since, true);
  check(d5.orders.length === 1 && d5.orders[0].ext === "9" && d5.sales.length === 1 && d5.sales[0].order === "h1" && d5.sales[0].fee === 0.5, "hand-made order adopted, fee written by hand kept");
  // una vendita a mano a prezzo diverso NON viene scambiata per la stessa
  const d6 = base(); linkProducts(d6, products, true);
  d6.sales.push({ id: "m3", cardId: "a", date: "2026-12-12", qty: 1, unit: 5, platform: "CardTrader", fee: 0, shipIn: 0, shipOut: 0, cost: 10, lot: "", order: "", snap: { name: "Ash Blossom" } });
  applyOrders(d6, [o9], since, true);
  check(d6.sales.length === 2, "manual sale with a different price is a different sale");
}
// --- vendite senza inserzione collegata: riconosciute dalla stampa
{
  const item = (o: any = {}) => ({ product_id: 5001, blueprint_id: 100, quantity: 1, seller_price: { cents: 1200 }, name: "Ash Blossom", expansion: "MACR", properties: { condition: "Near Mint", yugioh_language: "en", first_edition: true }, ...o });
  const ord = (items: any[], o: any = {}) => ({ id: 50, code: "N1", state: "paid", paid_at: "2026-12-20T10:00:00Z", order_items: items, ...o });
  const run = (items: any[], data: any = base()) => ({ data, rep: applyOrders(data, [ord(items)], since, true) });
  let x = run([item()]);
  check(x.data.sales.length === 1 && x.data.sales[0].cardId === "a" && x.data.cards[0].qty === 2, "unlinked listing: same print/condition/language/edition -> card a");
  check(applyOrders(x.data, [ord([item()])], since, true).changes === 0 && x.data.sales.length === 1, "unlinked: re-run creates nothing");
  x = run([item({ properties: { condition: "Slightly Played", yugioh_language: "en", first_edition: false } })]);
  check(x.data.sales[0].cardId === "b" && x.data.cards[1].status === "sold", "unlinked: EX copy chosen, not the NM one");
  for (const [p, m] of [[{ condition: "Near Mint", yugioh_language: "fr", first_edition: true }, "other language"], [{ condition: "Near Mint", yugioh_language: "en", first_edition: false }, "other edition"], [{ condition: "Near Mint", yugioh_language: "en", first_edition: true, signed: true }, "signed"], [{}, "no condition"]] as any[]) {
    x = run([item({ properties: p })]);
    check(x.data.sales.length === 0 && x.rep.items[0].result.startsWith("in archivio solo") && /Non trovate/.test(x.data.orders[0].notes), `unlinked, ${m}: not guessed`);
  }
  x = run([item({ blueprint_id: 999 })]); check(x.data.sales.length === 0 && x.rep.items[0].result === "carta non trovata in archivio", "unlinked: print not in archive");
  // copie della stessa stampa divise in due voci: prima la più vecchia
  const d7 = base(); d7.cards.push({ id: "e", name: "Ash Blossom", game: "ygo", ct: 100, qty: 2, status: "coll", cond: "NM", lang: "EN", edition: "1st", buy: 7, buyDate: "2026-09-01", added: 4 } as any);
  const pre7 = applyOrders(d7, [ord([item({ quantity: 4 })]), ord([item({ quantity: 2 })], { id: 51, code: "N2", paid_at: "2026-12-21T10:00:00Z" })], since, false);
  check(d7.sales.length === 0 && pre7.items.filter((i) => i.result === "vendita da registrare").reduce((t, i) => t + parseInt(i.detail), 0) === 5, "preview counts each copy once across orders");
  x = run([item({ quantity: 4 })], d7);
  check(x.data.sales.map((s: any) => s.cardId + s.qty + s.cost).join() === "e27,a210", "quantity split on two entries, oldest first, each with its cost");
  // vendita CardTrader scritta a mano, carta mai collegata: non si raddoppia
  const d8 = base(); d8.cards[0].qty = 2;
  (d8.sales as any[]).push({ id: "m", cardId: "a", date: "2026-12-20", qty: 1, unit: 12, platform: "CardTrader", fee: 0, shipIn: 0, shipOut: 0, cost: 10, lot: "", order: "", snap: { name: "Ash Blossom" } });
  x = run([item()], d8); check(x.data.sales.length === 1 && x.data.cards[0].qty === 2 && x.data.sales[0].order === x.data.orders[0].id, "unlinked: manual sale adopted, not duplicated");
  // una copia collegata a un'altra inserzione non viene toccata
  const d9 = base(); linkProducts(d9, products, true); x = run([item()], d9); check(x.data.sales.length === 0 && x.data.cards[0].qty === 3, "copy linked to another listing left alone");
}
console.log(fails ? `FAILS ${fails}` : "FAILS 0");
if (fails) (globalThis as any).process?.exit?.(1);
