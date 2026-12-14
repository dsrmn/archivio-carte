-- Funzioni della vetrina "Album" (applicate il 14/12/2026, copiate dal database).
-- guest_albums: solo per i link di tipo "album"; restituisce i raccoglitori e le carte nelle loro tasche,
-- senza prezzi né acquisti. guest_stock2: ora risponde solo ai link di tipo "negozio".

CREATE OR REPLACE FUNCTION public.guest_albums(p_token text)
 RETURNS jsonb
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  with s as (
    select user_id, mode, title, whatsapp, telegram from share_links where token = p_token and length(p_token) >= 24 limit 1
  ), a as (
    select a.data from archivio a join s on s.user_id = a.user_id and s.mode = 'album'
  ), st as (
    select x->>'id' as id, x->>'name' as name, nullif(x->>'game', '') as game,
           least(greatest(coalesce(nullif(x->>'pages', '')::int, 1), 1), 999) as pages,
           least(greatest(coalesce(nullif(x->>'perPage', '')::int, 9), 1), 36) as per_page, o
    from a, jsonb_array_elements(case when jsonb_typeof(a.data->'storages') = 'array' then a.data->'storages' else '[]'::jsonb end) with ordinality t(x, o)
    where x->>'type' = 'binder' and coalesce(x->>'pages', '') ~ '^[0-9]{1,3}$' and coalesce(x->>'perPage', '') ~ '^[0-9]{1,2}$'
  ), c as (
    select x, st.id sid from a, jsonb_array_elements(case when jsonb_typeof(a.data->'cards') = 'array' then a.data->'cards' else '[]'::jsonb end) x
    join st on st.id = x->'loc'->>'s'
    where x->>'status' in ('coll', 'sale')
      and coalesce(x->>'qty', '') ~ '^[0-9]{1,5}$' and (x->>'qty')::int > 0
      and coalesce(x->'loc'->>'p', '') ~ '^[0-9]{1,3}$' and coalesce(x->'loc'->>'sl', '') ~ '^[0-9]{1,2}$'
      and (x->'loc'->>'p')::int between 1 and st.pages and (x->'loc'->>'sl')::int between 1 and st.per_page
  ), p as (
    select sid, (x->'loc'->>'p')::int pg, (x->'loc'->>'sl')::int sl,
           min(x->>'game') game, min(x->>'name') name, min(x->>'set') expansion, min(x->>'rarity') rarity, min(nullif(x->>'code', '')) code,
           max(nullif(x->>'img', '')) img, sum((x->>'qty')::int) qty,
           jsonb_agg(distinct x->>'cond') conds, jsonb_agg(distinct x->>'lang') langs,
           bool_or(coalesce(x->>'foil', 'false') = 'true') foil, bool_or(x->>'edition' = '1st') ed1
    from c
    group by sid, pg, sl, lower(concat_ws('|', x->>'game', x->>'set', x->>'name', x->>'rarity'))
  )
  select case when not exists (select 1 from s) then null
    else jsonb_build_object(
      'mode', (select mode from s), 'title', (select title from s), 'whatsapp', (select whatsapp from s), 'telegram', (select telegram from s),
      'albums', coalesce((select jsonb_agg(jsonb_build_object('id', id, 'name', name, 'game', game, 'pages', pages, 'perPage', per_page) order by o) from st), '[]'::jsonb),
      'pockets', coalesce((select jsonb_agg(jsonb_build_object('s', sid, 'p', pg, 'sl', sl, 'game', game, 'name', name, 'set', expansion, 'rarity', rarity, 'code', code, 'img', img, 'qty', qty, 'conds', conds, 'langs', langs, 'foil', foil, 'ed1', ed1)) from p), '[]'::jsonb))
  end
$function$;
revoke all on function public.guest_albums(text) from public;
grant execute on function public.guest_albums(text) to anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.guest_stock2(p_token text)
 RETURNS TABLE(card_id text, game text, expansion text, name text, rarity text, image_url text, qty bigint, conditions text, languages text, locations text, foil boolean)
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  with s as (
    select user_id, show_location, only_sale from share_links where token = p_token and length(p_token) >= 24 and mode = 'shop' limit 1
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
$function$;
revoke all on function public.guest_stock2(text) from public;
grant execute on function public.guest_stock2(text) to anon, authenticated, service_role;
