# Cortex — Personal AI App (OOP MVC Architecture)

Zoli 0 Ft-os, bankkártya-mentes, 24/7 online futó, proaktív **iPhone PWA + Python FastAPI** AI asszisztense — DACS (Data Science & AI, Maastricht University) portfólió-projekt.

## OOP MVC Architektúra

```text
app/
├── main.py                      # CortexApplication (ASGI entry: uvicorn app.main:app)
├── core/
│   ├── config.py                # ConfigLoader + Settings
│   ├── database.py              # DatabaseAdapter (ABC) -> PostgresAdapter / SqliteAdapter + CortexRepository
│   └── security.py              # AuthManager (Bearer secrets.compare_digest, cookies, rate-limit)
├── models/                      # Pydantic & dataclass domain models (auth, connector, push)
├── services/
│   ├── briefing_service.py      # BriefingService (párhuzamos aggregátor + Gemini Flash)
│   ├── push_service.py          # PushService (VAPID P-256 + pywebpush + 404/410 cleanup)
│   └── connectors/              # BaseConnector (ABC) + 5 öröklődő connector osztály
│       ├── icloud_calendar.py   # ICloudCalendarConnector
│       ├── canvas_um.py         # CanvasUMConnector
│       ├── gitlab_um.py         # GitLabUMConnector
│       ├── mail_sync.py         # MailSyncConnector
│       └── enable_banking.py    # EnableBankingConnector (Read-Only + Revolut/SEPA QR)
├── controllers/                 # Thin MVC controllers (Auth, Briefing, Push, System, View)
└── views/                       # iPhone-első dark PWA (index.html, manifest.json, sw.js, static/)
```

## Gyors indítás lokálisan (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
python scripts/generate_vapid.py
# Másold be a kulcsokat a .env fájlba (SOHA ne commitold!)

uvicorn app.main:app --reload --port 8000
```
Nyisd meg: `http://localhost:8000`

Tesztek:
```powershell
pytest -v
```

## 0 Ft Cloud Hosting (HOSTING_ARCHITECTURE.md alapján)
1. **Postgres DB:** Supabase vagy Neon Free → `DATABASE_URL` (`postgresql://...?sslmode=require`). Ha üres, lokálisan SQLite-ra (`data/cortex.db`) esik vissza.
2. **API Szerver (Render Free):** `render.yaml` alapján (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
3. **PWA Views (Vercel / Cloudflare Pages):** deployold az `app/views/` mappát, és add meg az `app/views/static/js/config.js`-ben a Render URL-t.
4. **24/7 Cron (GitHub Actions):** `.github/workflows/morning-briefing.yml` reggel 08:30 CET-kor felébreszti a Rendert (`/healthz` retry), majd futtatja a napi briefinget és elküldi az iPhone Web Push értesítést.
