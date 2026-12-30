# Student Perks & Zero-Cost Cloud Hosting Architecture (2026)

> **Goal:** A practical overview of 2026 university student perks available with a Maastricht University (`@student.maastrichtuniversity.nl`) account and a **€0, credit-card-free cloud hosting architecture** for **Cortex** (Python 3.12 FastAPI + Gemini API + `pywebpush` iOS VAPID Web Push + GitHub Actions cron + iPhone PWA).

---

## 1. Best Student Developer Perks (2026)

### Core Tech, AI & Cloud Packages

| Service | Link | Key Benefits | Tips |
| :--- | :--- | :--- | :--- |
| **GitHub Student Developer Pack** | https://education.github.com/pack | Free **GitHub Pro**, **GitHub Copilot Student**, **JetBrains IDEs** (PyCharm Pro, DataGrip, IntelliJ), **1-year free domain + SSL** (Namecheap / Name.com), cloud credits. | Enable 2FA first and fill out your full profile name in English. If manual verification is requested, upload an up-to-date English *Certificate of Enrollment*. |
| **Microsoft Azure for Students** | https://azure.microsoft.com/en-us/free/students | **$100/year credit with no credit card** (renewable annually while enrolled) + 65+ *always-free* services (Static Web Apps 100 GB, App Service free tier). | Because no credit card is attached, paid resources simply pause if credits run out — zero surprise billing. |
| **DigitalOcean (via GitHub Pack)** | Through GitHub Pack | ~$200 student credit. | Typically requires card/identity verification; for strictly card-free hosting, Azure for Students or the Render + Supabase stack is safer. |
| **JetBrains / Figma / Notion** | Official EDU portals | **PyCharm Pro + DataSpell** (ideal for Data Science & AI), Figma Education, Notion Education Plus. | Activate directly with `@student.maastrichtuniversity.nl`. |

### Netherlands / Maastricht University Specific Perks

* **SURFspot.nl — Maastricht University:** https://www.surfspot.nl/en/universiteit-maastricht
  * Dutch academic software portal with direct UM SSO login.
  * Steeply discounted licenses (Adobe Creative Cloud, SPSS, Parallels Desktop for Mac, security tools) plus free student software and courses.

---

## 2. Recommended €0, Credit-Card-Free Hosting Stack (Cortex)

```text
[iPhone PWA (Frontend)] ---> Vercel / Netlify / Cloudflare Pages (HTTPS, CDN)
         |
         v (Authorization: Bearer <API_TOKEN>)
[FastAPI Backend]       ---> Render (Free Web Service, 750 hrs/mo, Python/Docker)
         |
         +---> [Database] ---> Supabase (Free) or Neon (Free Postgres)
         |
[Cron / Briefing]       ---> GitHub Actions (08:30 CET daily briefing + hourly monitors)
```

| Layer | Recommended Provider | Rationale |
| :--- | :--- | :--- |
| **Frontend (iPhone PWA)** | **Vercel (Hobby)** / **Netlify** / **Cloudflare Pages** | Credit-card-free, global CDN, automatic HTTPS (required for iOS Service Workers & Web Push), Git-push deploys. |
| **Backend (FastAPI API)** | **Render (Free Web Service)** | Credit-card-free, native Python/Docker support, built-in HTTPS and environment variables, 750 free hours/month. |
| **Scheduled Jobs (Cron)** | **GitHub Actions (cron)** | Runs the 08:30 morning briefing and periodic change checks at €0 cost. |
| **Database (Persistence)** | **Supabase (Free)** or **Neon (Free Postgres)** | Persistent storage for VAPID push subscriptions, briefing history, cache, and chat state. |
| **Custom Domain (optional)** | **Namecheap / Name.com (GitHub Pack)** | 1-year free custom domain + SSL for the PWA. |

### Alternative to Avoid Cold Starts
* **Azure for Students ($100/year):** Can run an always-on small Linux VM or Azure Container Apps instance with no credit card.
* **Safety guardrail:** Configure an **$80 budget alert** in Azure Cost Management and track annual student verification renewal.

---

## 3. Critical Engineering Pitfalls & Mitigations

1. **Cold Starts (Render Free):**
   * Free web services spin down after 15 minutes of inactivity; wakeup takes ~30–60 seconds.
   * *Mitigation:* Display a friendly waking-up banner in the PWA (`#cold-start-banner`). In `scripts/run_briefing_job.py`, poll `/healthz` with retries before triggering `/api/cron/briefing`.

2. **Ephemeral Filesystem (Data Loss on Restart):**
   * Render Free instances wipe local disk files (including local SQLite databases) on every restart/sleep cycle.
   * *Mitigation:* Never rely on local files in production — persist all state (push subscriptions, briefings, last-seen IDs) in external Postgres via `DATABASE_URL`.

3. **Render Free Postgres 30-Day Expiration:**
   * Render's free PostgreSQL add-on expires after 30 days.
   * *Mitigation:* Use Supabase Free or Neon Free Postgres for long-term persistence instead of Render's ephemeral free DB.

4. **Security (PSD2 Banking + IMAP + CalDAV + Canvas Tokens):**
   * *Mitigation:*
     * Store all credentials exclusively in platform **Environment Variables** and **GitHub Secrets** — never in Git.
     * Protect all FastAPI endpoints with a strong `API_TOKEN` verified via `secrets.compare_digest` (`Authorization: Bearer <TOKEN>`).
     * Store the token in `localStorage` on sign-in (with optional `HttpOnly` session cookie for same-origin deploys).
