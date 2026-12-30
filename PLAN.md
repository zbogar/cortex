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

## Phase 3 — Built-in Gemini AI Chat & Proactive Monitors
- [ ] **AI Chat Tab:** Gemini function calling over live calendar, Canvas, banking, and email data, with explicit user confirmation before any write action (e.g., creating an iCloud event).
- [ ] **Proactive Change Monitors (GitHub Actions every 30–60 min):** send targeted push notifications only when a meaningful change occurs (e.g., urgent UM Canvas announcement/grade or expected incoming bank transfer).

## Phase 4 — UI / Design System Overhaul
- [ ] Redesign frontend styling / component library once design plugins and visual direction are finalized.
