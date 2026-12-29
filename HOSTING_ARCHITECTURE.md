# Diák-perkek és Personal AI App Hosting Architektúra (2026)

> **Cél:** Maastricht University (`@student.maastrichtuniversity.nl`) e-mail címmel elérhető legjobb 2026-os kedvezmények és egy 0 Ft-os, bankkártya-mentes cloud hosting architektúra a **Personal AI App** (Python 3.12 FastAPI + Gemini API + `pywebpush` iOS VAPID Web Push + GitHub Actions cron + iPhone PWA) projekthez.

---

## 1. Legjobb egyetemi diák-perkek (2026)

### Kötelező alapcsomagok (Tech, AI, Cloud)

| Szolgáltatás | Link | Főbb előnyök | Igénylési / használati tippek |
| :--- | :--- | :--- | :--- |
| **GitHub Student Developer Pack** | https://education.github.com/pack | Ingyenes **GitHub Pro**, **GitHub Copilot Student**, **JetBrains IDE-k** (PyCharm Pro, DataGrip, IntelliJ), **1 év ingyen domain + SSL** (Namecheap / Name.com), cloud kreditek. | Előtte kapcsold be a 2FA-t, töltsd ki a profilnevedet angolul. Ha az automata ellenőrzés dokumentumot kér, angol nyelvű, aktuális dátumú beiratkozási igazolást (*Certificate of Enrollment*) tölts fel. |
| **Microsoft Azure for Students** | https://azure.microsoft.com/en-us/free/students | Évi **$100 kredit bankkártya nélkül** (évente megújítható aktív hallgatói jogviszonnyal) + 65+ *always-free* szolgáltatás (Static Web Apps 100 GB, App Service alap kvóta). | Mivel nincs kártya hozzárendelve, a kredit elfogyásakor a fizetős erőforrások egyszerűen leállnak, nincs váratlan számlázás. |
| **DigitalOcean (GitHub Pack)** | GitHub Packen keresztül | ~$200 kredit diákoknak. | Általában kártyás / személyazonosságos ellenőrzést kér. Szigorúan kártyamentes célhoz az Azure for Students biztonságosabb. |
| **JetBrains / Figma / Notion** | Hivatalos EDU oldalak | **PyCharm Pro + DataSpell** (Data Science / AI szakhoz ideális), Figma Education, Notion Education Plus. | Közvetlenül a `@student.maastrichtuniversity.nl` e-mail címmel aktiválhatók. |

### Holland / Maastricht University specifikus kedvezmények

* **SURFspot.nl – Universiteit Maastricht:** https://www.surfspot.nl/en/universiteit-maastricht
  * Holland egyetemi szoftveráruház közvetlen UM belépéssel.
  * Erősen kedvezményes licencek (Adobe Creative Cloud, SPSS, Parallels Desktop Mac-re, vírusirtók), valamint ingyenes eszközök és kurzusok (pl. Ableton Live EDU trial, online tanfolyamok).

---

## 2. Ajánlott 0 Ft-os, bankkártya-mentes hosting stack (Personal AI App)

```text
[iPhone PWA (Frontend)] ---> Vercel / Netlify / Cloudflare Pages (HTTPS, CDN)
         |
         v (Authorization: Bearer <API_TOKEN>)
[FastAPI Backend]       ---> Render (Free Web Service, 750 óra/hó, Python/Docker)
         |
         +---> [Adatbázis] ---> Supabase (Free) vagy Neon (Free Postgres)
         |
[Cron / Briefing]       ---> GitHub Actions (reggel 8:30 briefing + óránkénti check)
```

| Réteg | Ajánlott szolgáltatás | Indoklás |
| :--- | :--- | :--- |
| **Frontend (iPhone PWA)** | **Vercel (Hobby)** / **Netlify** / **Cloudflare Pages** | Bankkártya-mentes, globális CDN, azonnali HTTPS (kötelező az iOS Service Worker és Web Push működéséhez), git-push alapú deploy. |
| **Backend (FastAPI API)** | **Render (Free Web Service)** | Bankkártya-mentes, natív Python/Docker támogatás, HTTPS és környezeti változók alapból járnak, havi 750 ingyenes óra. |
| **Ütemezett feladatok (Cron)** | **GitHub Actions (cron)** | Reggel 8:30-as proaktív briefing és óránkénti változásfigyelés futtatása 0 Ft-ért. |
| **Adatbázis (Perzisztencia)** | **Supabase (Free)** vagy **Neon (Free Postgres)** | Állandó tárolás a VAPID push subscription JSON-öknek, cache-nek és chat történetnek. |
| **Custom Domain (opcionális)** | **Namecheap / Name.com (GitHub Pack)** | 1 évig ingyenes saját domain + SSL a PWA-hoz. |

### Alternatíva alvó szerver (cold start) elkerülésére
* **Azure for Students ($100/év):** Egy apró, mindig ébren lévő Linux VM vagy Azure Container Apps példány bankkártya nélkül is elfuttatható.
* **Kötelező védelem:** Állíts be egy **$80-as budget alertet** a Cost Managementben, és tartsd fejben az éves diák-jogviszony megújítást.

---

## 3. Kritikus technikai buktatók és megoldások

1. **Cold Start (Render Free):**
   * A szolgáltatás 15 perc inaktivitás után elalszik, az ébredés ~1 percet vesz igénybe.
   * *Megoldás:* A PWA-ban jeleníts meg barátságos loading állapotot. A GitHub Actions cron workflow-ban állíts be 1–2 perces timeoutot és retry logikát a reggeli briefing hívásához.

2. **Efemer fájlrendszer (Adatvesztés):**
   * A Render ingyenes példányain minden újrainduláskor és elalváskor törlődnek a helyi fájlok (beleértve a helyi SQLite adatbázist is).
   * *Megoldás:* Semmilyen tartós állapotot (iOS push subscription, utoljára látott e-mail/Canvas ID-k, cache) ne tárolj helyi fájlban — mindent külső Postgres DB-be írj (Supabase / Neon).

3. **Render Free Postgres 30 napos korlát:**
   * A Render ingyenes PostgreSQL adatbázisa 30 nap után lejár (utána 14 nap türelmi idő van törlés előtt).
   * *Megoldás:* Ne használd a Render Postgres-ét hosszú távú tárolásra; válassz Supabase-t vagy Neon-t.

4. **Biztonság (PSD2 bank + IMAP + CalDAV + Canvas tokenek):**
   * *Megoldás:*
     * Minden titkos kulcsot kizárólag a hosting platform **Environment Variables** és a **GitHub Secrets** tárolójában tarts.
     * Védd le a FastAPI végpontokat egy erős, saját API tokennel (`Authorization: Bearer <TOKEN>` fejléc ellenőrzése `secrets.compare_digest` függvénnyel).
     * A PWA az első belépéskor kérje be és mentse a tokent `localStorage`-ba.
