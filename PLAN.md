# Cortex — Personal AI App Megvalósítási Terv

## Vízió
Saját, 0 Ft-os, bankkártya-mentes, laptop nélkül (24/7) működő proaktív AI-asszisztens iPhone-ra (OOP MVC):
- **Reggeli briefing + proaktív iOS Push értesítések** (VAPID Web Push, $0 Apple Developer díj nélkül)
- **Egységes mobil dashboard:** iCloud naptár + UM Canvas & Maastricht levelek + GitLab `project-1-1` + ING/Revolut/OTP egyenlegek & költések
- **Beépített Gemini AI Chat** akciókkal (kérdezés a saját adataidról, új iCloud esemény/emlékeztető felvétele, `revolut.me` link / QR generálás telefonról!)

---

## Fázis 0 — Diák-előnyök & Infra előkészítés (Folyamatban / Kész)
- [x] Privát GitHub repó létrehozva (`https://github.com/zbogar/cortex`) + 2FA bekapcsolva (recovery kódok mentve a *Passwords and Recovery* Google Doc-ba).
- [~] **GitHub Student Developer Pack** beadva (2026-12-30, `Pending review` — privát repó & 2000 perc/hó Actions már addig is ingyen működik).
- [ ] **Gemini API kulcs** beszerzése (Google AI Studio, ingyenes szint) + **Supabase/Neon** Free Postgres `DATABASE_URL` + **Render** / **Vercel** deploy.

## Fázis 1 — OOP MVC Váz + Valódi iOS Web Push + Reggeli Briefing (KÉSZ ✅)
- [x] **OOP MVC architektúra (`app/`):** `core/` (ConfigLoader, `DatabaseAdapter` Postgres+SQLite, `AuthManager` Bearer `secrets.compare_digest`), `models/`, `services/` (`BaseConnector` + 5 connector osztály, `BriefingService`, `PushService`), `controllers/`, `views/`.
- [x] **Cortex iPhone Dark PWA (`app/views/`):** `manifest.json`, `sw.js`, Cortex PNG ikonok, iOS Home Screen standalone mód ellenőrzés, `localStorage` Bearer token, Render cold-start ébresztő sáv.
- [x] **24/7 Online Cron (GitHub Actions):** `.github/workflows/morning-briefing.yml` + `scripts/run_briefing_job.py` Render `/healthz` cold-start retry-val.
- [x] **Tesztek:** `tests/test_cortex.py` (7/7 zöld).

## Fázis 2 — Interaktív Dashboard Kártyák (Következő)
- [ ] **Ma & Közelgő (iCloud Calendar):** színes naptár-címkék, gyors „+ Új esemény” űrlap.
- [ ] **Egyetem Radar (UM Canvas + `label:Maastricht` + GitLab):** határidők, friss hirdetmények, spamszűrt sulis e-mail kivonat, `project-1-1` issue-k.
- [ ] **Pénzügyek (Enable Banking):** ING (NL) + Revolut + OTP (HU) egyenlegek, heti költések, 1-koppintásos `revolut.me/bogarz` link & QR generáló.

## Fázis 3 — Beépített Gemini AI Chat & Proaktív Figyelők
- [ ] **Chat fül a PWA-ban:** Gemini API function-callinggal (élőben rá tud kérdezni a naptáradra, Canvasra, bankra, levelekre, és jóváhagyásod után új iCloud eseményt is létrehoz).
- [ ] **Proaktív esemény-figyelők (GitHub Actions 30–60 percenként):** csak akkor dob extra push értesítést, ha *tényleg* változás van (pl. új sürgős UM Canvas hirdetmény / jegy, vagy várt bejövő banki utalás megérkezett!).

---

## Következő lépés az új CLI sessionben
```powershell
cd "C:\Users\Windows 11\Documents\Codes\cortex"
agy
```
Első kérés az új sessionben (például): *„Állítsuk be a helyi `.env`-et és indítsuk el a Cortexet `localhost:8000`-en!”* vagy *„Kezdjük el a 2. fázist!”*
