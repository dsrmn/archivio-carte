-- Vendite in sosta: quelle che arrivano da fuori (CardTrader, email di Vinted e Cardmarket) aspettano qui la conferma nell'app.
-- Le scrive solo il server (service role); il proprietario le legge e ne cambia lo stato. Non toccano l'archivio finché non vengono confermate.
create table if not exists public.vendite_sosta (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users(id) on delete cascade,
  sito        text not null,                       -- CardTrader | Cardmarket | Vinted
  ext         text not null,                       -- codice dell'ordine: la stessa vendita non entra due volte
  data        date not null,
  dati        jsonb not null default '{}'::jsonb,  -- {codice, acquirente, stato, tracking, spedito, spedizione, commissione, voci:[…]}
  stato       text not null default 'attesa' check (stato in ('attesa', 'confermata', 'scartata', 'annullata')),
  created_at  timestamptz not null default now(),
  gestita_at  timestamptz,
  unique (user_id, ext)
);
alter table public.vendite_sosta enable row level security;
drop policy if exists vendite_sosta_read on public.vendite_sosta;
create policy vendite_sosta_read on public.vendite_sosta for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists vendite_sosta_upd on public.vendite_sosta;
create policy vendite_sosta_upd on public.vendite_sosta for update to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
revoke all on public.vendite_sosta from anon, authenticated;
grant select on public.vendite_sosta to authenticated;
grant update (stato, gestita_at) on public.vendite_sosta to authenticated;
grant all on public.vendite_sosta to service_role;
