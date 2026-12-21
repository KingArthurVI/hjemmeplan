-- Applied as migration "hp_tine_varsel_cron": calls the edge function hp-tine-varsel at 18:00 and 19:00 UTC.
-- The function only sends when it is 20:00 in Oslo (19 UTC in winter, 18 UTC in summer),
-- and only to households that have something to take out of the freezer for tomorrow's dinner.
select cron.schedule('hp-tine-varsel', '0 18,19 * * *', $$
  select net.http_post(
    url := 'https://etzycgrhkxttnokomghj.supabase.co/functions/v1/hp-tine-varsel',
    headers := jsonb_build_object('Content-Type','application/json','x-cron-secret',(select value from public.app_secrets where name='CRON_SECRET')),
    body := '{}'::jsonb
  )
  where exists (select 1 from public.hp_docs where col = 'settings' and id = 'tine');
$$);
