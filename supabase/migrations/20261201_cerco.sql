-- lista Cerco: carte che vuoi comprare
create table if not exists public.wants (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null default auth.uid() references auth.users(id) on delete cascade,
  game          text,
  name          text not null,
  expansion     text,
  language      text,
  min_condition text,
  max_price     numeric(10,2) check (max_price is null or max_price >= 0),
  qty           integer not null default 1 check (qty > 0),
  notes         text,
  created_at    timestamptz not null default now()
);
alter table public.wants enable row level security;
drop policy if exists wants_own on public.wants;
create policy wants_own on public.wants for all to authenticated using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
create index if not exists wants_user_id_idx on public.wants (user_id);
