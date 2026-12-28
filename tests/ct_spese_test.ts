// Prova dei conti di ct-spese (logic.ts): node --experimental-strip-types tests/ct_spese_test.ts
import { bought, dayOf, shipCards, shipments, spese } from "../supabase/functions/ct-spese/logic.ts";
let bad = 0; const chk = (m: string, ok: boolean, x?: unknown) => { console.log((ok ? "ok  : " : "FAIL: ") + m + (ok ? "" : " " + JSON.stringify(x))); if (!ok) bad++; };
const eur = (c: number) => ({ cents: c, currency: "EUR" });
const it = (p: number, at: string, o = {}) => ({ product_id: p, quantity: 1, buyer_price: eur(p), created_at: at, deleted_at: null, ...o });
const bx = (p: number, at: string, st = "pending", o = {}) => ({ product_id: p, quantity: { [st]: 1 }, buyer_price: eur(p), paid_at: at, cancelled_at: null, ...o });
const zero = (o = {}) => ({ via_cardtrader_zero: true, state: "done", paid_at: "2026-10-21T02:20:56.000Z", sent_at: "2026-10-21T12:00:00.000Z", buyer_total: eur(99999), order_shipping_method: { buyer_price: eur(1100) }, order_items: [], ...o });

chk("giorno italiano, inverno", dayOf("2026-12-27T23:30:00.000Z") === "2026-12-28"); chk("giorno italiano, estate", dayOf("2026-07-15T22:10:00.000Z") === "2026-07-16"); chk("data mancante", dayOf(null) === "" && dayOf("boh") === "");
let r = spese([zero({ order_items: [it(500, "2026-10-01T10:00:00Z"), it(250, "2026-10-01T10:00:01Z"), it(100, "2026-10-05T10:00:00Z")] })], []).days;
chk("spedizione Zero: ogni carta nel giorno in cui l'hai pagata", r["2026-10-01"].e === 750 && r["2026-10-01"].n === 2 && r["2026-10-05"].e === 100, r);
chk("il giorno della spedizione conta solo il trasporto, non di nuovo le carte", r["2026-10-21"].e === 0 && r["2026-10-21"].s === 1100 && r["2026-10-21"].p === 0, r["2026-10-21"]);
chk("carte pagate insieme = un pagamento", r["2026-10-01"].p === 1, r["2026-10-01"]);
r = spese([], [bx(300, "2026-12-28T05:28:51Z"), bx(200, "2026-12-28T05:28:51Z", "ok"), bx(700, "2026-12-28T09:00:00Z", "missing")]).days;
chk("box: in arrivo e arrivate sono spesa, mancanti sono rimborsi", r["2026-12-28"].e === 500 && r["2026-12-28"].n === 2 && r["2026-12-28"].r === 700 && r["2026-12-28"].p === 2, r);
r = spese([zero({ order_items: [it(500, "2026-10-01T10:00:00Z"), it(90, "2026-10-01T10:00:00Z", { deleted_at: "2026-10-03T10:00:00Z" })] })], []).days;
chk("riga tolta dall'ordine = rimborso", r["2026-10-01"].e === 500 && r["2026-10-01"].r === 90, r);
const wait = zero({ state: "paid", sent_at: null, order_items: [it(500, "2026-10-01T10:00:00Z"), it(100, "2026-10-01T10:00:00Z")] });
r = spese([wait], [bx(500, "2026-10-01T10:00:01Z", "ok"), bx(500, "2026-10-01T10:00:01Z", "ok"), bx(60, "2026-10-01T10:00:00Z", "ok")]).days;
chk("spedizione chiesta ma non partita: la stessa carta non si conta due volte", r["2026-10-01"].e === 500 + 100 + 500 + 60, r);
const dir = (o = {}) => ({ via_cardtrader_zero: false, state: "sent", paid_at: "2026-11-02T10:00:00Z", order_shipping_method: { buyer_price: eur(250) }, order_items: [it(400, "2026-10-30T10:00:00Z", { quantity: 3 })], ...o });
r = spese([dir()], []).days; chk("ordine diretto: nel giorno del pagamento, copie e spedizione", r["2026-11-02"].e === 1200 && r["2026-11-02"].n === 3 && r["2026-11-02"].s === 250 && !r["2026-10-30"], r);
r = spese([dir({ state: "canceled", cancelled_at: "2026-11-03T10:00:00Z" })], []).days; chk("ordine annullato: niente spesa né spedizione", r["2026-11-02"].e === 0 && r["2026-11-02"].r === 1200 && !r["2026-11-02"].s, r);
{ const x = spese([dir({ order_items: [it(1, "2026-10-30T10:00:00Z", { buyer_price: { cents: 500, currency: "USD" } })], order_shipping_method: null })], []); chk("valuta diversa: non sommata agli euro, ma segnalata", x.other === 1 && !Object.keys(x.days).length, x); }
chk("nessun acquisto", Object.keys(spese([], []).days).length === 0);
{ const o = zero({ id: 7, order_items: [it(500, "2026-10-01T23:30:00Z", { blueprint_id: 11, name: "Gigaplant", expansion: "Crimson Crisis", properties: { condition: "Near Mint" } }), it(90, "2026-10-01T10:00:00Z", { deleted_at: "2026-10-03T10:00:00Z" })] });
  const l = shipments([zero({ id: 5, paid_at: "2026-01-01T10:00:00Z", sent_at: null }), o, zero({ id: 9, state: "canceled" })]);
  chk("spedizioni: dalla più recente, senza annullate e senza carte rimborsate", l.length === 2 && l[0].i === 7 && l[0].n === 1 && l[0].e === 500 && l[0].s === 1100 && l[0].sent === "2026-10-21" && l[1].sent === "", l);
  const c = shipCards(o); chk("carte della spedizione: stampa, prezzo e giorno in cui è stata pagata", c.length === 1 && c[0].b === 11 && c[0].p === 500 && c[0].d === "2026-10-02" && c[0].props.condition === "Near Mint", c); }
{ const B = { blueprint_id: 11, name: "Gigaplant", expansion: "Crimson Crisis", game_id: 4 };
  const w = zero({ id: 8, state: "paid", sent_at: null, order_items: [it(500, "2026-10-01T10:00:00Z", B)] }), o = zero({ id: 7, order_items: [it(500, "2026-10-01T10:00:00Z", B), it(500, "2026-10-01T10:00:00Z", B), it(500, "2026-10-01T10:00:00Z", { ...B, deleted_at: "2026-10-03T10:00:00Z" })] });
  const x = bought([o, w, zero({ id: 9, state: "canceled", order_items: [it(500, "2026-10-01T10:00:00Z", B)] })], [bx(500, "2026-10-01T10:00:00Z", "ok", B), bx(300, "2026-12-28T05:28:51Z", "pending", { ...B, blueprint_id: 12 }), bx(300, "2026-12-28T05:28:51Z", "missing", B)]);
  chk("carte comprate: copie uguali insieme, stato, niente rimborsi, annullati o doppioni", JSON.stringify(x.rows) === JSON.stringify([["2026-12-28", 12, 1, 300, 0, "p"], ["2026-10-01", 11, 2, 500, 7, "s"], ["2026-10-01", 11, 1, 500, 8, "w"]]) && x.prints[11].join() === "Gigaplant,Crimson Crisis,4", x);
  const d = spese([o, w], [bx(300, "2026-12-28T05:28:51Z", "pending", B)]).days, sum = bought([o, w], [bx(300, "2026-12-28T05:28:51Z", "pending", B)]).rows.reduce((t, r) => t + r[2] * r[3], 0);
  chk("carte comprate e spesa danno lo stesso totale", sum === Object.values(d).reduce((t, x) => t + x.e, 0), sum); }
console.log("FAILS", bad); if (bad) process.exit(1);
