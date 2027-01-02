// Test della parte "rete" della funzione Supabase ct-archivio (index.ts), con CardTrader e supabase-js finti.
// Si lancia con: npx --yes deno run --allow-env --allow-read --import-map tests/deno/import_map.json tests/ct_archivio_index_test.ts
let reply: unknown = [];
globalThis.fetch = (async (u: string) => {
  if (String(u).startsWith("https://api.cardtrader.com/")) return new Response(JSON.stringify(reply), { status: 200 });
  return new Response("no", { status: 404 });
}) as any;
(globalThis as any).SB = {
  tables: { sync_keys: [{ name: "ct", user_id: "u1", key: "chiave", since: null }], archivio: [{ user_id: "u1", version: 1, data: { cards: [], sales: [], orders: [] } }], ct_runs: [] },
  rpc: {},
};
let h: any; (Deno as any).serve = (f: any) => { h = f; };
Deno.env.set("SUPABASE_URL", "http://x"); Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "k"); Deno.env.set("CARDTRADER_TOKEN", "t");
await import("../supabase/functions/ct-archivio/index.ts");

const call = async (action: string) => { const r = await h(new Request("http://x", { method: "POST", headers: { Authorization: "Bearer JWT" }, body: JSON.stringify({ action, dry: true }) })); return { status: r.status, j: await r.json() }; };
let ok = 0, ko = 0; const chk = (n: string, c: boolean, x?: unknown) => { if (c) { ok++; console.log("✔ " + n); } else { ko++; console.log("✘ " + n, JSON.stringify(x)?.slice(0, 300)); } };

reply = [];
let r = await call("vendite");
chk("nessun ordine: risposta ok", r.status === 200 && r.j.ok === true, r);
r = await call("collega");
chk("nessuna inserzione: risposta ok", r.status === 200 && r.j.ok === true, r);
for (const bad of [{ error: "Unauthorized" }, null, "testo"]) {
  reply = bad;
  r = await call("vendite");
  chk(`ordini, risposta senza elenco (${JSON.stringify(bad)}): errore chiaro`, r.status === 500 && /risposta inattesa/.test(r.j.error), r);
  r = await call("collega");
  chk(`inserzioni, risposta senza elenco (${JSON.stringify(bad)}): errore chiaro`, r.status === 500 && /risposta inattesa/.test(r.j.error), r);
}
reply = { array: [] };
r = await call("vendite");
chk("elenco dentro {array: [...]}: accettato", r.status === 200 && r.j.ok === true, r);
console.log(`${ok} riusciti, ${ko} falliti`);
if (ko) Deno.exit(1);
