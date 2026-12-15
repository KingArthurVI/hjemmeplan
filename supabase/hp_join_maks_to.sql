-- Applied as migration "hp_join_maks_to": a household holds at most two people.
-- Once you are both in, nobody else can join, even with the right code.
-- Joining a household you are already in just returns it.
create or replace function public.hp_join(p_code text) returns json
language plpgsql security definer set search_path = public as $$
declare h uuid;
begin
  if auth.uid() is null then raise exception 'not signed in'; end if;
  select id into h from hp_households where code = upper(trim(p_code));
  if h is null then raise exception 'ukjent kode'; end if;
  if not exists (select 1 from hp_members where user_id = auth.uid() and household = h) then
    perform 1 from hp_households where id = h for update; -- two people joining at once can't both get in
    if (select count(*) from hp_members where household = h) >= 2 then raise exception 'husholdningen er full'; end if;
    insert into hp_members(user_id,household) values (auth.uid(),h)
      on conflict (user_id) do update set household = excluded.household, joined_at = now();
  end if;
  return (select json_build_object('id',id,'code',code) from hp_households where id = h);
end $$;
