-- Vetrina "Album": link separato per far sfogliare i raccoglitori agli amici (solo lettura, senza prezzi).
-- Applicata il 14/12/2026. Vedi anche guest_stock2 (ora legge solo i link "negozio").
alter table public.share_links add column if not exists mode text not null default 'shop';
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'share_links_mode_chk') then
    alter table public.share_links add constraint share_links_mode_chk check (mode in ('shop', 'album'));
  end if;
end $$;
-- (le funzioni guest_stock2 e guest_albums sono definite in 20261214_vetrina_album_funzioni.sql)
