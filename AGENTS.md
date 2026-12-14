# AGENTS.md — Poshan Verify Project Guide for AI Coding Assistants

## 1. Project Context

- **Project Name**: Poshan Verify
- **Event**: India @ 71/100 Challenge, Techfest IIT Bombay — Round 2 Finals
- **Team**: Team Prism (Second-year Computer Engineering students, PCCOE Pune)
- **Repository**: `https://github.com/dyuthialva/Poshan-verify-tech.git`
- **Purpose**: A functional proof-of-concept (PoC) decision-support and data-quality module designed to work alongside the Government of India's existing **Poshan Tracker** infrastructure. It improves the reliability of child growth measurements, prioritises vulnerable children, and ensures documented follow-up of nutritional concerns.
- **Simulation Boundary**: We do **not** have authorised access to private Poshan Tracker records or authenticated government APIs. Therefore, the system uses **100% synthetic child-level data** (`data/synthetic/`) with injected evaluation labels kept strictly isolated in `data/evaluation/` so detection algorithms never access ground-truth error tags.

---

## 2. Simplified Round 2 MVP Plan (All Three Layers)

For the Techfest IIT Bombay Round 2 presentation, we are building a **clean, modular, functional MVP covering all three layers** without unnecessary complexity:

- **Phase 0 — Foundation Documentation** *(Complete)*: Repo inspection, `AGENTS.md`, `README.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, `.gitignore`.
- **Phase 1 — Project Scaffolding** *(Complete)*: Flask app factory + SQLite + `/api/health` + JSON errors (`backend/`), React + Vite + Tailwind CSS v4 + `/api` & `/mock-tracker` proxy + health landing page (`frontend/`), and `data/` folders.
- **Phase 2 — Database Models & Reproducible Synthetic Dataset** *(Complete)*:
  - SQLAlchemy models: `AnganwadiCentre`, `Child`, `Measurement`, `SupervisoryVisit`, `VerificationRecord`, `FollowUpCase`, `Referral`, `SyncRun`.
  - Reproducible synthetic dataset (`seed = 42`): 30 centres, 60 children/centre (1,800 children), 6 months history (10,800 potential measurement slots), mixed-error demo centre `AWC-021`, hidden evaluation labels in `data/evaluation/`, and CLI (`backend/scripts/init_synthetic_data.py`).
- **Phase 3 — Simulated Poshan Tracker API & Sync Integration** *(Complete)*:
  - Simulated tracker endpoints (`/mock-tracker/centres`, `/children`, `/measurements`, `/referrals`) backed by `mock_tracker_provider.py`.
  - Integration adapter (`BasePoshanTrackerClient` / `LocalMockTrackerClient` / `HttpPoshanTrackerClient`) and `POST /api/sync`, `GET /api/sync/status` with validation, deduplication, and `SyncRun` tracking.
- **Phase 4 — Layer 1 MVP: VERIFY** *(Current / Complete)*:
  - Statistical verification engine (`backend/app/analytics/quality_engine.py`) using Python, Pandas, NumPy, and SciPy: rounding detection, repeated measurement detection, basic plausibility & missingness, abnormal distribution spread, median/MAD peer comparison, configurable thresholds, anti-double-counting, and dynamic plain-English explanations.
  - Endpoints: `GET /api/quality/centres`, `GET /api/quality/centres/<centre_id>`, `GET /api/quality/summary`.
- **Phase 5 — Layer 1 Workflows + Layer 2 & Layer 3 MVP (Prioritise, Act & Close)**:
  - Supervisory visits, verification/remeasurement records, longitudinal growth concern screening, missed SAM/MAM visits, urgent clinical bypass, follow-up cases, and referrals.
- **Phase 6 — Frontend MVP Dashboard & End-to-End Verification**:
  - React + Vite + Tailwind v4 + Recharts + Lucide UI connected to live Flask endpoints across all 3 layers, plus end-to-end tests and post-hoc blind evaluation.

---

## 3. Original Detailed Architecture (Retained as Future Scope)

All detailed capabilities from the full architectural vision remain preserved as **future post-MVP scope**:

### Layer 1 — VERIFY (Full Future Scope)
- Terminal-digit preference chi-square profiling across `.0`–`.9` decimals.
- Repeated measurement & abnormal measurement distribution detection (variance/kurtosis/clustering).
- Anthropometric plausibility checks against verifiable published **WHO Child Growth Standards** LMS/SD reference tables (`data/public/`).
- Robust peer comparison (median/MAD/IQR across comparable centres).
- Explainable centre-level quality profiles (**never** punitive worker scoring).
- Targeted and random supervisory visits, independent remeasurement, separate equipment fault reporting, and immutable versioned audited corrections.

### Layer 2 — PRIORITISE (Full Future Scope)
- Longitudinal Z-score velocity & growth concern screening (non-diagnostic).
- Previously vulnerable SAM/MAM children who miss scheduled measurements.
- Prioritised child follow-up worklists.
- **Urgent clinical bypass rule**: Urgent existing clinical alerts must bypass the data-quality verification queue and never be blocked by quality flags.

### Layer 3 — ACT AND CLOSE (Full Future Scope)
- Case creation, responsible personnel assignment (AWW/ASHA/ANM/Supervisor/CDPO), and programme-configurable deadlines/SLAs.
- Assessment tracking, referral tracking (NRC/PHC/CHC), automated deadline escalation via APScheduler, outcome documentation, follow-up & closure, and immutable chronological audit logs.

### Integration Boundary (Full Future Scope)
- Separate standalone Simulated Poshan Tracker HTTP service (`/mock-tracker`) feeding `backend/app/integrations/`.

---

## 4. Technology Stack

- **Frontend**: React, Vite, Tailwind CSS v4, Recharts, Lucide React, React Router
- **Backend**: Python 3.12 target *(local `.venv` verified on Python 3.11.9)*, Flask, SQLAlchemy, SQLite
- **Analytics**: Pandas, NumPy, SciPy *(scikit-learn added if required in later phases)*
- **Testing**: Pytest

---

## 5. Actual Repository Structure

```text
Poshan-verify-tech/
├── AGENTS.md
├── README.md
├── .gitignore
├── backend/
│   ├── app/
│   │   ├── __init__.py              # Flask app factory (create_app)
│   │   ├── config.py                # Dev / Testing / Prod config
│   │   ├── extensions.py            # SQLAlchemy db instance
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   ├── routes/                  # Thin Flask blueprints (no business logic)
│   │   ├── services/                # Business logic services
│   │   ├── analytics/               # Statistical & growth analytics
│   │   ├── integrations/            # Tracker integration boundary
│   │   └── utils/                   # JSON error handlers & helpers
│   ├── scripts/                     # Standalone dataset & init CLI scripts
│   ├── tests/                       # Pytest test suite
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   └── run.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── services/
│   │   └── utils/
│   ├── index.html
│   ├── package.json
│   └── vite.config.js               # Port 5173 + proxy /api, /mock-tracker -> localhost:5000
├── data/
│   ├── synthetic/                   # Synthetic operational CSVs (gitignored)
│   ├── public/                      # Real public reference datasets
│   └── evaluation/                  # Hidden injected error labels (gitignored, test/eval only)
└── docs/
    ├── IMPLEMENTATION_PLAN.md
    └── PROGRESS.md
```

---

## 6. Development Rules (Mandatory)

1. **Develop incrementally.**
2. **Implement only the phase requested in each prompt.**
3. **Preserve previously working functionality.**
4. **Keep business logic separate from API routes.**
5. **Never hardcode statistical results or dashboard counts.**
6. **Never use injected synthetic error labels as input to detection algorithms.**
7. **Never fabricate evaluation results or WHO standards.**
8. **Clearly distinguish synthetic data from real public data.**
9. **Never automatically diagnose or prescribe.**
10. **No data-quality flag should block urgent care or nutrition entitlements.**
11. **Do not implement punitive worker scoring.**
12. **Preserve original measurements and all corrections.**
13. **Use Windows PowerShell-compatible instructions.**
14. **Avoid unnecessary dependencies and overengineering.**
15. **Do not commit virtual environments, `node_modules`, generated databases, secrets, or private data.**
16. **Do not automatically commit or push changes.**
17. **Run relevant tests after each implementation phase.**
18. **Explain changes in beginner-friendly language.**
19. **Do not regenerate large datasets during routine app startup or unrelated tests.**
20. **Do not implement live government integrations.**

---

## 7. Windows PowerShell Commands

### Backend Dataset Initialization (Phase 2)
```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe scripts\init_synthetic_data.py --reset
```

### Backend Tests
```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Backend Server (Port 5000)
```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\Activate.ps1
python run.py
```

### Frontend Server (Port 5173) & Build
```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\frontend
npm run dev
npm run build
```

---

## 8. Current Implementation Status

- **Current Phase**: Phase 4 — Layer 1 (VERIFY) Statistical Verification Engine (**Complete**)
- **Reference Source of Truth**: Always read `docs/PROGRESS.md` before starting a new phase and update `docs/PROGRESS.md` at the end of every phase.
