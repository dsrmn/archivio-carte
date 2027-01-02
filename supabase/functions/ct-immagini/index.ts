// Immagini CardTrader per una sola espansione, su richiesta, mentre l'utente inserisce una carta.
// Non salva nulla: restituisce nome, versione, rarità, numero, immagine e codici Cardmarket delle carte di quell'espansione.
// Con {list: true} restituisce invece l'elenco delle espansioni del gioco con la loro sigla.
// Segreto richiesto: CARDTRADER_TOKEN (lo stesso di ct-analisi).
import { createClient } from "jsr:@supabase/supabase-js@2";

const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const API = "https://api.cardtrader.com/api/v2";
const GAMES: Record<string, RegExp> = { "Yu-Gi-Oh!": /yu-?gi-?oh/i, "One Piece": /one\s*piece/i, "Pokémon": /pok[eé]mon/i };
const fold = (s: unknown) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, " ").trim();
const expKey = (n: string) => fold(n).replace(/\b(the|ocg|tcg)\b/g, " ").replace(/\s+/g, " ").trim();
const hasWords = (a: string, b: string) => b.length > 2 && (" " + a + " ").includes(" " + b + " ");
function findProp(o: unknown, part: RegExp, depth = 0): string {
  if (!o || typeof o !== "object" || depth > 3) return "";
  for (const [k, v] of Object.entries(o as Record<string, unknown>)) if (part.test(k) && (typeof v === "string" || typeof v === "number") && String(v).trim()) return String(v).trim();
  for (const v of Object.values(o as Record<string, unknown>)) { const r = findProp(v, part, depth + 1); if (r) return r; }
  return "";
}
const imgOf = (b: Record<string, any>) => { const u = b.image?.show?.url || b.image?.url || b.image_url || ""; return u ? (u.startsWith("http") ? u : "https://www.cardtrader.com" + u) : ""; };

async function ct(path: string, token: string) {
  for (let i = 0; i < 3; i++) {
    const r = await fetch(API + path, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(30_000) });
    if (r.status === 429) { await new Promise((s) => setTimeout(s, 1500)); continue; }
    if (!r.ok) throw new Error(`CardTrader ${path}: ${r.status}`);
    return await r.json();
  }
  throw new Error(`CardTrader ${path}: troppe richieste`);
}
// Una risposta senza elenco (messaggio di errore, pagina strana) è un errore, non "nessuna carta":
// altrimenti l'elenco vuoto resterebbe in memoria per ore e la carta sembrerebbe senza immagini.
const listOf = (j: any, path: string): any[] => {
  const l = Array.isArray(j) ? j : j?.array;
  if (!Array.isArray(l)) throw new Error(`CardTrader ${path}: risposta inattesa (nessun elenco)`);
  return l;
};
let cat: { at: number; games: Record<string, number>; exps: { id: number; game_id: number; name: string; code?: string }[] } | null = null;
async function catalog(token: string) {
  if (cat && Date.now() - cat.at < 60 * 60_000) return cat;
  const list = listOf(await ct("/games", token), "/games");
  const games: Record<string, number> = {};
  for (const [name, re] of Object.entries(GAMES)) { const x = list.find((y: Record<string, string>) => re.test(y.name) || re.test(y.display_name)); if (x) games[name] = x.id; }
  if (!Object.keys(games).length) throw new Error("CardTrader /games: nessuno dei giochi dell'archivio nell'elenco");
  const ex = listOf(await ct("/expansions", token), "/expansions");
  cat = { at: Date.now(), games, exps: ex.filter((e: { game_id: number }) => Object.values(games).includes(e.game_id)) };
  return cat;
}
const bpCache = new Map<number, { at: number; cards: unknown[] }>();

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const token = Deno.env.get("CARDTRADER_TOKEN");
    if (!token) return json({ error: "Manca il token CardTrader nei segreti di Supabase." }, 500);
    const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
    const jwt = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
    const { data: ud } = await db.auth.getUser(jwt);
    if (!ud?.user) return json({ error: "Accesso richiesto." }, 401);
    const body = await req.json().catch(() => ({}));
    const game = String(body.game || ""), expansion = String(body.expansion || "").slice(0, 200);
    const c = await catalog(token), gid = c.games[game];
    if (body.list) return json({ expansions: gid ? c.exps.filter((e) => e.game_id === gid && e.code).map((e) => ({ name: e.name, code: e.code })) : [] });
    if (!gid || !expansion.trim()) return json({ expansion: null, cards: [] });
    const k = expKey(expansion);
    let exps = c.exps.filter((e) => e.game_id === gid && expKey(e.name) === k);
    if (!exps.length && k) exps = c.exps.filter((e) => e.game_id === gid && (hasWords(expKey(e.name), k) || hasWords(k, expKey(e.name))))
      .sort((a, b) => Number(expKey(b.name).startsWith(k + " ")) - Number(expKey(a.name).startsWith(k + " ")) || a.name.length - b.name.length);
    if (!exps.length) return json({ expansion: null, cards: [] });
    const e = exps[0];
    let hit = bpCache.get(e.id);
    // un'espansione appena uscita può non avere ancora carte: quella lista vuota si ricontrolla dopo 10 minuti, non dopo 6 ore
    if (!hit || Date.now() - hit.at > (hit.cards.length ? 6 * 60 * 60_000 : 10 * 60_000)) {
      const path = `/blueprints/export?expansion_id=${e.id}`;
      const cards = listOf(await ct(path, token), "/blueprints/export").map((b: Record<string, any>) => ({ n: b.name, v: b.version || null, r: findProp(b.fixed_properties ?? b, /rarity/i) || null, c: findProp(b.fixed_properties ?? b, /collector/i) || null, i: imgOf(b) || null, m: (b.card_market_ids || []).slice(0, 4) }))
        .filter((x: { i: string | null; c: string | null }) => x.i || x.c);
      hit = { at: Date.now(), cards }; bpCache.set(e.id, hit);
      if (bpCache.size > 200) bpCache.delete(bpCache.keys().next().value!);
    }
    return json({ expansion: e.name, cards: hit.cards });
  } catch (err) {
    return json({ error: String((err as Error)?.message || err) }, 500);
  }
});
