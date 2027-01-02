// Finto supabase-js per i test delle funzioni Supabase con Deno (nessuna rete):
// è valido solo il token di accesso "JWT".
// Tabelle e funzioni SQL finte: il test le mette in globalThis.SB = { tables: { nome: [righe] }, rpc: { nome: (args) => righe } }.
type Row = Record<string, unknown>;
type Fake = { tables: Record<string, Row[]>; rpc: Record<string, (a: Row) => unknown> };
const fake = (): Fake => ((globalThis as any).SB ??= { tables: {}, rpc: {} });

function query(table: string) {
  const conds: [string, string, unknown][] = [];
  let op = "select", head = false, values: Row | null = null, single = false, maybe = false, ups: Row[] = [];
  const rows = () => (fake().tables[table] ??= []);
  const match = (r: Row) => conds.every(([k, o, v]) => o === "eq" ? r[k] === v : o === "in" ? (v as unknown[]).includes(r[k]) : String(r[k]) >= String(v));
  const run = () => {
    if (op === "insert") {
      const r = { id: "r" + (rows().length + 1), created_at: new Date().toISOString(), ...values }; rows().push(r);
      return { data: single ? { id: r.id } : [r], error: null };
    }
    if (op === "upsert") {   // chiave: la prima colonna della riga (es. card_id)
      for (const v of ups) { const k = Object.keys(v)[0], i = rows().findIndex((r) => r[k] === v[k]); if (i >= 0) rows()[i] = { ...v }; else rows().push({ ...v }); }
      return { data: null, error: null };
    }
    const hit = rows().filter(match);
    if (op === "update") { hit.forEach((r) => Object.assign(r, values)); return { data: null, error: null }; }
    if (head) return { data: null, count: hit.length, error: null };
    if (single || maybe) return { data: hit[0] ?? null, error: null };
    return { data: hit, error: null };
  };
  const q: any = {
    select: (_c?: string, o?: { head?: boolean }) => { head = !!o?.head; return q; },
    insert: (v: Row) => { op = "insert"; values = v; return q; },
    update: (v: Row) => { op = "update"; values = v; return q; },
    eq: (k: string, v: unknown) => { conds.push([k, "eq", v]); return q; },
    gte: (k: string, v: unknown) => { conds.push([k, "gte", v]); return q; },
    in: (k: string, v: unknown[]) => { conds.push([k, "in", v]); return q; },
    order: () => q,
    range: () => q,
    upsert: (v: Row[]) => { op = "upsert"; ups = Array.isArray(v) ? v : [v]; return q; },
    single: () => { single = true; return q; },
    maybeSingle: () => { maybe = true; return q; },
    then: (ok: (x: unknown) => unknown, ko?: (e: unknown) => unknown) => Promise.resolve().then(run).then(ok, ko),
  };
  return q;
}

export function createClient(_url: string, _key: string, _opts?: unknown) {
  return {
    auth: {
      getUser: async (jwt: string) => jwt === "JWT"
        ? { data: { user: { id: "u1", email: "test@example.com" } }, error: null }
        : { data: { user: null }, error: { message: "invalid JWT" } },
    },
    from: (t: string) => query(t),
    rpc: async (name: string, args: Row) => {
      const f = fake().rpc[name];
      return f ? { data: f(args), error: null } : { data: null, error: { message: "funzione sconosciuta " + name } };
    },
  };
}
