# Cortex — Personal AI Assistant (OOP MVC + iPhone PWA)

[![CI — Tests & Coverage](https://github.com/zbogar/cortex/actions/workflows/ci.yml/badge.svg)](https://github.com/zbogar/cortex/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-OOP%20MVC-009688?logo=fastapi&logoColor=white)
![Coverage 91%](https://img.shields.io/badge/Coverage-91%25-3cc28a)
![Ruff](https://img.shields.io/badge/Lint-Ruff-4c8df6)
![Hosting €0/mo](https://img.shields.io/badge/Cloud%20Hosting-%E2%82%AC0%2Fmo-0d1016)

A zero-cost, credit-card-free, 24/7 proactive **iPhone PWA + Python FastAPI** personal AI assistant — designed and built as a **BSc Data Science & Artificial Intelligence (DACS, Maastricht University)** portfolio project.

Cortex aggregates iCloud CalDAV calendars, Maastricht University Canvas deadlines & announcements, UM GitLab open issues, read-only email headers (Maastricht/Gmail/Yahoo), and strictly read-only PSD2 banking balances into daily Gemini AI briefings, an interactive mobile dashboard, an approval-gated conversational assistant, and hourly background change alerts delivered via native iOS Web Push (VAPID).

## Mobile PWA Preview

> **Interactive Read-Only Demo Mode:** Open the live app and tap **Try Interactive Demo (Read-Only)** on the login screen to explore every tab (Morning Briefing, Interactive Radar, Payment QR Generator, AI Chat & Approval Gate) using isolated, sanitized portfolio data — zero personal accounts, live DB rows, or API keys are ever touched.

| Morning Briefing & Telemetry | Interactive Radar (Cal + Uni + Bank) | Gemini AI Chat & Approval Gate |
| :---: | :---: | :---: |
| ![Cortex Morning Briefing](docs/screenshots/briefing.png) | ![Cortex Interactive Radar](docs/screenshots/radar.png) | ![Cortex AI Chat & Approval Gate](docs/screenshots/chat.png) |

*(Screenshots rendered with sanitized demo data; zero personal credentials or live financial records are stored in this repository.)*

## OOP MVC Architecture

```text
app/
├── main.py                      # CortexApplication (ASGI entry point: uvicorn app.main:app) + security headers
├── core/
│   ├── config.py                # ConfigLoader + immutable Settings dataclass
│   ├── database.py              # DatabaseAdapter (ABC) -> PostgresAdapter (Neon/Supabase) / SqliteAdapter + CortexRepository
│   └── security.py              # AuthManager (secrets.compare_digest Bearer, auto-Secure HttpOnly cookies, bounded rate limit, least-privilege CRON_SECRET)
├── models/                      # Pydantic v2 & dataclass domain models (auth, chat, connector, dashboard, push with SSRF validation)
├── services/
│   ├── briefing_service.py      # BriefingService (parallel ThreadPoolExecutor aggregator + Gemini 2.5 Flash + deterministic fallback)
│   ├── dashboard_service.py     # DashboardService (Calendar, University Radar, Read-Only Finances + 1-tap Revolut/SEPA QR)
│   ├── chat_service.py          # ChatService (Gemini function calling over live connectors + server-side approval queue)
│   ├── monitor_service.py       # MonitorService (hourly baseline-first change detector for Canvas/GitLab/incoming transfers)
│   ├── push_service.py          # PushService (VAPID P-256 + pywebpush + 404/410 stale endpoint cleanup)
│   └── connectors/              # BaseConnector (ABC + URL scheme validator) + 5 concrete connector classes
│       ├── icloud_calendar.py   # ICloudCalendarConnector (CalDAV read + approval-gated create)
│       ├── canvas_um.py         # CanvasUMConnector (REST API + ICS fallback)
│       ├── gitlab_um.py         # GitLabUMConnector (REST API v4)
│       ├── mail_sync.py         # MailSyncConnector (Read-only IMAP: Yahoo + Gmail Maastricht label)
│       └── enable_banking.py    # EnableBankingConnector (PSD2 Read-Only + Revolut.me/SEPA QR helpers)
├── controllers/                 # Thin MVC routers (Auth, Briefing, Dashboard, Chat, Push, System, View)
└── views/                       # Mobile-first iPhone PWA (index.html, manifest.json, sw.js, static/)
```

## Quick Start (Local Development)

Using **uv** (reproducible `uv.lock`) or classic `pip`:

```powershell
# Option A: Modern Python with uv (recommended)
uv sync --all-groups
Copy-Item .env.example .env
uv run python scripts/generate_vapid.py
uv run uvicorn app.main:app --reload --port 8000

# Option B: Standard virtualenv + pip
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000` in your browser and sign in with your `API_TOKEN`.

### Automated Quality & Security Checks

Enforced on every push and pull request via [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

```powershell
ruff check app tests scripts
pytest -v --cov=app --cov-report=term-missing --cov-fail-under=85
```

## Zero-Cost Cloud Deployment

See [HOSTING_ARCHITECTURE.md](HOSTING_ARCHITECTURE.md) for the full architecture and rationale:

1. **PostgreSQL Database:** Neon Free / Supabase Free (`DATABASE_URL=postgresql://...?sslmode=require`), with automatic local SQLite (`data/cortex.db`) fallback.
2. **Backend API & Single-Origin PWA (Render Free):** Deployed via `render.yaml` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/healthz`, Auto-Deploy on commit).
3. **24/7 Proactive Automation (GitHub Actions):**
   - [`.github/workflows/morning-briefing.yml`](.github/workflows/morning-briefing.yml): wakes Render via `/healthz` retries at 08:30 CET, generates the Gemini morning briefing, and sends native iOS Web Push notifications.
   - [`.github/workflows/proactive-monitors.yml`](.github/workflows/proactive-monitors.yml): hourly baseline-first change monitor pushing alerts only when a new Canvas announcement/deadline, GitLab issue, or incoming bank credit appears.

## Security & Engineering Principles

- **Zero secrets in Git:** Every API token, `.env`, `.pem`, VAPID private key, and banking session lives strictly in local `.env`, Render environment variables, or GitHub Secrets.
- **Constant-time authentication & least privilege:** Protected endpoints require `Authorization: Bearer <API_TOKEN>` verified via `secrets.compare_digest` (or auto-`Secure` `HttpOnly` signed session cookie) with bounded brute-force rate limiting. `CRON_SECRET` is strictly scoped to `/api/cron/*`.
- **Hardened boundaries:** Push subscription endpoints enforce HTTPS + public-IP SSRF checks; outbound connectors block non-HTTPS schemes; HTTP security headers (`nosniff`, `DENY`, `no-referrer`, `Permissions-Policy`) are applied globally.
- **Read-Only Banking:** PSD2 Enable Banking integration is strictly read-only (balances, transactions, and payment links/QR codes — never automated transfers).
- **Approval-gated writes:** External writes (creating iCloud calendar events via dashboard or AI Chat) require explicit user approval (`confirmed=true` / Approve button) on both client and server.
- **Reproducible supply chain:** Locked dependency graph in [`uv.lock`](uv.lock) + GitHub Dependabot alerts enabled.
