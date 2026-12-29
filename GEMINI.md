# Cortex — Personal AI App (Projekt Szabályok & Állapot)

## Cél
Zoli saját, 0 Ft-os, bankkártya-mentes, 24/7 online futó, proaktív **iPhone PWA + Python felhős AI asszisztense (Cortex)** — egyben DACS (Data Science & AI, Maastricht University) portfólió-projekt.

## Jelenlegi Állapot (2026-12-30)
- **GitHub repó (privát):** `https://github.com/zbogar/cortex` (`main` branch)
- **Helyi projektmappa:** `C:\Users\Windows 11\Documents\Codes\cortex`
- **GitHub Student Developer Pack (Pro):** 2026-12-30-án beadva, jelenleg `Pending review` (a privát repó + havi 2000 perc GitHub Actions már az ingyenes fiókkal is működik).
- **1. Fázis (MVP) — KÉSZ (7/7 teszt zöld):**
  - Teljes **OOP MVC** architektúra (`app/core/`, `app/models/`, `app/services/`, `app/controllers/`, `app/views/`), belépési pont: `uvicorn app.main:app`.
  - **Dual DB (`app/core/database.py`):** `DatabaseAdapter(ABC)` → `PostgresAdapter` (`DATABASE_URL` Supabase/Neon Free-hez) + automatikus lokális `SqliteAdapter` (`data/cortex.db`) fallback.
  - **Biztonság (`app/core/security.py`):** `AuthManager` — `Authorization: Bearer <API_TOKEN>` ellenőrzés `secrets.compare_digest`-tel + opcionális HttpOnly cookie + rate-limit + `CRON_SECRET`.
  - **5 öröklődő OOP connector (`app/services/connectors/`):** `BaseConnector(ABC)` → `ICloudCalendarConnector`, `CanvasUMConnector`, `GitLabUMConnector`, `MailSyncConnector`, `EnableBankingConnector` (szigorúan Read-Only!).
  - **iPhone Dark PWA (`app/views/`):** Cortex logó/ikonok, iOS Főképernyő standalone ellenőrzés, `localStorage` Bearer token, Render Free cold-start ébresztő banner, VAPID Web Push + Teszt Push.
  - **24/7 Cron (`.github/workflows/morning-briefing.yml` + `scripts/run_briefing_job.py`):** 08:30 CET, Render `/healthz` cold-start ébresztéssel és retry-val.
  - **Deploy blueprint:** `render.yaml` + `HOSTING_ARCHITECTURE.md`.
- **Következő lépések:**
  1. Lokális `.env` elkészítése (`scripts/generate_vapid.py`) + élő kipróbálás (`uvicorn app.main:app --reload --port 8000`).
  2. 0 Ft-os cloud deploy (Supabase/Neon `DATABASE_URL` + Render Free backend + Vercel/Cloudflare Pages `app/views/` + GitHub Secrets).
  3. **2. Fázis:** Interaktív dashboard kártyák (színes iCloud naptár + új esemény, UM Canvas/GitLab/Maastricht mail radar, Enable Banking egyenlegek + 1-koppintásos `revolut.me/bogarz` QR).

## Architektúra & Stack
- **Backend / API & AI (OOP MVC):** Python 3.12 (`app/main.py` — FastAPI + `google-genai` + `pywebpush` VAPID + `psycopg` 3 / SQLite)
- **Hosting (0 Ft, kártyamentes — részletek: `HOSTING_ARCHITECTURE.md`):**
  - PWA Views (`app/views/`): Vercel / Netlify / Cloudflare Pages (HTTPS + CDN)
  - API (`app/main.py`): Render Free Web Service (`render.yaml`)
  - Adatbázis: Supabase Free vagy Neon Free Postgres (`DATABASE_URL`)
  - Ütemezett futtatás: GitHub Actions (`cron`, privát repó)
- **Helyi referencia integrációk (`C:\Users\Windows 11\cli-tools\`):**
  - `icloud_calendar_mcp.py`, `canvas_um_mcp.py`, `gitlab_wiki_mcp.py`, `yahoo_mail_mcp.py`, `banking_mcp.py` (lokális fejlesztéshez opcionálisan `CLI_TOOLS_DIR` env var-ral használhatók).

## Biztonsági & Fejlesztési Szabályok
1. **ZERO secrets a Git repóban:** minden kulcs, `.env`, `.pem`, VAPID private key és OAuth token kizárólag lokális `.env`-ben vagy GitHub Secrets / felhő env vars-ban élhet.
2. **Auth az app elé:** minden védett végpont `Authorization: Bearer <API_TOKEN>` (`secrets.compare_digest`) vagy aláírt `HttpOnly` cookie mögött van.
3. **Bank = Read-Only:** pénzügyi API csak olvasásra + fizetési link/QR generálásra, soha nem automatikus utalásra.
4. **Külső írás csak jóváhagyással:** e-mail/DM/naptár írás vagy törlés előtt mindig jóváhagyás az app UI-ban.
5. **Tiszta OOP MVC kód:** új funkciók mindig a megfelelő rétegbe kerüljenek (`app/models/`, `app/services/`, `app/controllers/`, `app/views/`).
