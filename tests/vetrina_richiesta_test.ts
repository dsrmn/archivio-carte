// Test della funzione Supabase vetrina-richiesta, con Telegram e supabase-js finti.
// Si lancia con: npx --yes deno run --allow-env --allow-read --import-map tests/deno/import_map.json tests/vetrina_richiesta_test.ts
const TOKEN = "abcdefghijklmnopqrstuvwxyz012345";
const sent: string[] = []; let tgOk = true;
globalThis.fetch = (async (u: string, init?: RequestInit) => {
  if (String(u).includes("api.telegram.org")) {
    const text = JSON.parse(String(init?.body)).text as string; sent.push(text);
    return new Response("{}", { status: tgOk && text.length <= 4096 ? 200 : 400 });   // come Telegram: oltre 4096 caratteri rifiuta
  }
  return new Response("no", { status: 404 });
}) as any;
const long = "Nome di carta lunghissimo per provare il limite dei messaggi di Telegram ".repeat(2);
const stock = Array.from({ length: 60 }, (_, i) => ({ card_id: "c" + i, name: i < 2 ? ["Blue-Eyes <White> Dragon", "Pikachu & Co"][i] : long + i, expansion: "Espansione " + i, rarity: "Ultra Rare", qty: 3 }));
(globalThis as any).SB = {
  tables: { share_links: [{ token: TOKEN, user_id: "u1", title: "Vetrina" }], vetrina_requests: [] },
  rpc: { guest_stock2: (a: Record<string, unknown>) => a.p_token === TOKEN ? stock : [] },
};
let h: any; (Deno as any).serve = (f: any) => { h = f; };
Deno.env.set("SUPABASE_URL", "http://x"); Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "k");
Deno.env.set("TELEGRAM_BOT_TOKEN", "BOT"); Deno.env.set("TELEGRAM_CHAT_ID", "1");
await import("../supabase/functions/vetrina-richiesta/index.ts");

const call = async (body: string) => { const r = await h(new Request("http://x", { method: "POST", body })); return { status: r.status, j: await r.json() }; };
const req = (o: Record<string, unknown>) => call(JSON.stringify({ token: TOKEN, name: "Mario", contact: "@mario", ...o }));
let ok = 0, ko = 0; const chk = (n: string, c: boolean, x?: unknown) => { if (c) { ok++; console.log("✔ " + n); } else { ko++; console.log("✘ " + n, JSON.stringify(x)?.slice(0, 300)); } };
const reqs = () => (globalThis as any).SB.tables.vetrina_requests;

for (const b of ["null", "42", "[1,2]", '"testo"', "{rotto"]) {
  const r = await call(b);
  chk(`richiesta non valida (${b}): errore 400, non 500`, r.status === 400, r);
}
let r = await req({ token: "corto", items: [{ card_id: "c0", qty: 1 }] });
chk("link non valido: rifiutato", r.status === 400, r);
r = await req({ name: "", items: [{ card_id: "c0", qty: 1 }] });
chk("senza nome: rifiutata", r.status === 400, r);
r = await req({ items: [{ card_id: "non-esiste", qty: 1 }, null] });
chk("carte non disponibili: 409, niente salvato", r.status === 409 && reqs().length === 0, r);

r = await req({ items: [{ card_id: "c0", qty: 9 }, { card_id: "c0", qty: 1 }, { card_id: "c1", qty: -4 }] });
const saved = reqs()[0];
chk("richiesta salvata e avvisata", r.status === 200 && r.j.notified === true && saved?.notified === true, r);
chk("copie limitate a quelle disponibili, niente doppioni", saved.items.length === 2 && saved.items[0].qty === 3 && saved.items[1].qty === 1 && saved.total_qty === 4, saved.items);
chk("nomi con < > & non rompono il messaggio", sent[0].includes("Blue-Eyes &lt;White&gt; Dragon") && sent[0].includes("Pikachu &amp; Co"), sent[0]);

r = await req({ items: stock.slice(0, 50).map((s) => ({ card_id: s.card_id, qty: 1 })), note: "Nota ".repeat(60) });
const last = sent[sent.length - 1];
chk("50 carte dai nomi lunghi: il messaggio arriva lo stesso", r.status === 200 && r.j.notified === true && last.length <= 4096, { status: r.status, len: last.length });
chk("le carte che non entrano sono riassunte in una riga", /… e altre \d+ carte/.test(last) && last.includes("Totale: 50 carte, 50 copie"), last.slice(-400));
chk("salvate comunque tutte le 50 carte", reqs()[reqs().length - 1].items.length === 50);

tgOk = false;
r = await req({ items: [{ card_id: "c5", qty: 1 }] });
chk("Telegram non risponde: richiesta salvata, segnata come non avvisata", r.status === 200 && r.j.notified === false && reqs()[reqs().length - 1].notified === false, r);
tgOk = true;

for (let i = reqs().length; i < 10; i++) await req({ items: [{ card_id: "c7", qty: 1 }] });
r = await req({ items: [{ card_id: "c7", qty: 1 }] });
chk("più di 10 richieste in un'ora: 429", r.status === 429, r);

console.log(`${ok} ok, ${ko} falliti`);
if (ko) Deno.exit(1);
