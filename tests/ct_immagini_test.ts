// Test della funzione Supabase ct-immagini, con CardTrader e supabase-js finti.
// Si lancia con: npx --yes deno run --allow-env --allow-read --import-map tests/deno/import_map.json tests/ct_immagini_test.ts
const calls: string[] = []; let flaky = 0, odd = 0;
globalThis.fetch = (async (u: string) => { calls.push(u); const p = new URL(u).pathname + new URL(u).search;
  const J = (x: unknown) => new Response(JSON.stringify(x));
  if (p.endsWith("/games")) return J({ array: [{ id: 1, name: "Magic", display_name: "Magic" }, { id: 4, name: "Yu-Gi-Oh!", display_name: "Yu-Gi-Oh!" }, { id: 15, name: "One Piece", display_name: "One Piece Card Game" }, { id: 5, name: "Pokemon", display_name: "Pokémon" }] });
  if (p.endsWith("/expansions")) return J([{ id: 10, game_id: 4, name: "Crimson Crisis", code: "CRMS" }, { id: 11, game_id: 4, name: "Light of Destruction", code: "LODT" }, { id: 20, game_id: 15, name: "Romance Dawn", code: "OP01" }, { id: 30, game_id: 4, name: "Broken Set", code: "BRK" }, { id: 40, game_id: 5, name: "Surging Sparks", code: "SSP" }, { id: 50, game_id: 5, name: "Megalo Cannon", code: "M3" }, { id: 51, game_id: 5, name: "Mega Evolution", code: "MEG" }, { id: 60, game_id: 4, name: "Odd Response", code: "ODD" }]);
  if (p.includes("expansion_id=60")) { odd++; return odd === 1 ? J({ error: "Internal", message: "try later" }) : J([{ id: 600, name: "Odd Card", expansion_id: 60, image_url: "https://x/600.jpg", fixed_properties: { yugioh_rarity: "Rare", collector_number: "ODD-EN001" } }]); }
  if (p.includes("expansion_id=10")) return J([{ id: 100, name: "Blackwing - Gale the Whirlwind", expansion_id: 10, image_url: "https://cardtrader.com/uploads/blueprints/image/100/preview_a.jpg", image: { url: "/uploads/blueprints/image/100/a.jpg", show: { url: "/uploads/blueprints/image/100/show_a.jpg" } }, fixed_properties: { yugioh_rarity: "Rare", collector_number: "CRMS-EN004" } },
    { id: 101, name: "Blackwing Armor Master", expansion_id: 10, image_url: "https://x/101.jpg", fixed_properties: { yugioh_rarity: "Ultra Rare", collector_number: "CRMS-EN041" } }, { id: 102, name: "Blackwing Armor Master", expansion_id: 10, image_url: "https://x/102.jpg", fixed_properties: { yugioh_rarity: "Ultimate Rare", collector_number: "CRMS-EN041" } }]);
  if (p.includes("expansion_id=30")) return new Response("boom", { status: 500 });
  if (p.includes("expansion_id=40")) return J([{ id: 400, name: "Ceruledge ex", expansion_id: 40, image_url: "https://x/400.jpg", fixed_properties: { pokemon_rarity: "Double Rare", collector_number: "036/191" } }, { id: 401, name: "Ceruledge ex", expansion_id: 40, image_url: "https://x/401.jpg", fixed_properties: { pokemon_rarity: "Ultra Rare", collector_number: "217/191" } },
    { id: 402, name: "Charcadet", expansion_id: 40, image_url: "https://x/402.jpg", fixed_properties: { pokemon_rarity: "Common", collector_number: "032/191" } }, { id: 403, name: "Charcadet", expansion_id: 40, image_url: "https://x/403.jpg", fixed_properties: { pokemon_rarity: "Common", collector_number: "033/191" } }]);
  if (p.includes("expansion_id=50")) return J([{ id: 500, name: "Bulbasaur", expansion_id: 50, image_url: "https://x/500.jpg", fixed_properties: { pokemon_rarity: "Common", collector_number: "001/080" } }]);
  if (p.includes("expansion_id=51")) return J([{ id: 510, name: "Bulbasaur", expansion_id: 51, image_url: "https://x/510.jpg", fixed_properties: { pokemon_rarity: "Illustration Rare", collector_number: "133/132" } }, { id: 511, name: "Bulbasaur", expansion_id: 51, image_url: "https://x/511.jpg", fixed_properties: { pokemon_rarity: "Common", collector_number: "001/132" } }]);
  if (p.includes("expansion_id=11")) return J([{ id: 110, name: "Judgment Dragon", expansion_id: 11, image_url: "https://x/110.jpg", fixed_properties: { yugioh_rarity: "Secret Rare" } }, { id: 111, name: "Judgment Dragon", expansion_id: 11, image_url: "https://x/111.jpg", fixed_properties: { yugioh_rarity: "Ultra Rare" } }]);
  if (p.includes("expansion_id=20")) return J([{ id: 200, name: "Roronoa Zoro", version: "", expansion_id: 20, image_url: "https://x/200.jpg", card_market_ids: [690368], fixed_properties: { onepiece_rarity: "Leader", collector_number: "OP01-001" } }, { id: 201, name: "Roronoa Zoro", version: "Alternate Art", expansion_id: 20, image_url: "https://x/201.jpg", card_market_ids: [690369], fixed_properties: { onepiece_rarity: "Leader" } }]);
  if (u.includes("api.pokemontcg.io")) { const q = new URL(u).searchParams.get("q") || "";
    const P = (id: string, name: string, number: string, rarity: string, set: string, pt: number) => ({ id, name, number, rarity, set: { id: set, name: set, printedTotal: pt }, images: { small: `https://images.pokemontcg.io/${id}.png`, large: `https://images.pokemontcg.io/${id}_hires.png` } });
    if (q.includes("Errore")) return new Response("down", { status: 503 });
    if (q.includes("Venusaur")) { flaky++; if (flaky === 1) return new Response("err", { status: 500 }); return J({ data: q.includes("rarity:") ? [P("me1-178", "Mega Venusaur ex", "178", "Special Illustration Rare", "Mega Evolution", 132)] : [] }); }
    if (q.includes("Bulbasaur")) return J({ data: [P("me1-133", "Bulbasaur", "133", "Illustration Rare", "Mega Evolution", 132), P("me1-1", "Bulbasaur", "1", "Common", "Mega Evolution", 132), P("sv3pt5-1", "Bulbasaur", "1", "Common", "151", 165), P("x-1", "Bulbasaur ex", "2", "Ultra Rare", "Mega Evolution", 132)] });
    if (q.includes("Ursaluna")) return J({ data: q.includes("number:") ? [] : [P("svp-177", "Bloodmoon Ursaluna ex", "177", "Promo", "Scarlet & Violet Black Star Promos", 0), P("sv6-141", "Bloodmoon Ursaluna ex", "141", "Double Rare", "Twilight Masquerade", 167)] });
    if (q.includes("Pikachu")) return J({ data: [P("a-1", "Pikachu", "1", "Common", "Base", 102), P("b-2", "Pikachu", "2", "Common", "Jungle", 64)] });
    return J({ data: [] }); }
  return new Response("no", { status: 404 }); }) as any;
let h: any; (Deno as any).serve = (f: any) => { h = f; };
Deno.env.set("SUPABASE_URL", "http://x"); Deno.env.set("SUPABASE_SERVICE_ROLE_KEY", "k"); Deno.env.set("CARDTRADER_TOKEN", "CT");
await import("../supabase/functions/ct-immagini/index.ts");

const call = async (body: unknown, jwt = "JWT") => { const r = await h(new Request("http://x", { method: "POST", headers: { Authorization: "Bearer " + jwt }, body: JSON.stringify(body) })); return { status: r.status, j: await r.json() }; };
let ok = 0, ko = 0; const chk = (n: string, c: boolean, x?: unknown) => { if (c) { ok++; console.log("✔ " + n); } else { ko++; console.log("✘ " + n, JSON.stringify(x)?.slice(0, 300)); } };
let r = await call({ game: "Yu-Gi-Oh!", expansion: "Crimson Crisis" });
chk("immagini: espansione trovata", r.status === 200 && r.j.expansion === "Crimson Crisis" && r.j.cards.length > 0, r);
chk("immagini: ogni carta ha nome e immagine", r.j.cards.every((c: any) => c.n && c.i?.startsWith("http")), r.j.cards.slice(0, 2));
r = await call({ game: "Yu-Gi-Oh!", expansion: "Set che non esiste" });
chk("espansione sconosciuta: lista vuota", r.status === 200 && r.j.expansion === null && r.j.cards.length === 0, r);
r = await call({ game: "Magic", expansion: "Alpha" });
chk("gioco non coperto: lista vuota", r.status === 200 && r.j.cards.length === 0, r);
r = await call({ game: "Yu-Gi-Oh!", expansion: "Crimson Crisis" }, "BAD");
chk("senza accesso: rifiutata", r.status === 401, r);
r = await call({ game: "Yu-Gi-Oh!", expansion: "Crimson Crisis" });
chk("immagini: codici Cardmarket per collegare i prodotti", r.j.cards.some((c: any) => Array.isArray(c.m)), r.j.cards.slice(0, 2));
r = await call({ game: "Yu-Gi-Oh!", list: true });
chk("elenco sigle delle espansioni", r.status === 200 && r.j.expansions.some((e: any) => e.name === "Crimson Crisis" && e.code === "CRMS"), r);
r = await call({ game: "Yu-Gi-Oh!", expansion: "Odd Response" });
chk("risposta CardTrader senza elenco: errore chiaro, non \"nessuna carta\"", r.status === 500 && /nessun elenco/.test(r.j.error), r);
r = await call({ game: "Yu-Gi-Oh!", expansion: "Odd Response" });
chk("dopo la risposta strana la lista vuota non resta in memoria: al tentativo dopo arrivano le carte", r.status === 200 && r.j.cards.length === 1 && odd === 2, r);
console.log(`${ok} ok, ${ko} falliti`);
if (ko) Deno.exit(1);
