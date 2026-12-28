// ct-spese: quanto spende il proprietario su CardTrader (ordini diretti e CardTrader Zero). SOLO LETTURA:
// chiama CardTrader solo in GET e non scrive niente nel database.
//  {}            totali per giorno (vedi logic.ts) ed elenco delle spedizioni; ogni volta rilegge tutto lo storico
//  {buys: true}  in più le carte comprate, giorno per giorno
//  {order: id}   le carte di una spedizione, per inserirle nell'archivio: lo fa il sito, dopo la conferma
// Mai venditori o indirizzi.
// Accesso: login del proprietario oppure header x-run-key (chiave "ct" in sync_keys).
// Segreto: CARDTRADER_TOKEN.
import { createClient } from "jsr:@supabase/supabase-js@2";
import { bought, shipCards, shipments, spese } from "./logic.ts";

const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-run-key", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { ...CORS, "Content-Type": "application/json" } });
const API = "https://api.cardtrader.com/api/v2";
const sleep = (ms: number) => new Promise((s) => setTimeout(s, ms));

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const token = Deno.env.get("CARDTRADER_TOKEN");
    if (!token) return json({ error: "Manca CARDTRADER_TOKEN nei segreti di Supabase." }, 500);
    const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });

    let userId = "";
    const runKey = req.headers.get("x-run-key");
    const { data: k } = await db.from("sync_keys").select("user_id,key").eq("name", "ct").maybeSingle();
    if (runKey) { if (k && k.key === runKey) userId = k.user_id; }
    else { const jwt = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, ""); const { data } = await db.auth.getUser(jwt); userId = data?.user?.id ?? ""; }
    if (!userId) return json({ error: "Accesso negato." }, 401);
    if (!k || k.user_id !== userId) return json({ error: "CardTrader è collegato solo all'account del proprietario: questo account non può usarlo." }, 403);

    const body = await req.json().catch(() => ({})) ?? {};

    const get = async (path: string) => {
      for (let i = 0; i < 5; i++) {
        const r = await fetch(API + path, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(60_000) });
        if (r.status === 429) { await sleep(1500 * (i + 1)); continue; }
        if (!r.ok) throw new Error(`CardTrader ${path.split("?")[0]}: ${r.status}`);
        return await r.json();
      }
      throw new Error("CardTrader: troppe richieste, riprova tra poco");
    };
    const ct = async (path: string) => {
      const j = await get(path), list = Array.isArray(j) ? j : j?.array ?? j?.orders ?? j?.ct0_box_items;
      if (!Array.isArray(list)) throw new Error(`CardTrader ${path.split("?")[0]}: risposta inattesa (nessun elenco)`);
      return list as any[];
    };

    if (body.order != null) {
      const id = Number(body.order); if (!Number.isSafeInteger(id) || id <= 0) return json({ error: "Numero di spedizione non valido." }, 400);
      const o = await get(`/orders/${id}`);
      if (!o || Number(o.id) !== id || o.order_as !== "buyer") return json({ error: "Questa spedizione non è fra i tuoi acquisti." }, 404);
      return json({ ok: true, ship: shipments([o])[0] ?? null, cards: shipCards(o) });
    }

    const boxP = ct("/ct0_box_items"); boxP.catch(() => {});   // in parallelo agli ordini
    const orders: any[] = [];
    for (let page = 1; page <= 20; page++) { const l = await ct(`/orders?order_as=buyer&from=2015-01-01&limit=100&page=${page}&sort=date.desc`); orders.push(...l); if (l.length < 100) break; }
    const box = await boxP;

    return json({ ok: true, at: new Date().toISOString(), ...spese(orders, box), ships: shipments(orders), ...(body.buys === true ? { buys: bought(orders, box) } : {}) });
  } catch (e) {
    return json({ error: String((e as Error)?.message || e) }, 500);
  }
});
