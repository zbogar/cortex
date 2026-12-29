# Personal AI App ("Saját MyCo") – Projekt Szabályok

## Cél
Zoli saját, 0 Ft-os, 24/7 online futó, proaktív **iPhone PWA + Python felhős AI asszisztense** — egyben DACS (Data Science & AI, Maastricht University) portfólió-projekt.

## Architektúra & Stack
- **Backend / API & AI:** Python 3.12 (FastAPI + `google-genai` / `google-antigravity` SDK + `pywebpush` VAPID)
- **Ütemezett proaktív futtatás (24/7 laptop nélkül):** GitHub Actions (`cron`, privát repó — GitHub Student Developer Pack / GitHub Pro) +/vagy felhős Python hosting (pl. Render / Railway / Fly.io / Azure for Students / Cloudflare)
- **Frontend (iPhone App élmény, $0 App Store díj nélkül):** PWA (`manifest.json`, `sw.js`, iOS 16.4+ natív Web Push `web.push.apple.com`, mobil-első dark UI)
- **Újrahasznosítható meglévő Python integrációk (referenciaként a `C:\Users\Windows 11\cli-tools\` mappában):**
  - `icloud_calendar_mcp.py` → iCloud CalDAV (`caldav` + `icalendar`, 12 színes naptár, olvasás + eseményfelvétel)
  - `canvas_um_mcp.py` → UM Canvas REST API (kurzusok, határidők, hirdetmények, jegyek, modulok, oldalak)
  - `gitlab_wiki_mcp.py` → UM GitLab REST API (`project-1-1`, wiki, issue-k)
  - `yahoo_mail_mcp.py` → Yahoo/Turbify IMAP (`zozo@bogar.net`)
  - `banking_mcp.py` → Enable Banking PSD2 RS256 JWT (ING NL, Revolut, OTP HU — Read-Only!) + `revolut.me/bogarz` + SEPA/MNB QR
  - Gmail + `label:Maastricht` → Gmail API / OAuth (vagy IMAP App Password)

## Biztonsági & Fejlesztési Szabályok
1. **ZERO secrets a Git repóban:** minden kulcs, `.env`, `.pem`, VAPID private key és OAuth token kizárólag lokális `.env`-ben vagy GitHub Secrets / felhő env vars-ban élhet.
2. **Auth az app elé:** a publikusan elérhető PWA / API végpontokat védeni kell (pl. erős bearer PIN/jelszó + HttpOnly session cookie vagy Cloudflare Access), hogy idegen ne láthassa Zoli naptárát, banki egyenlegeit vagy leveleit!
3. **Bank = Read-Only:** pénzügyi API csak olvasásra + fizetési link/QR generálásra, soha nem automatikus utalásra.
4. **Külső írás csak jóváhagyással:** e-mail/DM küldés vagy törlés előtt mindig jóváhagyás az app UI-ban.
5. **Tiszta, moduláris Python kód:** `backend/connectors/` alatt külön modul minden adatforrásnak, hogy lokálisan, GitHub Actions-ben és a web backendben is ugyanaz a kód fusson.
