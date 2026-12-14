// Hjemmeplan: varsel når vasken er ferdig.
// pg_cron (jobben «hp-vask-varsel») kaller denne hvert 5. minutt, men bare når det finnes en vask
// som har stått i minst 3 timer uten varsel. Da får alle telefoner i husholdningen et push-varsel.
// Nøklene ligger i public.app_secrets (samme som treningsappen), og bare service-rollen kan lese dem.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";

const HOURS = 3;

Deno.serve(async (req) => {
  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const { data: sec } = await sb.from("app_secrets").select("name,value");
  const S = Object.fromEntries((sec ?? []).map((r) => [r.name, r.value]));
  if (!S.CRON_SECRET || req.headers.get("x-cron-secret") !== S.CRON_SECRET) {
    return new Response("Ikke tilgang", { status: 401 });
  }
  webpush.setVapidDetails("https://kingarthurvi.github.io/hjemmeplan/", S.VAPID_PUBLIC_KEY, S.VAPID_PRIVATE_KEY);

  const { data: vasker, error } = await sb.from("hp_docs").select("household,data").eq("col", "settings").eq("id", "vask");
  if (error) return Response.json({ error: error.message }, { status: 500 });

  const now = Date.now();
  let sent = 0, removed = 0, households = 0;
  for (const v of vasker ?? []) {
    const d = v.data ?? {};
    const start = Date.parse(d.start);
    if (!start || d.done || d.sent || now - start < HOURS * 3600e3 - 60e3) continue;
    households++;
    // Merk som sendt først, så et nytt kall ikke sender to ganger.
    await sb.from("hp_docs").update({ data: { ...d, sent: true }, updated_at: new Date().toISOString() })
      .eq("household", v.household).eq("col", "settings").eq("id", "vask");
    if (now - start > 24 * 3600e3) continue; // gammel vask som aldri ble tatt ut: ikke varsle
    const { data: subs } = await sb.from("hp_docs").select("id,data").eq("household", v.household)
      .eq("col", "settings").like("id", "push-%");
    const kl = new Intl.DateTimeFormat("nb-NO", { timeZone: "Europe/Oslo", hour: "2-digit", minute: "2-digit" }).format(new Date(start));
    for (const s of subs ?? []) {
      const sub = s.data?.sub;
      if (!sub?.endpoint) continue;
      try {
        await webpush.sendNotification(sub, JSON.stringify({
          title: "Vasken er ferdig",
          body: `Vasken ble satt på kl. ${kl}${d.by ? " av " + d.by : ""}. Husk å henge den opp eller legge den i tørketrommelen.`,
          url: "./#i-dag",
          tag: "vask",
        }), { TTL: 6 * 3600 });
        sent++;
      } catch (e) {
        const code = (e as { statusCode?: number }).statusCode;
        if (code === 404 || code === 410) { // telefonen har slått av varsler eller avinstallert appen
          await sb.from("hp_docs").delete().eq("household", v.household).eq("col", "settings").eq("id", s.id);
          removed++;
        }
      }
    }
  }
  return Response.json({ households, sent, removed });
});
