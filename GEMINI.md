# Cortex — Personal AI App (Project Rules & Status)

## Goal
Zoli's zero-cost, credit-card-free, 24/7 proactive **iPhone PWA + Python Cloud AI Assistant (Cortex)** — also designed as a **DACS (Data Science & Artificial Intelligence, Maastricht University)** portfolio project.

## Current Status (2026-12-30)
- **GitHub Repository (private):** `https://github.com/zbogar/cortex` (`main` branch)
- **Local Workspace:** `C:\Users\Windows 11\Documents\Codes\cortex`
- **GitHub Student Developer Pack (Pro):** Submitted 2026-12-30, currently `Pending review` (private repo + 2,000 Actions minutes/month already work on the free tier).
- **Phase 1 (MVP) — DONE (7/7 tests passing, running locally with live connectors):**
  - Clean **OOP MVC** architecture (`app/core/`, `app/models/`, `app/services/`, `app/controllers/`, `app/views/`), entry point: `uvicorn app.main:app`.
  - **Dual DB (`app/core/database.py`):** `DatabaseAdapter(ABC)` -> `PostgresAdapter` (`DATABASE_URL` for Supabase/Neon Free) + automatic local `SqliteAdapter` (`data/cortex.db`) fallback.
  - **Security (`app/core/security.py`):** `AuthManager` — `Authorization: Bearer <API_TOKEN>` verified via `secrets.compare_digest` + optional `HttpOnly` cookie + rate limiting + `CRON_SECRET`.
  - **5 OOP Connectors (`app/services/connectors/`):** `BaseConnector(ABC)` -> `ICloudCalendarConnector`, `CanvasUMConnector`, `GitLabUMConnector`, `MailSyncConnector`, `EnableBankingConnector` (strictly Read-Only).
  - **iPhone PWA (`app/views/`):** Cortex icons, iOS Home Screen standalone detection, `localStorage` Bearer token auth, Render Free cold-start banner, VAPID Web Push + Test Push.
  - **24/7 Cron (`.github/workflows/morning-briefing.yml` + `scripts/run_briefing_job.py`):** 08:30 CET with Render `/healthz` cold-start wakeup and retries.
  - **Full English Codebase & Docs:** All UI text, briefings, Gemini prompts, API errors, push messages, tests, and Markdown docs are written in English for DACS portfolio presentation.
  - **Local Setup Done:** `.venv` installed, `.env` generated with VAPID/API secrets and `CLI_TOOLS_DIR=C:\Users\Windows 11\cli-tools` (5/6 live connectors active).
- **Phase 2 (Interactive Dashboard) — DONE (9/9 tests passing):**
  - `DashboardService` (`app/services/dashboard_service.py`) + `DashboardController` (`app/controllers/dashboard_controller.py`, `/api/dashboard/*`) + `app/models/dashboard.py`.
  - Color-coded iCloud Calendar + filter pills + approval-gated "+ New Event" (`confirmed=true` enforced in backend & UI).
  - University Radar (UM Canvas deadlines & announcements, UM GitLab open issues, unread Maastricht/Gmail/Yahoo mail).
  - Read-Only Finances (ING / Revolut / OTP balances, 7-day spending totals, recent transactions, 1-tap `revolut.me/bogarz` & SEPA QR generator).
- **Phase 3 (Gemini AI Chat & Proactive Monitors) — DONE (11/11 tests passing):**
  - `ChatService` (`app/services/chat_service.py`) + `MonitorService` (`app/services/monitor_service.py`) + `ChatController` (`app/controllers/chat_controller.py`, `/api/chat/*`, `/api/monitors/*`, `/api/cron/monitor`) + `app/models/chat.py`.
  - Gemini function calling over live connectors + strict server-side approval queue (`propose_calendar_event` -> Approve/Reject UI) + offline intent fallback when `GEMINI_API_KEY` is unset.
  - Proactive hourly change monitor (`.github/workflows/proactive-monitors.yml` + `scripts/run_monitor_job.py`): silent baseline on first run, pushes ONLY on new Canvas announcements/deadlines, GitLab issues, or incoming bank credits.
- **Phase 4 (Anti-Slop UI Overhaul) — DONE:**
  - Installed `anti-slop-ajonai` global skill (`C:\Users\Windows 11\.agents\skills\anti-slop-ajonai`) and redesigned `app/views/` (warm-obsidian graphite + signal amber instrument aesthetic, live mono telemetry strip, custom SVG nav icons, tabular numerals, URL-hash tabs, full focus/active/reduced-motion states, 0 errors & 0 warnings in `check.mjs`).
- **Cloud Deployment — LIVE (`https://cortex-jscn.onrender.com`):**
  - Neon Free Postgres (`DATABASE_URL`), Render Free Web Service (`Auto-Deploy: On Commit`), `gemini-2.5-flash`, VAPID Web Push, 5/6 live connectors, and GitHub Actions 24/7 cron (`APP_BASE_URL` + `CRON_SECRET`).

## Architecture & Stack
- **Backend / API & AI (OOP MVC):** Python 3.12 (`app/main.py` — FastAPI + `google-genai` + `pywebpush` VAPID + `psycopg` 3 / SQLite)
- **Hosting (€0, credit-card-free — see `HOSTING_ARCHITECTURE.md`):**
  - PWA Views (`app/views/`): Vercel / Netlify / Cloudflare Pages (HTTPS + CDN)
  - API (`app/main.py`): Render Free Web Service (`render.yaml`)
  - Database: Supabase Free or Neon Free Postgres (`DATABASE_URL`)
  - Scheduled jobs: GitHub Actions (`cron`, private repo)
- **Local reference integrations (`C:\Users\Windows 11\cli-tools\`):**
  - `icloud_calendar_mcp.py`, `canvas_um_mcp.py`, `gitlab_wiki_mcp.py`, `yahoo_mail_mcp.py`, `banking_mcp.py` (optionally linked locally via `CLI_TOOLS_DIR` env var).

## Security & Development Rules
1. **100% English Portfolio Standard:** All application code, UI text, morning briefings, Gemini prompts, push notifications, API error messages, tests, comments, and repository documentation MUST be written in clean English.
2. **Defer Visual / CSS Redesign:** Keep current CSS functional and minimal; focus on backend/frontend functionality until Zoli explicitly starts the UI/CSS redesign phase.
3. **ZERO secrets in Git:** Every key, `.env`, `.pem`, VAPID private key, and OAuth/bank session token must live exclusively in local `.env`, cloud env vars, or GitHub Secrets.
4. **Auth on all protected routes:** Every protected endpoint sits behind `Authorization: Bearer <API_TOKEN>` (`secrets.compare_digest`) or signed `HttpOnly` cookie.
5. **Banking = Read-Only:** Financial APIs are strictly for reading balances/transactions and generating payment links/QR codes — never automated transfers.
6. **Approval-gated external writes:** Always require explicit confirmation in the UI before writing/deleting emails, DMs, or calendar events.
7. **Clean OOP MVC separation:** Always place new features in the appropriate layer (`app/models/`, `app/services/`, `app/controllers/`, `app/views/`).
