# Personal AI App ("Saját MyCo") – Megvalósítási Terv

## Vízió
Saját, 0 Ft-os, laptop nélkül (24/7) működő proaktív AI-asszisztens iPhone-ra:
- **Reggeli briefing + proaktív iOS Push értesítések** (VAPID Web Push, $0 Apple Developer díj nélkül)
- **Egységes mobil dashboard:** iCloud naptár + UM Canvas & Maastricht levelek + GitLab `project-1-1` + ING/Revolut/OTP egyenlegek & költések
- **Beépített Gemini AI Chat** akciókkal (kérdezés a saját adataidról, új iCloud esemény/emlékeztető felvétele, `revolut.me` link / QR generálás telefonról!)

---

## Fázis 0 — Diák-előnyök & Infra előkészítés (0 Ft)
1. **GitHub Student Developer Pack** aktiválása a `z.bogar@student.maastrichtuniversity.nl` címmel → ingyen **GitHub Pro** (privát repó cron!), ingyen **Azure for Students** ($100 kredit, kártya nélkül) / DigitalOcean / domain.
2. **Gemini API kulcs** beszerzése (Google AI Studio, ingyenes szint).
3. Privát GitHub repó létrehozása + alap `.env` és VAPID kulcspár generálása.

## Fázis 1 — PWA Váz + Valódi iOS Web Push + Reggeli Briefing (MVP)
- **Frontend (PWA):** `manifest.json`, `sw.js` (Service Worker), mobil-első dark UI, „Értesítések bekapcsolása” gomb (iOS Home Screen standalone mód ellenőrzéssel).
- **Backend (FastAPI + SQLite/Supabase/KV):** push subscription mentése + védett belépés (PIN / token cookie) + `/api/briefing` és `/api/push/test`.
- **Connectors (`backend/connectors/`):** meglévő `cli-tools` Python logikák tisztán átemelve (`icloud_cal.py`, `canvas_um.py`, `gitlab_um.py`, `mail_sync.py`, `banking_eb.py`).
- **24/7 Online Cron (GitHub Actions):** reggel 08:30 CET-kor lefuttatja az aggregátort + Gemini Flash összefoglalót, elmenti a napi briefinget és elküldi a natív **iOS Web Push** értesítést!

## Fázis 2 — Interaktív Dashboard Kártyák
- **Ma & Közelgő (iCloud Calendar):** színes naptár-címkék, gyors „+ Új esemény” űrlap.
- **Egyetem Radar (UM Canvas + `label:Maastricht` + GitLab):** határidők, friss hirdetmények, spamszűrt sulis e-mail kivonat, `project-1-1` issue-k.
- **Pénzügyek (Enable Banking):** ING (NL) + Revolut + OTP (HU) egyenlegek, heti költések, 1-koppintásos `revolut.me/bogarz` link & QR generáló.

## Fázis 3 — Beépített Gemini AI Chat & Proaktív Figyelők
- **Chat fül a PWA-ban:** Gemini API function-callinggal (élőben rá tud kérdezni a naptáradra, Canvasra, bankra, levelekre, és jóváhagyásod után új iCloud eseményt is létrehoz).
- **Proaktív esemény-figyelők (GitHub Actions 30–60 percenként):** csak akkor dob extra push értesítést, ha *tényleg* változás van (pl. új sürgős UM Canvas hirdetmény / jegy, vagy várt bejövő banki utalás megérkezett!).

---

## Következő lépés az új CLI sessionben
Nyiss új PowerShellt a projektmappában:
```powershell
cd "C:\Users\Windows 11\personal-ai-app"
agy
```
Első kérés az új sessionben: *„Nézzük át a PLAN.md-t és kezdjük el a Fázis 1 (PWA + iOS Web Push + backend váz) felépítését!”*
