# Poshan Verify — Complete Technical Audit

**Audit Type:** Read-Only Technical, Statistical & Architectural Audit  
**Repository:** `https://github.com/dyuthialva/Poshan-verify-tech.git`  
**Branch / Commit Audited:** `main` @ `9bf81e9` (`Implement Phase 6, Phase 7, statistical evaluation and finals-ready demo`)  
**Audit Date:** 2026-12-15 (Demo fixed review date in codebase: `2026-12-31`)

---

## 1. Repository Overview

### 1.1 Identity & Git Metadata
- **Repository Name:** `Poshan-verify-tech`
- **Remote URL (`origin`):** `https://github.com/dyuthialva/Poshan-verify-tech.git`
- **Current Branch:** `main` (up to date with `origin/main`, clean working tree before audit outputs)
- **Commit History (latest 5):**
  - `9bf81e9` — `Implement Phase 6, Phase 7, statistical evaluation and finals-ready demo`
  - `edfd58b` — `feat: implement statistical verification and centre profiling`
  - `3b4dd8f` — `feat: implement simulated Poshan Tracker integration`
  - `334d161` — `feat: create database and synthetic nutrition dataset`
  - `a410787` — `docs: define Poshan Verify architecture and implementation plan`

### 1.2 Directory Structure (Tracked Source Tree)
```text
Poshan-verify-tech/
├── AGENTS.md
├── README.md
├── .gitignore
├── backend/
│   ├── .env.example
│   ├── demo.py                                  # Isolated demo DB seeder & launcher (port 5000, DEMO_DATE=2026-12-31)
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── run.py                                   # Standard development launcher (port 5000, live date)
│   ├── app/
│   │   ├── __init__.py                          # create_app() Flask factory, db.create_all(), blueprint registration
│   │   ├── config.py                            # DevelopmentConfig, TestingConfig, ProductionConfig, quality thresholds
│   │   ├── extensions.py                        # SQLAlchemy db instance
│   │   ├── analytics/
│   │   │   └── quality_engine.py                # Layer 1 statistical verification engine (Pandas/NumPy/SciPy)
│   │   ├── integrations/
│   │   │   ├── mock_tracker_provider.py         # CSV reader for /mock-tracker/* endpoints
│   │   │   ├── synthetic_generator.py           # Deterministic synthetic dataset generator (seed=42) & DB loader
│   │   │   └── tracker_client.py                # BasePoshanTrackerClient, LocalMockTrackerClient, HttpPoshanTrackerClient
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── centre.py                        # AnganwadiCentre
│   │   │   ├── child.py                         # Child
│   │   │   ├── measurement.py                   # Measurement (immutable original observations)
│   │   │   ├── verification.py                  # SupervisoryVisit, VerificationRecord
│   │   │   ├── case.py                          # FollowUpCase, Referral
│   │   │   ├── sync_run.py                      # SyncRun
│   │   │   └── workflow.py                      # Exclusion, CaseEvent
│   │   ├── routes/
│   │   │   ├── health_routes.py                 # GET /api/health
│   │   │   ├── mock_tracker_routes.py           # GET /mock-tracker/{centres,children,measurements,referrals}
│   │   │   ├── quality_routes.py                # GET /api/quality/{centres,centres/<id>,summary}
│   │   │   ├── sync_routes.py                   # POST /api/sync, GET /api/sync/status
│   │   │   └── workflow.py                      # /api/priorities, /api/cases, /api/visits
│   │   ├── services/
│   │   │   ├── health_service.py
│   │   │   ├── quality_service.py
│   │   │   ├── sync_service.py
│   │   │   └── workflow.py                      # Layer 2 screening, Layer 1 visit workflows, Layer 3 case state machine
│   │   └── utils/
│   │       └── errors.py                        # AppError & global JSON error handlers
│   ├── scripts/
│   │   ├── evaluate.py                          # 10-seed x 100-centre offline simulation script
│   │   └── init_synthetic_data.py               # CLI to generate data/synthetic/ + data/evaluation/ and seed DB
│   └── tests/
│       ├── conftest.py
│       ├── test_health.py                       # 4 tests
│       ├── test_mock_tracker_and_sync.py        # 4 tests
│       ├── test_models_and_synthetic.py         # 4 tests
│       ├── test_quality_verify.py               # 6 tests
│       └── test_workflow.py                     # 1 test
├── data/
│   ├── evaluation/.gitkeep                      # Target for isolated ground-truth labels (empty in fresh clone)
│   ├── public/.gitkeep                          # Reserved for public reference tables (currently empty)
│   └── synthetic/.gitkeep                       # Target for synthetic operational CSVs (empty in fresh clone)
├── docs/
│   ├── DEMO_GUIDE.md
│   ├── IMPLEMENTATION_PLAN.md                   # Original Phase 0 architectural proposal
│   └── PROGRESS.md                              # Actual build progression log
└── frontend/
    ├── eslint.config.js
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── vite.config.js                           # Port 5173, proxies /api and /mock-tracker -> http://127.0.0.1:5000
    ├── public/simulation/
    │   ├── results.json                         # Pre-computed 10-seed evaluation output
    │   ├── runs.csv                             # Per-seed evaluation output (30 rows)
    │   └── summary.csv                          # Pooled evaluation output (3 rows)
    └── src/
        ├── App.jsx                              # Active SPA shell, Overview, Verify, Prioritise, Act & Close (890 lines)
        ├── Evaluation.jsx                       # Active Evaluation page reading /simulation/results.json (129 lines)
        ├── index.css                            # Tailwind v4 + custom CSS styles
        ├── main.jsx                             # React root mounting App.jsx
        ├── components/StatusBadge.jsx           # Orphaned Phase 1 component (unused)
        ├── hooks/useBackendHealth.js            # Orphaned Phase 1 hook (unused)
        ├── layouts/MainLayout.jsx               # Orphaned Phase 1 layout (unused)
        ├── pages/LandingPage.jsx                # Orphaned Phase 1 page (unused)
        ├── services/healthService.js            # Orphaned Phase 1 service (unused)
        └── utils/apiClient.js                   # Orphaned Phase 1 fetch helper (unused)
```

### 1.3 Project Architecture & Data Flow (Frontend to Backend)
Poshan Verify implements a monolithic modular Flask backend + React Single-Page Application (SPA):
1. **Frontend (`frontend/src/App.jsx`, `Evaluation.jsx`):**
   - On mount, `Shell` (`App.jsx:88`) calls `load()` (`App.jsx:68-73`), executing 4 parallel `fetch('/api/...')` calls through Vite's dev proxy (`vite.config.js:20-29`):
     - `GET /api/quality/centres`
     - `GET /api/priorities`
     - `GET /api/cases`
     - `GET /api/visits`
   - All 4 operational tabs (`Overview`, `Verify`, `Prioritise`, `Act & Close`) read from this shared React `Context`. When mutations occur via `save(url, data, method)`, the frontend posts/patches to Flask and re-fetches either all 4 endpoints (on `sync`) or the top-level resource key (`visits` or `cases`).
   - The 5th tab (`Evaluation`, `Evaluation.jsx`) does **not** call Flask; it fetches static JSON from `/simulation/results.json` served by Vite from `frontend/public/simulation/`.
2. **Backend (`backend/app/`):**
   - `create_app()` (`app/__init__.py:16-47`) initializes SQLAlchemy, creates all tables automatically via `db.create_all()`, registers 5 blueprints (`workflow.bp`, `health_bp`, `mock_tracker_bp`, `quality_bp`, `sync_bp`), and registers JSON error handlers (`utils/errors.py`).
   - Routes are thin HTTP wrappers delegating to services (`services/quality_service.py`, `services/sync_service.py`, `services/workflow.py`, `services/health_service.py`).
   - Layer 1 statistical profiling (`analytics/quality_engine.py`) is pure Pandas/NumPy/SciPy operating on DataFrames fetched from SQLite.
   - Tracker sync (`services/sync_service.py`) pulls from `get_tracker_client()` (`integrations/tracker_client.py`): by default `LocalMockTrackerClient`, which calls `/mock-tracker/*` inside Flask via `current_app.test_client()`, reading CSVs via `mock_tracker_provider.py` from `MOCK_TRACKER_DATA_DIR` (or `data/synthetic/`).

### 1.4 Actual Technology Stack & Dependencies
- **Backend Language & Runtime:** Target Python 3.12 (`README.md`), local machine verified on Python 3.11.9.
- **Backend Dependencies (`backend/requirements.txt`):**
  - `Flask>=3.1.0,<3.2`
  - `Flask-SQLAlchemy>=3.1.1,<3.2`
  - `SQLAlchemy>=2.0.30,<2.1`
  - `python-dotenv>=1.0.1,<2.0`
  - `pandas>=2.2.0,<4.0`
  - `numpy>=1.26.0,<3.0`
  - `scipy>=1.13.0,<2.0`
  - `pytest>=8.3.0,<9.0`
  - *(Note: `scikit-learn` and `APScheduler` mentioned in `AGENTS.md` / `IMPLEMENTATION_PLAN.md` are **not** in `requirements.txt` and **not** used.)*
- **Frontend Dependencies (`frontend/package.json`):**
  - Production: `react` (`^19.1.0`), `react-dom` (`^19.1.0`), `react-router-dom` (`^7.6.0`), `recharts` (`^2.15.3`), `lucide-react` (`^0.511.0`)
  - Dev/Build: `vite` (`^6.3.5`), `@vitejs/plugin-react` (`^4.5.0`), `tailwindcss` (`^4.1.7`), `@tailwindcss/vite` (`^4.1.7`), `eslint` (`^9.39.5`), `eslint-plugin-react` (`^7.37.5`), `prettier` (`^3.10.3`)
- **Database & Persistence:** SQLite via SQLAlchemy ORM (`db.create_all()`).
  - `demo.py` writes to `backend/instance/synthetic_demo.sqlite3` and isolated CSVs under `backend/instance/demo_source/` and `backend/instance/demo_labels/`.
  - `run.py` writes to `backend/instance/poshan_verify.db` (or `DATABASE_URL` from `.env`).
  - `TestingConfig` uses `sqlite:///:memory:`.
- **Configuration Requirements (`backend/app/config.py`, `backend/.env.example`):**
  - Optional `backend/.env` with `FLASK_ENV`, `SECRET_KEY`, `DATABASE_URL`, `HOST`, `PORT`.
  - Optional `TRACKER_API_BASE_URL` (empty string uses `LocalMockTrackerClient`).
  - Optional `QUALITY_*` threshold env vars (`QUALITY_MIN_RECORDS`, `QUALITY_ROUNDING_THRESHOLD_PCT`, `QUALITY_REPETITION_THRESHOLD_PCT`, `QUALITY_MISSING_THRESHOLD_PCT`, `QUALITY_PEER_MAD_Z_THRESHOLD`, `QUALITY_MIN_WEIGHT_STD_KG`, `QUALITY_SCALE_SHIFT_THRESHOLD_KG`).
  - `DEMO_DATE` override (set to `"2026-12-31"` by `demo.py`; unset in `run.py`).
- **External Services / Live APIs:** None. Zero external network calls in normal operation (`HttpPoshanTrackerClient` exists as an unexercised adapter class if `TRACKER_API_BASE_URL` is configured).
- **Offline Capability:** **Yes — 100% offline** once Python `.venv` and `frontend/node_modules` are installed. All data, charts, and static simulation results run locally.

### 1.5 Exact Windows PowerShell Startup Commands
*(Verified against `README.md`, `backend/demo.py`, `backend/run.py`, `frontend/package.json`. Note: on machines without the `py` launcher, substitute `python` for `py -3.12`.)*

**One-time Setup (requires internet):**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py reset
cd ..\frontend
npm ci
cd ..
```

**Start Demo (2 PowerShell terminals):**
```powershell
# Terminal 1 (Backend on 127.0.0.1:5000)
cd backend
.\.venv\Scripts\python.exe demo.py

# Terminal 2 (Frontend on localhost:5173)
cd frontend
npm run dev
```
Open `http://localhost:5173` in browser.

**Reset Demo State:**
Stop Flask (`Ctrl+C`), then:
```powershell
cd backend
.\.venv\Scripts\python.exe demo.py reset
.\.venv\Scripts\python.exe demo.py
```

---

## 2. Complete Feature Inventory

### 2.1 Overview (`/`, `App.jsx:214-328`)
- **Purpose:** Executive summary across all three layers + trigger tracker synchronisation.
- **Available Features:** 8 KPI stat cards (Total centres, Registered children, Children measured, High-priority centres, Pending visits, Missing vulnerable children, Open cases, Overdue referrals), Donut chart of centre verification priorities (`PieChart`), 6-month coverage % line chart (`LineChart`), "Centres requiring attention" table (`independent_warning_count > 0`) linking directly to `/verify?id=<centre_id>`, and `"Sync Measurements"` button (`POST /api/sync`).
- **Backend Endpoints:** Reads `GET /api/quality/centres`, `GET /api/priorities`, `GET /api/cases`, `GET /api/visits`; mutates via `POST /api/sync`.
- **Actual Functionality:** All 8 KPI cards, charts, and tables are dynamically computed from live database records via backend APIs (zero hardcoded dashboard counts).
- **Hardcoded/Simulated:** `Demo date · 2026-12-31` in header (`demo.py`), synthetic dataset.
- **Missing/Limitations:** Does not call `GET /api/sync/status` (no last-synced timestamp shown on UI); clicking `"Sync Measurements"` in the seeded demo immediately imports 7 pre-existing pending referrals from `demo_source/referrals.csv` (see Section 8).

### 2.2 Verify (`/verify`, `App.jsx:401-564`)
- **Purpose:** Layer 1 statistical data-quality profiling and supervisory visit verification workflow.
- **Available Features:** Searchable centre directory (filter by name, sector, or priority), selected centre detail card (priority badge, rounding/repeated/missing % + modified Z-scores, Recharts `BarChart` of weight distribution in 1-kg bins, plain-English quality findings & recommended actions), `"Generate supervisory visits"` button (`POST /api/visits`), `TARGETED` and `RANDOM` visit lists, and inline remeasurement form (`POST /api/visits/<id>/verify`) showing live signed difference (`kg - m.kg`) and optional equipment issue note.
- **Backend Endpoints:** `GET /api/quality/centres`, `GET /api/priorities` (used for `p.distribution[c.centre_id]`), `GET /api/visits`, `POST /api/visits`, `POST /api/visits/<visit_id>/verify`.
- **Algorithms Used:** `evaluate_all_centres()` (`quality_engine.py`), `screening()` distribution counter (`workflow.py:61`), `generate()` & `verify()` (`workflow.py:292-368`).
- **Actual Functionality:** Real Pandas/NumPy/SciPy statistical scoring; real SQLite `SupervisoryVisit` & `VerificationRecord` persistence; `Measurement` original values remain untouched.
- **Hardcoded/Simulated:** Supervisor name defaults to `"Sector supervisor"`; visit generator always attempts 1 `TARGETED` + 1 `RANDOM` visit per click; remeasurement targets only the current month (`2026-12`) and records weight only.
- **Missing/Limitations:** Height remeasurement (`verified_height_cm`) and `correction_reason` fields exist in DB model (`VerificationRecord`) but are not exposed in `verify()` or the UI; only 1 remeasurement allowed per visit; weight distribution chart uses raw 1-kg bins (`int(weight_kg)`) rather than WHO Z-scores or terminal-digit `.0`–`.9` histograms; `weight_std_kg` and `age_adjusted_weight_shift_kg` Z-scores are computed by backend but not displayed as metric tiles in Verify UI (only appear via `reasons` text if triggered).

### 2.3 Prioritise (`/prioritise`, `App.jsx:603-686`)
- **Purpose:** Layer 2 child-level follow-up triage separating urgent alerts and nutritional vulnerability from centre verification.
- **Available Features:** Filter tabs (`All`, `Missing`, `Growth`, `Urgent`) with live counts, left-hand ranked queue (`Urgent` rank 0, `Missing SAM` rank 1, `Missing MAM` rank 2, `Growth` rank 3), right-hand child detail panel with reason badges, 6-month weight trend `LineChart`, monthly weight & delta table, and `"Create Case"` / `"View active case"` button.
- **Backend Endpoints:** `GET /api/priorities`, `GET /api/cases`, `POST /api/cases`.
- **Algorithms Used:** `screening()` (`workflow.py:28-132`): urgent flag pass-through, 2-consecutive-month weight drop detection, baseline SAM/MAM missed current-month measurement detection, dated `Exclusion` filtering.
- **Actual Functionality:** Dynamically evaluates all 1,800 children; creates persisted `FollowUpCase` rows with priority-based default SLA deadlines (`0`, `2`, `3`, `7` days) and `bypassed_verification = (rank == 0)`.
- **Hardcoded/Simulated:** `has_urgent_clinical_alert` and `baseline_nutrition_status` come from synthetic seed data.
- **Missing/Limitations:** Weight-only screening (no height/stunting, no WHO WAZ/HAZ/WHZ Z-scores); no UI/API to manage `Exclusion` records (`inactive`, `transfer`, `exception`); queue item badge displays only primary rank label (`Urgent` / `Missing` / `Growth`) even when a child has overlapping `Urgent + Growth` reasons (though detail view renders all reason badges).

### 2.4 Act & Close (`/cases`, `App.jsx:687-890`)
- **Purpose:** Layer 3 case lifecycle, personnel assignment, facility referral tracking, outcome documentation, closure gating, and chronological audit log.
- **Available Features:** Filter tabs (`Open`, `Pending referrals`, `Overdue`, `Closed`), case detail panel with assignment (`Assign`), assessment (`Assessment`), status update (`Status`), referral creation (`Refer`), referral outcome (`Outcome`), gated closure (`Close case` disabled until assessed AND all referrals completed with notes), and reverse-chronological `Case history` timeline (`CaseEvent`).
- **Backend Endpoints:** `GET /api/cases`, `PATCH /api/cases/<case_id>`.
- **Database Operations:** Updates `FollowUpCase`, inserts/updates `Referral`, appends immutable `CaseEvent` rows.
- **Missing/Limitations:** No automated deadline escalation (`APScheduler` not implemented; `"ESCALATED"` status unreachable); no `facility_type` selector (`NRC`/`PHC`/`CHC`) in UI form (defaults to `"PHC"` in model); no authentication/user login or role-based permission enforcement.

### 2.5 Evaluation (`/evaluation`, `Evaluation.jsx:1-129`)
- **Purpose:** Display offline synthetic benchmark comparing `Random`, `Rule-based`, and `Combined` audit selection strategies.
- **Available Features:** Recharts grouped `BarChart` (`Injected problem reached` vs `Also confirmed` yield per 100 visits), full metrics table across 10 seeds × 100 centres, methodology footnotes, and download links for `summary.csv`, `runs.csv`, `results.json`.
- **Data Sources:** Static files under `frontend/public/simulation/` generated offline by `backend/scripts/evaluate.py`.

### 2.6 Hidden / Non-Navigation Features
1. **Simulated Tracker API (`/mock-tracker/*`):** `GET /mock-tracker/centres`, `/children`, `/measurements`, `/referrals` with `centre_code`, `limit`, `offset` pagination (`routes/mock_tracker_routes.py`).
2. **Backend Health & Sync Status APIs:** `GET /api/health` and `GET /api/sync/status` (implemented & tested, not called by active React UI).
3. **Quality Detail & Summary APIs:** `GET /api/quality/centres/<centre_id>` and `GET /api/quality/summary` (implemented & tested, not called by active React UI).
4. **Dated Source Exclusions (`Exclusion` model):** Supports `inactive`, `transfer`, `exception` exclusions in `screening()`, usable via DB/tests only (no UI or API).
5. **External HTTP Tracker Adapter (`HttpPoshanTrackerClient`):** Configurable via `TRACKER_API_BASE_URL` in `tracker_client.py` (untested against an external server).
6. **Orphaned Phase 1 Frontend Files:** `LandingPage.jsx`, `MainLayout.jsx`, `StatusBadge.jsx`, `useBackendHealth.js`, `healthService.js`, `apiClient.js`.

---

## 3. Dataset Audit

Verified directly by executing `synthetic_generator.generate_synthetic_dataset(seed=42)` in Python 3.11.9:

| Metric | Expected / UI Value | Verified Code Value | Status |
|---|---:|---:|---|
| Centres | 30 | **30** (`AWC-001`..`AWC-030`) | **Exact Match** |
| Registered children | 1,800 | **1,800** (60 per centre) | **Exact Match** |
| Reporting months | 6 | **6** (`2026-07` to `2026-12`, 15th of each month) | **Exact Match** |
| Total potential measurement slots | 10,800 | **10,800** (1,800 × 6) | **Exact Match** |
| Actual observed measurements | 10,545 | **10,545** | **Exact Match** |
| Missing measurement slots | 255 | **255** | **Exact Match** |
| Dec 2026 measured children | 1,734 | **1,734** (`1,800 - 66` missing in `2026-12`) | **Exact Match** |
| Missing vulnerable children (Dec 2026) | 24 | **24** (10 `SAM` + 14 `MAM`) | **Exact Match** |
| Priority distribution | 1 High / 6 Review / 23 Routine | **1 High / 6 Review / 23 Routine / 0 Insufficient** | **Exact Match** |

### 3.1 Synthetic Generation Algorithm (`backend/app/integrations/synthetic_generator.py`)
- **Random Seed:** `DEFAULT_SEED = 42` (`np.random.default_rng(42)`).
- **Sex & Age Distribution:** `sex` sampled 50/50 (`F`: 909, `M`: 891); `age_months_at_baseline` uniform integer `[6, 52]` (observed min 6, max 52, mean 28.88, median 29.0 months), incrementing +1 month per visit (`visit_index` 1..6).
- **Baseline Weight & Height (`_baseline_anthropometry`):** Smooth quadratic polynomial approximations (NOT WHO tables):
  - `expected_w = 5.4 + 0.19 * age - 0.00055 * age^2 + (0.25 if M else 0.0)` minus `1.15` (MAM) or `1.95` (SAM), plus `N(0, 0.45)`, clipped to `[4.2, 22.0]` kg.
  - `expected_h = 62.0 + 0.85 * age - 0.0028 * age^2 + (0.8 if M else 0.0)`, plus `N(0, 1.6)`, clipped to `[55.0, 116.0]` cm.
- **Growth Trajectories:** Monthly height gain `0.72` cm (`<24m`) or `0.52` cm (`>=24m`) + `N(0, 0.15)`. Monthly weight gain `0.18` kg (`<24m`) or `0.14` kg (`>=24m`) + `N(0, 0.05)`, except `DECLINING_GROWTH` in visits 3–6 where `true_w` decreases by `U(0.18, 0.36)` kg/month (floored at `3.8` kg).
- **Measurement Precision & Observation Noise:** Measurement noise `N(0, 0.04)` kg on weight and `N(0, 0.2)` cm on height; weights rounded to `2` decimals (`0.01` kg precision) and heights to `1` decimal (`0.1` cm).
- **Baseline Nutritional Vulnerability:** Overall: `NORMAL` 1,485 (82.5%), `MAM` 212 (11.8%), `SAM` 103 (5.7%). Concentrated in `AWC-029` (`PREVIOUSLY_SAM_MAM`: 10 SAM, 18 MAM in first 28 children) and `AWC-021` (14 MAM/SAM in `local_idx` 40–53), plus 1/3 of `MISSING_MEASUREMENTS` children (`local_idx % 3 == 0`), and random 4% SAM / 10% MAM elsewhere.
- **Monthly Observed / Missing Breakdown:** `2026-07`: 1,780/20; `2026-08`: 1,777/23; `2026-09`: 1,779/21; `2026-10`: 1,738/62; `2026-11`: 1,737/63; `2026-12`: 1,734/66.
- **Normal vs Abnormal Centres (`_centre_primary_scenario`, `_child_scenario_for_centre`):**
  - `AWC-001`..`AWC-020` (`NORMAL`): each child has 2.5% chance `DECLINING_GROWTH`, 3.0% chance `MISSING_MEASUREMENTS`, 94.5% `NORMAL`.
  - `AWC-021` (`MIXED_ERROR_DEMO`): 12 `EXCESSIVE_ROUNDING`, 10 `REPEATED_WEIGHTS`, 10 `SCALE_BIAS_PLUS_0_3`, 8 `UNUSUALLY_SIMILAR`, 8 `MISSING_MEASUREMENTS`, 6 `DECLINING_GROWTH`, 6 `NORMAL`.
  - `AWC-022`, `AWC-023` (`EXCESSIVE_ROUNDING`): 48/60 children have 85% probability of weight rounded to `0.5` kg and height to integer cm.
  - `AWC-024` (`REPEATED_WEIGHTS`): 40/60 children repeat `prev_reported_w` in visits 3–6.
  - `AWC-025`, `AWC-026` (`SCALE_BIAS_PLUS_0_3`): 54/60 children add `+0.30` kg to every recorded weight.
  - `AWC-027` (`UNUSUALLY_SIMILAR`): 45/60 children cluster around `10.30 + U(-0.04, 0.04)` kg in visits 3–6.
  - `AWC-028` (`MISSING_MEASUREMENTS`): 30/60 children miss visits 4–6 with 65% probability.
  - `AWC-029` (`PREVIOUSLY_SAM_MAM`): 28/60 baseline SAM/MAM.
  - `AWC-030` (`DECLINING_GROWTH`): 22/60 declining growth in visits 3–6.
- **Urgent Clinical Source Alerts & Pre-Existing Referrals:** 7 children (`SYN-CH-0703`, `0795`, `1250`, `1251`, `1681`, `1682`, `1745`) carry `has_urgent_clinical_alert = True`, generating 7 `PENDING` referrals in `referrals.csv` dated `2026-12-15` (all `SAM`).
- **Documented Exceptions:** Supported in `Exclusion` DB model (`inactive`, `transfer`, `exception`), **0** generated in `seed=42` dataset or `demo.py`.
- **Ground-Truth Label Isolation:** **Confirmed.** `evaluation_labels_df` (`injected_error_labels.csv`) and `generation_summary.json` are written only to `data/evaluation/` (or `instance/demo_labels/`), never loaded into SQLite, never served by `/mock-tracker/*`, and verified by `test_quality_engine_never_references_evaluation_labels()`.
- **Public Research Data vs Synthetic Data:** `data/public/` contains only `.gitkeep`. **No real public WHO/NFHS/Poshan datasets are currently loaded or used in the repository**; 100% of operational and evaluation data is synthetic (`is_synthetic = True`, `data_source = "SYNTHETIC_POSHAN_DEMO"`).

---

## 4. Backend, Database & Security/Safety Verification

### 4.1 Complete API Endpoint Inventory
| Endpoint | Method | Handler | Auth / RBAC | Purpose |
|---|---|---|---|---|
| `/api/health` | `GET` | `health_routes.py` | None | DB connectivity check (`SELECT 1`) |
| `/api/sync` | `POST` | `sync_routes.py` | None | Import centres, children, measurements, referrals with deduplication |
| `/api/sync/status` | `GET` | `sync_routes.py` | None | Latest `SyncRun` & live DB table counts |
| `/api/quality/centres` | `GET` | `quality_routes.py` | None | All centre profiles (`?priority=` filter) |
| `/api/quality/centres/<centre_id>` | `GET` | `quality_routes.py` | None | Single centre profile + peer benchmarks |
| `/api/quality/summary` | `GET` | `quality_routes.py` | None | Aggregate counts, peer benchmarks, thresholds |
| `/api/priorities` | `GET` | `workflow.py` | None | Layer 2 concerns, coverage, 1-kg weight distribution |
| `/api/cases` | `GET`, `POST` | `workflow.py` | None | List cases (with events/referrals/overdue) or open new case |
| `/api/cases/<int:case_id>` | `PATCH` | `workflow.py` | None | `Assign`, `Assessment`, `Refer`, `Outcome`, `Status`, `Close` |
| `/api/visits` | `GET`, `POST` | `workflow.py` | None | List supervisory visits or generate 1 targeted + 1 random visit |
| `/api/visits/<int:visit_id>/verify` | `POST` | `workflow.py` | None | Save independent weight + optional equipment note |
| `/mock-tracker/{centres,children,measurements,referrals}` | `GET` | `mock_tracker_routes.py` | None | Simulated tracker CSV endpoints (`centre_code`, `limit`, `offset`) |

### 4.2 Database Schema (9 Tables)
1. `anganwadi_centres` (`centre.py`) — 1:N to `children`, `measurements`, `supervisory_visits`, `follow_up_cases`.
2. `children` (`child.py`) — 1:N to `measurements`, `follow_up_cases`, `referrals`.
3. `measurements` (`measurement.py`) — immutable original slots; 1:N to `verification_records`.
4. `supervisory_visits` (`verification.py`) — `TARGETED`/`RANDOM`, `PLANNED`/`COMPLETED`.
5. `verification_records` (`verification.py`) — stores `original_weight_kg`, `verified_weight_kg`, `equipment_fault_reported`, `equipment_issue_note`.
6. `follow_up_cases` (`case.py`) — case status, assignment, `due_date`, `bypassed_verification`, `outcome_notes`.
7. `referrals` (`case.py`) — linked to `case_id` & `child_id`, `facility_type`, `facility_name`, `status`, `notes`.
8. `sync_runs` (`sync_run.py`) — audit trail of sync counts & validation errors.
9. `exclusion` & `case_event` (`models/workflow.py`) — dated exclusions & immutable chronological case event history.

### 4.3 Frontend-Backend Integration & Offline Failure Behavior
- Frontend communicates exclusively with the live Flask backend via `fetch("/api/...")` (`App.jsx:53-67`), except `Evaluation.jsx` which fetches static `/simulation/results.json`.
- If the Flask backend is unavailable (`127.0.0.1:5000` down), Vite proxy returns HTTP 502/504, `api()` throws `"Request failed"` (or JSON parse error if non-JSON error body), and `Shell` displays the error string in the floating `.notice` banner while `state` remains `null` (so no stale or fake fallback dashboard is rendered).

### 4.4 Safety & Privacy Safeguards Audit
| Safeguard | Code Enforcement Status | Evidence |
|---|---|---|
| Synthetic individual-level records only | **Enforced in code & DB** | `is_synthetic=True`, `data_source="SYNTHETIC_POSHAN_DEMO"` across models & generator |
| Avoid automatic clinical diagnosis | **Enforced in code & UI** | `screening()` flags `Growth` / `Missing` / `Urgent` for review only; disclaimer in `App.jsx:609-610` |
| Avoid worker punishment scores | **Enforced in code** | Profiles emit supportive non-punitive `recommended_actions` (`quality_engine.py:314, 458`) |
| Avoid blocking nutrition benefits | **Enforced structurally** | No benefit/ration/entitlement gating logic exists anywhere |
| Preserve original measurements | **Enforced in code** | `verify()` inserts `VerificationRecord` and never mutates `Measurement` |
| Human confirmation for corrections | **Enforced in code** | No auto-correction; remeasurement requires explicit human `POST /api/visits/<id>/verify` |
| Separate urgent care from centre verification | **Enforced in code** | `screening()` reads `Child`/`Measurement` directly, independent of `quality_engine` |
| Document outcomes before closure | **Enforced in code** | `update()` requires `Assessment` event, completed `notes` on all referrals, and closure `note` |
| No live government integration | **Enforced in code** | Default `TRACKER_API_BASE_URL=""` routes to local `LocalMockTrackerClient` |
| Authentication / RBAC | **Missing (single-user PoC)** | No login, sessions, or role checks on any endpoint |

---

## 5. Test and Build Verification (Actual Execution Results)

*Per audit rules, no source code or dependencies were modified or installed during this audit.*

- **Backend Test Suite (`backend/tests/`):** **19 test functions** across 5 files (`test_health.py`: 4, `test_models_and_synthetic.py`: 4, `test_mock_tracker_and_sync.py`: 4, `test_quality_verify.py`: 6, `test_workflow.py`: 1).
  - **Execution Result (`cd backend; python -m pytest -v`):** **Failed at collection (`Exit Code 1`)** — `ModuleNotFoundError: No module named 'flask'` because `backend/.venv` is absent on this machine and Flask/SQLAlchemy are not installed globally. *(Note: `docs/PROGRESS.md` records 19 passed previously on Linux Python 3.12 with `.venv` installed, which was not independently re-verified here for the Flask-dependent tests.)*
  - **Direct Read-Only Code Verification (Python 3.11.9 with global Pandas 3.1.0, NumPy 2.4.6, SciPy 1.17.1):** Successfully executed `quality_engine.evaluate_all_centres`, `synthetic_generator.generate_synthetic_dataset(seed=42)`, and `scripts/evaluate.py` (10 seeds × 100 centres), reproducing all dataset counts, `AWC-021` metrics, `SYN-CH-0703` trajectory, and `results.json` identically (`Matches results.json summary exactly?: True`).
- **Frontend Tests:** **0** automated unit/component test files exist in `frontend/`.
- **End-to-End Tests:** **0** automated E2E test suites exist in the repository.
- **Frontend Lint & Build (`cd frontend; npm run lint; npm run build`):** **Failed (`Exit Code 1`)** — `'eslint' is not recognized` and `'vite' is not recognized` because `frontend/node_modules` is absent on this machine (requires `npm ci`).
- **Existing Defects / Untested Workflows Observed in Code:**
  1. **Sync-before-demo count shift:** `demo.py reset` leaves `referrals.csv` unloaded in `demo_source/`; clicking `"Sync Measurements"` on Overview imports 7 pending referrals (`due_date = 2026-12-15`), changing Open Cases / Overdue Referrals from `1 / 1` to `8 / 8`.
  2. **Case status casing inconsistency:** `sync_service.py` sets `status="Referred"`, `models/case.py` comments document UPPERCASE (`OPEN`, `CLOSED`), while `workflow.py` uses Title Case (`"Open"`, `"Closed"`).
  3. **No `HttpPoshanTrackerClient` tests**, **no frontend automated tests**, **no `Assign`/`Status` negative-path tests** beyond `Status="Closed"` in `test_workflow.py`, and **no `Exclusion` API/UI** (only DB-level coverage).
  4. **6 orphaned Phase 1 frontend files** remain unreferenced in `frontend/src/`.
