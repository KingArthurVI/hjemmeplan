-- Applied as migration "hp_vask_varsel_cron": checks every 5 minutes, and only calls the
-- edge function hp-vask-varsel when a wash has been running for 3 hours without a notification.
select cron.schedule('hp-vask-varsel', '*/5 * * * *', $$
  select net.http_post(
    url := 'https://etzycgrhkxttnokomghj.supabase.co/functions/v1/hp-vask-varsel',
    headers := jsonb_build_object('Content-Type','application/json','x-cron-secret',(select value from public.app_secrets where name='CRON_SECRET')),
    body := '{}'::jsonb
  )
  where exists (
    select 1 from public.hp_docs
    where col = 'settings' and id = 'vask'
      and coalesce((data->>'done')::boolean, false) = false
      and coalesce((data->>'sent')::boolean, false) = false
      and (data->>'start')::timestamptz <= now() - interval '3 hours' + interval '1 minute'
  );
$$);
