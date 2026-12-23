// Finto supabase-js per i test delle funzioni Supabase con Deno (nessuna rete):
// è valido solo il token di accesso "JWT".
export function createClient(_url: string, _key: string, _opts?: unknown) {
  return {
    auth: {
      getUser: async (jwt: string) => jwt === "JWT"
        ? { data: { user: { id: "u1", email: "test@example.com" } }, error: null }
        : { data: { user: null }, error: { message: "invalid JWT" } },
    },
  };
}
