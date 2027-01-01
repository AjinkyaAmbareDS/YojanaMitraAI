# YojanaMitra AI

**Plain-Language Government Scheme Discovery and Application Readiness Assistant** for Indian citizens, students, and CSC operators.

> **Disclaimer:** YojanaMitra AI provides plain-language guidance based on official government scheme guidelines. **Final eligibility and approval are decided solely by the concerned government department.** Always verify current rules on each scheme's official portal link before applying.

---

## Key Features

- **100% Deterministic Rule-Based Eligibility Engine** — Evaluates every scheme strictly from database-stored rules (`met` / `not_met` / `missing`). Never AI-guessed.
- **10 Real Central & Maharashtra Schemes** — Sourced from official `.gov.in` portals with `source_url`, `last_checked_date` (`2027-01-01`), and explicit verification flags (`verified` / `partial` / `unverified`).
- **Explainable Eligibility** — One-line plain-language explanation for every rule in **English, Hindi, and Marathi**.
- **Document Planner + Visual Dependency Flow (DAG)** — Interactive checklist ordered topologically (Tier 1 Foundation → Tier 2 Authority Certificates → Tier 3 Final Submission Proofs) with an SVG flow diagram.
- **Application Readiness Score** — Animated SVG progress ring combining rule completeness (55%) and required document readiness (45%), plus missing info, incomplete docs, potential issues, and next steps.
- **Manual Application Tracker** — Update status manually across `Preparing`, `Submitted`, `Under Review`, `Approved`, and `Rejected` with an audit history log.
- **Admin Panel** (`/admin`) — Authenticated CRUD for schemes, eligibility rules, verification status, and documents.
- **Privacy First** — Strictly blocks Aadhaar, bank account, IFSC, and PAN numbers at both UI and backend validation levels.
- **Interactive 3D & Glassmorphism UI** — Deep navy theme with saffron, white, and emerald accents; Three.js interactive citizen → schemes → documents hero network with mouse parallax, lighter mobile mode, `prefers-reduced-motion` support, and SVG fallback if WebGL is unavailable.

---

## Seeded Official Schemes (5 Central + 5 Maharashtra)

| # | Scheme | Scope | Official Source | Status |
|---|---|---|---|---|
| 1 | PM-KISAN Samman Nidhi | Central | `https://pmkisan.gov.in` | `verified` |
| 2 | Ayushman Bharat PM-JAY (incl. 70+ Universal Cover) | Central | `https://pmjay.gov.in` | `partial` (SECC <70 check) |
| 3 | PM Vishwakarma Yojana | Central | `https://pmvishwakarma.gov.in` | `verified` |
| 4 | PM-USP Central Sector Scheme of Scholarship | Central | `https://scholarships.gov.in` | `verified` |
| 5 | Pradhan Mantri Awas Yojana – Urban 2.0 | Central | `https://pmaymis.gov.in` | `partial` (ULB check) |
| 6 | Mukhyamantri Majhi Ladki Bahin Yojana | Maharashtra | `https://ladakibahin.maharashtra.gov.in` | `verified` |
| 7 | Rajarshi Shahu Maharaj EBC Scholarship (MahaDBT) | Maharashtra | `https://mahadbt.maharashtra.gov.in` | `verified` |
| 8 | GoI Post-Matric Scholarship for SC Students (MahaDBT) | Maharashtra | `https://mahadbt.maharashtra.gov.in` | `verified` |
| 9 | Mahatma Jyotirao Phule Jan Arogya Yojana (MJPJAY) | Maharashtra | `https://www.jeevandayee.gov.in` | `partial` (hospital/card rules) |
| 10 | Sanjay Gandhi Niradhar Anudan Yojana | Maharashtra | `https://maharashtra.gov.in` | `partial` (destitute proof) |

---

## Quick Setup (Windows + MySQL 8.0)

### 1. Install Python Dependencies
```powershell
python -m pip install -r requirements.txt
```

### 2. Configure Environment (`.env`)
```powershell
Copy-Item .env.example .env
```
Edit `.env` with your MySQL 8.0 password:
```env
DB_BACKEND=mysql
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=YOUR_PASSWORD
MYSQL_DATABASE=yojanamitra_db
```

### 3. Create Schema & Import Seed Data (MySQL 8.0)
If `mysql` is not on your `PATH`, use the full path (found on Windows at `C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe`):
```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < database\schema.sql
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < database\seed.sql
```
*(Or open `database/schema.sql` and `database/seed.sql` inside MySQL Workbench and execute both scripts.)*

### 4. Run the App
```powershell
python run.py
```
Open **http://127.0.0.1:5000** in your browser.

---

### Optional Zero-Setup Local Demo Mode (SQLite)
If MySQL Server isn't running during a quick hackathon demo or test run:
```powershell
$env:DB_BACKEND="sqlite"
python run.py
```
This automatically bootstraps `data/yojanamitra_dev.db` from the exact same canonical `database/seed_data.py`.

---

## Admin Panel Credentials
Set `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `.env` (local) or Vercel Project Environment Variables.
When generating `database/seed.sql` with your admin login included, run:
```powershell
$env:ADMIN_USERNAME="admin"; $env:ADMIN_PASSWORD="your-strong-password"
python database/build_seed_sql.py
```

---

## Deploying to Vercel

1. Push this repository to GitHub (confirm `.env` is ignored via `.gitignore`).
2. Import the repo into [Vercel](https://vercel.com) — `app.py` exposes the Flask instance named `app`, `vercel.json` routes dynamic requests to `/app.py`, and `public/` assets are served directly from Vercel's CDN at `/css/...`, `/js/...`, and `/i18n/...`.
3. Provision a managed MySQL 8.0 database (e.g., TiDB Cloud, Aiven, Railway) and import `database/schema.sql` and `database/seed.sql`.
4. Add these **Environment Variables** in Vercel Project Settings:
   - `FLASK_ENV=production`
   - `SECRET_KEY` (long random string)
   - `DB_BACKEND=mysql`
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`
   - `MYSQL_SSL=true` (if your managed MySQL requires TLS)
   - `ADMIN_USERNAME`, `ADMIN_PASSWORD`
5. Deploy! Visit `/api/health` to confirm live MySQL connectivity.

---

## Run Automated Tests (6 Sample Citizen Profiles)
```powershell
python tests/test_engine_and_api.py
```
Validates:
- Database schema integrity & official source URLs
- Privacy guardrails blocking Aadhaar, bank account, and 12-digit patterns
- Deterministic rule evaluation for 6 sample profiles (homemaker, SC student, Open/EBC student, small farmer, 72+ senior citizen, PwD artisan)
- Partial profile missing-field handling
- Document topological DAG order & readiness score boost
- Manual application tracker lifecycle & history
- Admin auth & rule CRUD

---

## Project Structure
```text
Yojana mitra AI/
├── app.py                      # Vercel / WSGI entry point (exposes Flask `app`)
├── run.py                      # Local dev runner (python run.py)
├── vercel.json                 # Vercel routing config
├── .gitignore                  # Ignores .env, venv, *.db, .vercel
├── config.py                   # Env-only config (no hardcoded secrets)
├── requirements.txt            # All direct & runtime dependencies pinned
├── .env.example
├── database/
│   ├── schema.sql              # MySQL 8.0 DDL (utf8mb4)
│   ├── seed.sql                # Pure MySQL seed data (10 schemes, 37 rules, 16 docs)
│   ├── seed_data.py            # Canonical multilingual seed definitions
│   └── build_seed_sql.py       # Regenerates seed.sql from seed_data.py
├── yojanamitra/
│   ├── __init__.py             # Flask app factory (static_folder=../public)
│   ├── db.py                   # MySQL (PyMySQL + SSL) + opt-in SQLite adapter
│   ├── eligibility_engine.py   # Deterministic rule engine
│   ├── readiness_engine.py     # Topological DAG planner & readiness score
│   ├── validators.py           # Profile validation + anti-Aadhaar/bank guard
│   ├── i18n.py                 # EN / HI / MR helpers (reads public/i18n)
│   ├── routes_pages.py         # Jinja2 page routes
│   └── routes_api.py           # REST APIs + Admin CRUD
├── templates/                  # 9 responsive HTML templates
├── public/                     # Static assets served at root (Vercel CDN)
│   ├── css/style.css           # Deep navy glassmorphism theme
│   ├── js/{app,wizard,pages,hero3d}.js
│   └── i18n/{en,hi,mr}.json    # Full UI translation bundles
└── tests/
    └── test_engine_and_api.py  # Automated end-to-end test suite
```
