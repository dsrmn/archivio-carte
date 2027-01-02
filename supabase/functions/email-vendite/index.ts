// email-vendite: le email di vendita (Vinted, Cardmarket) diventano vendite in sosta, da confermare nell'app.
//  header x-mail-key + {email: [{id, da, oggetto, data, testo}]}   dal programma Gmail
//  login del proprietario + {action: "programma", nuova?: true}     testo del programma, con la chiave (nuova: cambia la chiave)
// Delle email non si conserva il testo: restano solo i dati della vendita.
import { createClient } from "jsr:@supabase/supabase-js@2";
import { leggi, programma, pulisci } from "./logic.ts";

const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const json = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { ...CORS, "Content-Type": "application/json" } });

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
    const body = await req.json().catch(() => ({}));
    const chiave = req.headers.get("x-mail-key");
    if (chiave) {
      const { data: k, error } = await db.from("sync_keys").select("user_id").eq("name", "mail").eq("key", chiave).maybeSingle();
      if (error) throw error;
      if (!k) return json({ error: "Chiave non valida." }, 401);
      const email = pulisci(body);
      if (!email) return json({ error: "Richiesta non valida." }, 400);
      const rows = email.map((e) => leggi(e)).filter((x) => x !== null).map((x) => ({ ...x, user_id: k.user_id }));
      let nuove = 0;
      if (rows.length) {
        const uniche = [...new Map(rows.map((r) => [r.ext, r])).values()];
        const { data, error: e } = await db.from("vendite_sosta").upsert(uniche, { onConflict: "user_id,ext", ignoreDuplicates: true }).select("id");
        if (e) throw e; nuove = data?.length ?? 0;
      }
      return json({ ok: true, lette: email.length, vendite: rows.length, nuove });
    }
    const jwt = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
    const { data: u } = await db.auth.getUser(jwt);
    const uid = u?.user?.id;
    if (!uid) return json({ error: "Accesso negato." }, 401);
    // solo il proprietario dell'archivio (lo stesso di CardTrader)
    const { data: own } = await db.from("sync_keys").select("user_id").eq("name", "ct").maybeSingle();
    if (own?.user_id !== uid) return json({ error: "Le email si possono collegare solo dall'account del proprietario." }, 403);
    if (body.action !== "programma") return json({ error: "Azione non valida." }, 400);
    if (body.nuova === true) { const { error } = await db.from("sync_keys").delete().eq("name", "mail").eq("user_id", uid); if (error) throw error; }
    const { error: ie } = await db.from("sync_keys").upsert({ name: "mail", user_id: uid }, { onConflict: "name", ignoreDuplicates: true });
    if (ie) throw ie;
    const { data: k, error } = await db.from("sync_keys").select("key").eq("name", "mail").eq("user_id", uid).single();
    if (error) throw error;
    return json({ ok: true, programma: programma(Deno.env.get("SUPABASE_URL") + "/functions/v1/email-vendite", k.key) });
  } catch (e) {
    return json({ error: String((e as Error)?.message || e) }, 500);
  }
});
