// Hjemmeplan: varsel kl. 20 om hva som må tas ut av fryseren til morgendagens middag.
// Appen legger planen i settings/tine ({days: {"2026-12-20": {n: rett, f: "kyllingfilet"}}}).
// pg_cron (jobben «hp-tine-varsel») kaller denne kl. 18 og 19 UTC. Funksjonen sender bare når
// klokka er 20 i Oslo, så den treffer både sommertid og vintertid. settings/tine-sendt hindrer dobbeltvarsel.
// Nøklene ligger i public.app_secrets (samme som treningsappen), og bare service-rollen kan lese dem.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";

const oslo = (d: Date, o: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Oslo", ...o }).format(d);

Deno.serve(async (req) => {
  const sb = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!);
  const { data: sec } = await sb.from("app_secrets").select("name,value");
  const S = Object.fromEntries((sec ?? []).map((r) => [r.name, r.value]));
  if (!S.CRON_SECRET || req.headers.get("x-cron-secret") !== S.CRON_SECRET) {
    return new Response("Ikke tilgang", { status: 401 });
  }
  const now = new Date();
  if (Number(oslo(now, { hour: "2-digit", hourCycle: "h23" })) !== 20) return Response.json({ skipped: "ikke kl. 20 i Oslo" });
  webpush.setVapidDetails("https://kingarthurvi.github.io/hjemmeplan/", S.VAPID_PUBLIC_KEY, S.VAPID_PRIVATE_KEY);

  const tomorrow = oslo(new Date(now.getTime() + 24 * 3600e3), { year: "numeric", month: "2-digit", day: "2-digit" });
  const { data: rows, error } = await sb.from("hp_docs").select("household,data").eq("col", "settings").eq("id", "tine");
  if (error) return Response.json({ error: error.message }, { status: 500 });

  let sent = 0, removed = 0, households = 0;
  for (const row of rows ?? []) {
    const day = row.data?.days?.[tomorrow];
    if (!day?.f) continue;
    const { data: done } = await sb.from("hp_docs").select("data").eq("household", row.household)
      .eq("col", "settings").eq("id", "tine-sendt").maybeSingle();
    if (done?.data?.date === tomorrow) continue;
    // Merk som sendt først, så et nytt kall ikke sender to ganger.
    await sb.from("hp_docs").upsert({ household: row.household, col: "settings", id: "tine-sendt", data: { date: tomorrow }, updated_at: now.toISOString() });
    households++;
    const { data: subs } = await sb.from("hp_docs").select("id,data").eq("household", row.household)
      .eq("col", "settings").like("id", "push-%");
    for (const s of subs ?? []) {
      const sub = s.data?.sub;
      if (!sub?.endpoint) continue;
      try {
        await webpush.sendNotification(sub, JSON.stringify({
          title: `Ta ut ${day.f} av fryseren`,
          body: `I morgen blir det ${day.n ?? "middag"}. Legg det i kjøleskapet i kveld, så er det tint til middag.`,
          url: "./#i-dag",
          tag: "tine",
        }), { TTL: 4 * 3600 });
        sent++;
      } catch (e) {
        const code = (e as { statusCode?: number }).statusCode;
        if (code === 404 || code === 410) { // telefonen har slått av varsler eller avinstallert appen
          await sb.from("hp_docs").delete().eq("household", row.household).eq("col", "settings").eq("id", s.id);
          removed++;
        }
      }
    }
  }
  return Response.json({ tomorrow, households, sent, removed });
});
