# Cortex — Personal AI Assistant Roadmap

## Vision
A zero-cost, credit-card-free, 24/7 proactive personal AI assistant for iPhone built with a clean **OOP MVC** architecture:
- **Morning Briefing + Proactive iOS Push Notifications** (VAPID Web Push — $0 Apple Developer fee)
- **Unified Mobile Dashboard:** iCloud Calendar + UM Canvas & Maastricht emails + UM GitLab `project-1-1` + ING / Revolut / OTP balances & spending
- **Built-in Gemini AI Chat** with approval-gated actions (query live personal data, create iCloud calendar events/reminders, generate `revolut.me` links & QR codes from mobile)

---

## Phase 0 — Student Perks & Cloud Infrastructure (In Progress)
- [x] Private GitHub repository created (`https://github.com/zbogar/cortex`) + 2FA enabled.
- [~] **GitHub Student Developer Pack** submitted (2026-12-30, `Pending review` — private repo & 2,000 Actions minutes/month already work on the free tier).
- [ ] Configure **Gemini API key** (Google AI Studio free tier), **Supabase/Neon** Free Postgres `DATABASE_URL`, and **Render** / **Vercel** cloud deployment.

## Phase 1 — OOP MVC Core + Native iOS Web Push + Morning Briefing (DONE)
- [x] **OOP MVC architecture (`app/`):** `core/` (`ConfigLoader`, `DatabaseAdapter` Postgres+SQLite, `AuthManager` Bearer `secrets.compare_digest`), `models/`, `services/` (`BaseConnector` + 5 concrete connectors, `BriefingService`, `PushService`), `controllers/`, `views/`.
- [x] **Cortex iPhone PWA (`app/views/`):** `manifest.json`, `sw.js`, Cortex PNG icons, iOS Home Screen standalone detection, `localStorage` Bearer token auth, Render cold-start wakeup banner.
- [x] **24/7 Scheduled Cron (GitHub Actions):** `.github/workflows/morning-briefing.yml` + `scripts/run_briefing_job.py` with Render `/healthz` cold-start wakeup and retries.
- [x] **Full English Portfolio Localization:** All UI copy, API responses, Gemini prompts, push notifications, tests, and documentation in English.
- [x] **Automated Tests:** `tests/test_cortex.py` (7/7 passing).

## Phase 2 — Interactive Dashboard Cards (DONE)
- [x] **Today & Upcoming (iCloud Calendar):** color-coded calendar tags, filter pills, approval-gated "+ New Event" creation form (`confirmed=true` enforced).
- [x] **University Radar (UM Canvas + `label:Maastricht` + GitLab):** upcoming deadlines, fresh announcements, unread email digest, `project-1-1` open issues.
- [x] **Finances (Enable Banking — Read-Only):** ING (NL) + Revolut + OTP (HU) balances, 7-day spending totals & recent transactions, 1-tap `revolut.me/bogarz` payment link & QR code generator (+ SEPA QR support).

## Phase 3 — Built-in Gemini AI Chat & Proactive Monitors (DONE)
- [x] **AI Chat Tab:** Gemini function calling (`ChatService` + `ChatController`) over live iCloud Calendar, UM Canvas, GitLab, Mail, and Read-Only Banking, with server-side approval queue (`propose_calendar_event` -> Approve/Reject UI) and offline intent fallback.
- [x] **Proactive Change Monitors (`.github/workflows/proactive-monitors.yml` + `scripts/run_monitor_job.py`):** baseline-first change detection across UM Canvas announcements/deadlines, GitLab issues, and incoming bank transfers — pushes ONLY when a real change occurs.

## Phase 4 — UI / Design System Overhaul (DONE)
- [x] Redesigned Cortex PWA (`app/views/`) using the `anti-slop-ajonai` Decision Sheet: warm-obsidian & matte-graphite instrument palette (`#111110` / `#1A1917` / `#E28743` amber signal), tonal elevation with zero glass/shadow contradictions, live mono telemetry strip signature, custom SVG navigation icons, URL-hash tab state, tabular financial numerals, and complete `:focus-visible` / `:active` / `::selection` / `prefers-reduced-motion` interaction states verified with `check.mjs`.
