-- Salvataggio leggero del nuovo DSR Archive (DA APPLICARE SOLO DOPO CONFERMA).
-- L'app invia solo le voci cambiate invece di tutto il documento (circa 1,6 MB ogni volta).
-- Gira con i permessi di chi chiama (security invoker): valgono le stesse regole RLS della tabella "archivio",
-- quindi ognuno può modificare solo il proprio archivio. Se la funzione non c'è, l'app salva come prima.
-- p_patch: {"cards": {"up": [voci nuove o cambiate, intere], "del": [id eliminati], "n": totale atteso}, …, "settings": {…}}
create or replace function public.archivio_patch(p_version bigint, p_patch jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = ''
as $$
declare
  d jsonb; k text; part jsonb; arr jsonb; uid uuid := auth.uid();
begin
  if uid is null or p_version is null or jsonb_typeof(p_patch) is distinct from 'object' then
    return jsonb_build_object('ok', false, 'why', 'richiesta');
  end if;
  select a.data into d from public.archivio a where a.user_id = uid and a.version = p_version for update;
  if not found or jsonb_typeof(d) is distinct from 'object' then
    return jsonb_build_object('ok', false, 'why', 'versione');
  end if;
  foreach k in array array['cards', 'storages', 'sales', 'expenses', 'lots', 'orders'] loop
    part := p_patch -> k;
    continue when part is null;
    with old as (
      select x.v, x.o, x.v ->> 'id' as id
      from jsonb_array_elements(case when jsonb_typeof(d -> k) = 'array' then d -> k else '[]'::jsonb end) with ordinality x(v, o)
    ), up as (
      select x.v, x.o, x.v ->> 'id' as id
      from jsonb_array_elements(coalesce(part -> 'up', '[]'::jsonb)) with ordinality x(v, o)
    ), del as (
      select t.id from jsonb_array_elements_text(coalesce(part -> 'del', '[]'::jsonb)) t(id)
    ), tutti as (
      select coalesce(up.v, old.v) as v, 0 as g, old.o
      from old left join up on up.id = old.id
      where not exists (select 1 from del where del.id = old.id)
      union all
      select up.v, 1, up.o from up where not exists (select 1 from old where old.id = up.id)
    )
    select coalesce(jsonb_agg(tutti.v order by tutti.g, tutti.o), '[]'::jsonb) into arr from tutti;
    -- controllo: se il numero di voci non torna non salvo niente, l'app invia il documento intero
    if (part ->> 'n') is not null and jsonb_array_length(arr) <> (part ->> 'n')::int then
      return jsonb_build_object('ok', false, 'why', 'conteggio ' || k);
    end if;
    d := jsonb_set(d, array[k], arr, true);
  end loop;
  if jsonb_typeof(p_patch -> 'settings') = 'object' then
    d := jsonb_set(d, '{settings}', p_patch -> 'settings', true);
  end if;
  update public.archivio a set data = d, version = p_version + 1, updated_at = now()
    where a.user_id = uid and a.version = p_version;
  if not found then return jsonb_build_object('ok', false, 'why', 'permesso'); end if;
  return jsonb_build_object('ok', true, 'version', p_version + 1);
end
$$;
revoke all on function public.archivio_patch(bigint, jsonb) from public, anon;
grant execute on function public.archivio_patch(bigint, jsonb) to authenticated;
