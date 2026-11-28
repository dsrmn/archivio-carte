-- Revisione 28/11/2026: sicurezza e velocità. Non tocca i dati.
-- 1) la funzione interna che attiva RLS sulle tabelle nuove non deve essere chiamabile dal sito
revoke execute on function public.rls_auto_enable() from public, anon, authenticated;

-- 2) regole di accesso: stesso significato, ma auth.uid() calcolato una volta per richiesta invece che per ogni riga
alter policy cards_own on public.cards using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy lots_own on public.lots using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy copies_own on public.copies using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy orders_own on public.orders using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy settings_own on public.settings using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy share_links_own on public.share_links using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy vetrina_requests_read on public.vetrina_requests using (user_id = (select auth.uid()));
alter policy vetrina_requests_upd on public.vetrina_requests using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy vetrina_requests_del on public.vetrina_requests using (user_id = (select auth.uid()));
alter policy card_proposals_own on public.card_proposals using (user_id = (select auth.uid()));
alter policy card_proposals_del on public.card_proposals using (user_id = (select auth.uid()));
alter policy ct_runs_own on public.ct_runs using (user_id = (select auth.uid()));
alter policy "leggi i propri dati" on public.archivio using (user_id = (select auth.uid()));
alter policy "inserisci i propri dati" on public.archivio with check (user_id = (select auth.uid()));
alter policy "aggiorna i propri dati" on public.archivio using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
alter policy "elimina i propri dati" on public.archivio using (user_id = (select auth.uid()));

-- 3) indici sulle colonne usate dalle regole di accesso
create index if not exists copies_user_id_idx on public.copies (user_id);
create index if not exists lots_user_id_idx on public.lots (user_id);
create index if not exists orders_user_id_idx on public.orders (user_id);
create index if not exists share_links_user_id_idx on public.share_links (user_id);
create index if not exists ct_runs_user_id_idx on public.ct_runs (user_id);
