-- Spese di gestione (spedizioni, materiali, album…): fanno parte dei "costi di gestione" insieme alle commissioni.
create table if not exists public.expenses (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null default auth.uid() references auth.users(id) on delete cascade,
  date        date not null default current_date,
  amount      numeric(10,2) not null check (amount >= 0),
  category    text,
  description text,
  created_at  timestamptz not null default now()
);
alter table public.expenses enable row level security;
drop policy if exists expenses_own on public.expenses;
create policy expenses_own on public.expenses for all to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create index if not exists expenses_user_id_idx on public.expenses (user_id);
