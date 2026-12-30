# Cortex — Personal AI Assistant (OOP MVC Architecture)

A zero-cost, credit-card-free, 24/7 proactive **iPhone PWA + Python FastAPI** personal AI assistant — built as a **Data Science & Artificial Intelligence (DACS, Maastricht University)** portfolio project.

Cortex aggregates calendar events, university deadlines & coursework, GitLab issues, email summaries, and strictly read-only banking balances into daily AI-generated morning briefings delivered via native iOS Web Push (VAPID).

## OOP MVC Architecture

```text
app/
├── main.py                      # CortexApplication (ASGI entry point: uvicorn app.main:app)
├── core/
│   ├── config.py                # ConfigLoader + immutable Settings dataclass
│   ├── database.py              # DatabaseAdapter (ABC) -> PostgresAdapter / SqliteAdapter + CortexRepository
│   └── security.py              # AuthManager (Bearer secrets.compare_digest, HttpOnly cookies, rate limiting)
├── models/                      # Pydantic & dataclass domain models (auth, connector, push)
├── services/
│   ├── briefing_service.py      # BriefingService (parallel ThreadPoolExecutor aggregator + Gemini Flash)
│   ├── push_service.py          # PushService (VAPID P-256 + pywebpush + 404/410 stale endpoint cleanup)
│   └── connectors/              # BaseConnector (ABC) + 5 concrete connector classes
│       ├── icloud_calendar.py   # ICloudCalendarConnector (CalDAV)
│       ├── canvas_um.py         # CanvasUMConnector (REST API + ICS fallback)
│       ├── gitlab_um.py         # GitLabUMConnector (REST API v4)
│       ├── mail_sync.py         # MailSyncConnector (Read-only IMAP: Yahoo + Gmail label)
│       └── enable_banking.py    # EnableBankingConnector (PSD2 Read-Only + Revolut/SEPA QR helpers)
├── controllers/                 # Thin MVC controllers (Auth, Briefing, Push, System, View)
└── views/                       # Mobile-first PWA (index.html, manifest.json, sw.js, static/)
```

## Quick Start (Local Development)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
python scripts/generate_vapid.py
# Paste the generated secrets into .env (NEVER commit .env!)

uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000` in your browser and sign in with your `API_TOKEN`.

Run the automated test suite with coverage (enforced at **≥ 85%** by `.github/workflows/ci.yml`):

```powershell
pytest -v --cov=app --cov-report=term-missing --cov-fail-under=85
```

## Zero-Cost Cloud Deployment

See [HOSTING_ARCHITECTURE.md](HOSTING_ARCHITECTURE.md) for the full architecture and rationale:

1. **PostgreSQL Database:** Supabase Free or Neon Free -> set `DATABASE_URL` (`postgresql://...?sslmode=require`). Automatically falls back to local SQLite (`data/cortex.db`) when unset.
2. **Backend API (Render Free):** Deployed via `render.yaml` (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
3. **PWA Frontend (Vercel / Cloudflare Pages):** Deploy `app/views/` and set `apiBaseUrl` in `app/views/static/js/config.js` to your Render service URL.
4. **24/7 Scheduled Briefings (GitHub Actions):** `.github/workflows/morning-briefing.yml` wakes Render via `/healthz` retries at 08:30 CET, triggers `/api/cron/briefing`, and broadcasts native iOS Web Push notifications.

## Security & Design Principles

- **Zero secrets in Git:** All tokens, `.env`, `.pem`, VAPID keys, and session files stay strictly in local `.env`, cloud environment variables, or GitHub Secrets.
- **Constant-time authentication:** Every protected API endpoint requires `Authorization: Bearer <API_TOKEN>` verified via `secrets.compare_digest` (or a signed `HttpOnly` session cookie), plus brute-force rate limiting.
- **Read-Only Banking:** PSD2 banking integration is strictly read-only (balances, transactions, and payment links/QR codes — never automated transfers).
- **Approval-gated writes:** External write actions (calendar/email/messaging) require explicit user approval in the UI.
