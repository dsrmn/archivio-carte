-- Vetrina del nuovo DSR Archive: le carte disponibili si leggono dalla tabella "archivio"
-- (un documento JSON per utente) invece che dalle vecchie tabelle cards/copies.
alter table public.share_links add column if not exists only_sale boolean not null default false;

create or replace function public.guest_stock2(p_token text)
returns table(card_id text, game text, expansion text, name text, rarity text, image_url text, qty bigint, conditions text, languages text, locations text, foil boolean)
language sql stable security definer set search_path = public as $$
  with s as (
    select user_id, show_location, only_sale from share_links where token = p_token and length(p_token) >= 24 limit 1
  ), a as (
    select a.data, s.show_location, s.only_sale from archivio a join s on s.user_id = a.user_id
  ), st as (
    select x->>'id' as id, x->>'name' as name from a, jsonb_array_elements(case when jsonb_typeof(a.data->'storages') = 'array' then a.data->'storages' else '[]'::jsonb end) x
  ), c as (
    select x from a, jsonb_array_elements(case when jsonb_typeof(a.data->'cards') = 'array' then a.data->'cards' else '[]'::jsonb end) x
    where x->>'status' in ('coll', 'sale') and (not a.only_sale or x->>'status' = 'sale')
      and coalesce(x->>'qty', '') ~ '^[0-9]{1,5}$' and (x->>'qty')::int > 0
  )
  select md5(lower(concat_ws('|', c.x->>'game', c.x->>'set', c.x->>'name', c.x->>'rarity', coalesce(c.x->>'foil', 'false')))) as card_id,
         min(c.x->>'game'), min(c.x->>'set'), min(c.x->>'name'), min(c.x->>'rarity'), max(nullif(c.x->>'img', '')),
         sum((c.x->>'qty')::int)::bigint,
         string_agg(distinct c.x->>'cond', ','), string_agg(distinct c.x->>'lang', ','),
         case when bool_or((select show_location from a)) then string_agg(distinct st.name, ', ') end,
         bool_or(coalesce(c.x->>'foil', 'false') = 'true')
  from c left join st on st.id = c.x->'loc'->>'s'
  group by 1
$$;
revoke all on function public.guest_stock2(text) from public;
grant execute on function public.guest_stock2(text) to anon, authenticated, service_role;
