# Hjemmeplan

Delt planlegger for husholdningen: middagsplan for måneden (proteinrik), handlelister for uke (ferskvarer) og måned (basis), budsjett og husarbeid.

- Fullskjerm-app (PWA). Legg den til på hjemskjermen.
- Data ligger i Supabase (samme prosjekt som treningsappen), tabellen `hp_docs`, én rad per dokument per husholdning. `hp_members` kobler brukere til en husholdning, og row level security gjør at bare medlemmene ser dataene. Se `supabase/schema.sql`.
- Den første som logger inn lager en husholdning og får en kode på seks tegn. Den andre lager bruker og skriver inn koden.
- Endringer går i sanntid til den andres telefon (Supabase Realtime).

## Oppdatere appen
Endringer gjøres i `src/artifact.html` (samme side som Claude-versjonen). Kjør så `python3 build.py`, som skriver `index.html`.

## Varsler
- `hp-vask-varsel`: når vasken har stått i tre timer.
- `hp-tine-varsel`: kl. 20 kvelden før en middag med kjøtt eller fisk fra fryseren. Appen skriver hva som skal tines i `settings/tine`, og cron-jobben i `supabase/tine_cron.sql` kaller funksjonen.
