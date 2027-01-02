// ct-archivio: CardTrader ↔ nuovo DSR Archive (documento JSON nella tabella "archivio").
//  {action: "collega"}  collega le inserzioni CardTrader alle carte con la stessa stampa, condizione e lingua
//  {action: "vendite"}  mette in sosta (tabella vendite_sosta) gli ordini CardTrader pagati: diventano vendite solo quando la persona li conferma nell'app. Aggiorna la spedizione di quelli già confermati
//  {dry: true}          anteprima: non scrive niente
// Accesso: login dell'utente (Authorization) oppure header x-run-key (chiave "ct" in sync_keys, per l'avvio programmato).
// Segreto: CARDTRADER_TOKEN. Scrive con controllo di versione: se l'app ha salvato nel frattempo, rilegge e riprova.
import { createClient } from "jsr:@supabase/supabase-js@2";
import { linkProducts, toPending, updateOrders } from "./logic.ts";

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
    const body = await req.json().catch(() => ({}));
    const action = body.action === "collega" ? "collega" : body.action === "vendite" ? "vendite" : "";
    if (!action) return json({ error: "Azione non valida (collega o vendite)." }, 400);
    const dry = body.dry === true;

    let userId = "", since = Date.now() - 45 * 864e5;
    const runKey = req.headers.get("x-run-key");
    const { data: k } = await db.from("sync_keys").select("user_id,key,since").eq("name", "ct").maybeSingle();
    if (runKey) { if (k && k.key === runKey) userId = k.user_id; }
    else { const jwt = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, ""); const { data } = await db.auth.getUser(jwt); userId = data?.user?.id ?? ""; }
    if (!userId) return json({ error: "Accesso negato." }, 401);
    // il token CardTrader è del proprietario: gli altri account non possono usarlo
    if (!k || k.user_id !== userId) return json({ error: "CardTrader è collegato solo all'account del proprietario: questo account non può usarlo." }, 403);
    if (k?.since && k.user_id === userId) since = Math.max(since, new Date(k.since).getTime());

    const ct = async (path: string) => {
      for (let i = 0; i < 5; i++) {
        const r = await fetch(API + path, { headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(140_000) });
        if (r.status === 429) { await sleep(1500 * (i + 1)); continue; }
        if (!r.ok) throw new Error(`CardTrader ${path.split("?")[0]}: ${r.status}`);
        const j = await r.json(), list = Array.isArray(j) ? j : j?.array ?? j?.orders ?? j?.products;
        // una risposta senza elenco (es. un messaggio di errore con stato 200) non deve finire nei conti come "nessun ordine"
        if (!Array.isArray(list)) throw new Error(`CardTrader ${path.split("?")[0]}: risposta inattesa (nessun elenco)`);
        return list;
      }
      throw new Error("CardTrader: troppe richieste, riprova tra poco");
    };
    let source: any[] = [];
    if (action === "collega") source = await ct("/products/export");
    else {
      const from = new Date(since - 2 * 864e5).toISOString().slice(0, 10);
      for (let page = 1; page <= 20; page++) { const list: any[] = await ct(`/orders?order_as=seller&from=${from}&limit=100&page=${page}&sort=date.desc`); source.push(...list); if (list.length < 100) break; }
    }

    let added = 0;
    for (let attempt = 0; attempt < 4; attempt++) {
      const { data: row, error } = await db.from("archivio").select("version,data").eq("user_id", userId).maybeSingle();
      if (error) throw error;
      if (!row) return json({ error: "Il nuovo archivio nel cloud non esiste ancora: accedi una volta dall'app." }, 404);
      const data = structuredClone(row.data ?? {});
      if (action === "vendite" && !attempt) {
        const { rows, cancelled } = toPending(data, source, since);
        if (dry) added = rows.length;
        else {
          // ext già presente (in attesa, confermata o scartata): resta com'è
          if (rows.length) { const { data: ins, error: e } = await db.from("vendite_sosta").upsert(rows.map((r) => ({ ...r, user_id: userId, sito: "CardTrader" })), { onConflict: "user_id,ext", ignoreDuplicates: true }).select("id"); if (e) throw e; added = ins?.length ?? 0; }
          if (cancelled.length) { const { error: e } = await db.from("vendite_sosta").update({ stato: "annullata", gestita_at: new Date().toISOString() }).eq("user_id", userId).eq("sito", "CardTrader").eq("stato", "attesa").in("ext", cancelled); if (e) throw e; }
        }
      }
      const rep = action === "collega" ? linkProducts(data, source, !dry) : updateOrders(data, source, since, !dry);
      if (dry || !rep.changes) return json({ ok: true, dry, added, ...rep });
      const { data: upd, error: ue } = await db.from("archivio").update({ data, version: Number(row.version) + 1, updated_at: new Date().toISOString() }).eq("user_id", userId).eq("version", row.version).select("version");
      if (ue) throw ue;
      if (upd && upd.length) {
        await db.from("ct_runs").insert({ user_id: userId, info: { kind: "archivio-" + action, changes: rep.changes, summary: rep.summary } });
        return json({ ok: true, dry: false, version: upd[0].version, added, ...rep });
      }
      await sleep(400 * (attempt + 1));   // l'app ha salvato nel frattempo: rileggi e riprova
    }
    return json({ error: "L'archivio è stato modificato più volte durante l'operazione: riprova." }, 409);
  } catch (e) {
    return json({ error: String((e as Error)?.message || e) }, 500);
  }
});

