// Test della funzione Supabase ct-analisi (usata da vecchio.html), con CardTrader, PokémonTCG e supabase-js finti.
// Controlla soprattutto che un errore momentaneo di CardTrader o di PokémonTCG non cancelli le proposte già trovate.
// Si lancia con: npx --yes deno run --allow-env --allow-read --import-map tests/deno/import_map.json tests/ct_analisi_test.ts
globalThis.fetch = (async (u: string) => {
  const url = new URL(u), p = url.pathname + url.search, J = (x: unknown) => new Response(JSON.stringify(x));
  if (p.endsWith("/games")) return J({ array: [{ id: 4, name: "Yu-Gi-Oh!", display_name: "Yu-Gi-Oh!" }, { id: 5, name: "Pokemon", display_name: "Pokémon" }] });
  if (p.endsWith("/expansions")) return J([{ id: 10, game_id: 4, name: "Crimson Crisis", code: "CRMS" }, { id: 30, game_id: 4, name: "Broken Set", code: "BRK" }]);
  if (p.includes("expansion_id=10")) return J([{ id: 100, name: "Blackwing - Gale the Whirlwind", expansion_id: 10, image_url: "https://x/100.jpg", fixed_properties: { yugioh_rarity: "Rare", collector_number: "CRMS-EN004" } }]);
  if (p.includes("expansion_id=30")) return new Response("boom", { status: 500 });
  if (u.includes("api.pokemontcg.io")) { const q = url.searchParams.get("q") || "";
    if (q.includes("Pikachu")) return new Response("down", { status: 503 });
    return J({ data: [] }); }
  return new Response("no", { status: 404 });
}) as any;
const old = { card_id: "c2", user_id: "u1", status: "trovata", ct_blueprint: 300, image_url: "https://x/300.jpg", candidates: 1, source: "cardtrader" };
const oldP = { card_id: "c3", user_id: "u1", status: "trovata", image_url: "https://images.pokemontcg.io/base-58.png", candidates: 1, source: "pokemontcg" };
(globalThis as any).SB = { tables: {
  cards: [
    { id: "c1", user_id: "u1", game: "Yu-Gi-Oh!", expansion: "Crimson Crisis", name: "Blackwing - Gale the Whirlwind", rarity: "Rare" },
    { id: "c2", user_id: "u1", game: "Yu-Gi-Oh!", expansion: "Broken Set", name: "Carta del set rotto", rarity: "Rare" },
    { id: "c3", user_id: "u1", game: "Pokémon", expansion: "Base Set", name: "Pikachu (58/102)", rarity: "Common" },
    { id: "c4", user_id: "u1", game: "Pokémon", expansion: "Base Set", name: "Charmander (46/102)", rarity: "Common" },
  ],
  card_proposals: [{ ...old }, { ...oldP }],
}, rpc: {} };
let h: any; (Deno as any).serve = (f: any) => { h = f; };
Deno.env.set("SUPABASE_URL", "http://x"); Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "k"); Deno.env.set("CARDTRADER_TOKEN", "CT");
await import("../supabase/functions/ct-analisi/index.ts");

const call = async (body: unknown, jwt = "JWT") => { const r = await h(new Request("http://x", { method: "POST", headers: { Authorization: "Bearer " + jwt }, body: JSON.stringify(body) })); return { status: r.status, j: await r.json() }; };
let ok = 0, ko = 0; const chk = (n: string, c: boolean, x?: unknown) => { if (c) { ok++; console.log("✔ " + n); } else { ko++; console.log("✘ " + n, JSON.stringify(x)?.slice(0, 400)); } };
const prop = (id: string) => (globalThis as any).SB.tables.card_proposals.find((x: any) => x.card_id === id);

let r = await call({ offset: 0, limit: 40 }, "BAD");
chk("senza accesso: rifiutata", r.status === 401, r);
r = await call({ offset: 0, limit: 40 });
chk("giro completato", r.status === 200 && r.j.ok && r.j.done, r);
chk("carta trovata su CardTrader: proposta salvata", prop("c1")?.status === "trovata" && prop("c1")?.ct_blueprint === 100, prop("c1"));
chk("CardTrader in errore su un'espansione: la proposta già trovata resta", prop("c2")?.status === "trovata" && prop("c2")?.ct_blueprint === 300, prop("c2"));
chk("PokémonTCG giù: la proposta già trovata resta", prop("c3")?.status === "trovata" && prop("c3")?.source === "pokemontcg", prop("c3"));
chk("Pokémon non trovato da nessuna parte: segnato come non trovato", prop("c4")?.status === "espansione_non_trovata", prop("c4"));
const run = (globalThis as any).SB.tables.ct_runs?.at(-1)?.info;
chk("gli errori finiscono nel registro del giro", run && run.errors.some((e: string) => e.includes("Broken Set")) && run.errors.some((e: string) => e.includes("Pikachu")), run);
console.log(`${ok} ok, ${ko} falliti`);
if (ko) Deno.exit(1);
