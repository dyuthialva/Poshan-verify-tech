# Poshan Verify

> **India @ 71/100 Challenge — Techfest IIT Bombay (Round 2 Finals)**  
> **Team Prism** | Second-Year Computer Engineering, PCCOE Pune

Poshan Verify is a functional proof-of-concept (PoC) **decision-support and data-quality module** designed to work alongside the Government of India's existing **Poshan Tracker** infrastructure. It helps improve the reliability of child growth measurements, prioritise vulnerable children for timely care, and ensure documented follow-up of nutritional concerns.

---

## Important Data & Integration Disclaimer

- **No Live Government Integration**: We do **not** have authorised access to private Poshan Tracker records or authenticated government APIs. This repository does **not** connect to any live government endpoint.
- **Simulated Poshan Tracker API**: Child, centre, and measurement records used in this PoC will be **100% synthetic** and served through a separate simulated tracker boundary (`integrations/` + `/mock-tracker` proxy), kept strictly separate from Poshan Verify's analytics and decision-support logic.
- **Real Public Reference Data**: Anthropometric reference calculations will use verifiable, published **WHO Child Growth Standards** data stored under `data/public/`, clearly separated from synthetic operational records in `data/synthetic/`.
- **Decision-Support Only**: Poshan Verify never automatically diagnoses medical conditions or prescribes treatment, never blocks urgent care or nutrition entitlements due to data-quality flags, and never computes punitive worker scores.

---

## Three-Layer Architecture

### Layer 1 — VERIFY (Data Reliability & Supportive Quality Assurance)
- Statistical quality checks on anthropometric records: terminal-digit preference, repeated/copied measurements, anthropometric plausibility, and abnormal centre-level measurement distributions.
- Robust peer comparison (median/MAD/IQR across comparable centres) and explainable centre-level quality profiles.
- Field verification workflows: targeted and random supervisory visits, independent remeasurement, equipment fault reporting, and audited corrections that preserve original measurements.

### Layer 2 — PRIORITISE (Vulnerability & Triage)
- Longitudinal growth trend analysis and growth concern screening.
- Tracking previously vulnerable SAM/MAM children who miss scheduled measurements.
- Prioritised child follow-up worklists.
- **Urgent clinical bypass**: Urgent existing clinical alerts bypass the verification queue immediately so care is never delayed.

### Layer 3 — ACT AND CLOSE (Case Lifecycle & Accountability)
- Case creation, responsible personnel assignment, and programme-configurable deadlines.
- Assessment tracking, referral tracking, deadline/severity escalation, outcome documentation, follow-up & closure, and immutable audit history.

---

## Technology Stack

- **Frontend**: React, Vite, Tailwind CSS v4, Recharts, Lucide React, React Router
- **Backend**: Python 3.12 target *(local Phase 1 `.venv` verified with Python 3.11.9)*, Flask, SQLAlchemy, SQLite
- **Analytics**: Pandas, NumPy, SciPy, scikit-learn *(added in upcoming analytics phases)*
- **Testing**: Pytest
- **Scheduling**: APScheduler *(for scheduled checks where required in later phases)*

---

## Current Repository Structure (Phase 1)

```text
Poshan-verify-tech/
├── AGENTS.md                        # Complete AI & developer reference (rules, constraints, commands)
├── README.md                        # Project overview and Windows PowerShell setup guide
├── .gitignore                       # Excludes venvs, node_modules, SQLite DBs, secrets, generated data
├── backend/                         # Poshan Verify Flask backend
│   ├── app/
│   │   ├── __init__.py              # Flask application factory (create_app)
│   │   ├── config.py                # Environment-based configuration (dev, testing, prod)
│   │   ├── extensions.py            # SQLAlchemy extension instance
│   │   ├── models/                  # SQLAlchemy models package
│   │   ├── routes/                  # Thin Flask blueprints (health_routes.py -> GET /api/health)
│   │   ├── services/                # Business logic services (health_service.py)
│   │   ├── analytics/               # Statistical & anthropometric analytics package
│   │   ├── integrations/            # Simulated Poshan Tracker integration boundary
│   │   └── utils/                   # Consistent JSON error handlers (errors.py)
│   ├── scripts/                     # Standalone data & helper scripts
│   ├── tests/                       # Pytest test suite (conftest.py, test_health.py)
│   ├── .env.example                 # Sample backend environment variables
│   ├── pytest.ini
│   ├── requirements.txt
│   └── run.py                       # Development server entrypoint (port 5000)
├── frontend/                        # React + Vite + Tailwind CSS v4 frontend
│   ├── src/
│   │   ├── components/              # UI components (StatusBadge.jsx)
│   │   ├── hooks/                   # React hooks (useBackendHealth.js)
│   │   ├── layouts/                 # Page layouts (MainLayout.jsx)
│   │   ├── pages/                   # Pages (LandingPage.jsx)
│   │   ├── services/                # API service wrappers (healthService.js)
│   │   ├── utils/                   # Shared fetch client (apiClient.js)
│   │   ├── App.jsx
│   │   ├── index.css
│   │   └── main.jsx
│   ├── index.html
│   ├── package.json
│   └── vite.config.js               # Port 5173 + proxy for /api & /mock-tracker -> localhost:5000
├── data/
│   ├── synthetic/                   # Synthetic datasets (gitignored except .gitkeep)
│   ├── public/                      # Real public reference datasets (e.g., WHO standards)
│   └── evaluation/                  # Hidden simulator evaluation manifests (gitignored except .gitkeep)
└── docs/
    ├── IMPLEMENTATION_PLAN.md       # Phase-by-phase build roadmap and architecture boundaries
    └── PROGRESS.md                  # Live phase checklist and session handoff notes
```

---

## Documentation & Project Status

- **Implementation Roadmap**: See [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
- **Current Progress & Handoff**: See [`docs/PROGRESS.md`](docs/PROGRESS.md)
- **Developer & Agent Guidelines**: See [`AGENTS.md`](AGENTS.md)

**Current Status**: **Phase 1 complete** (full-stack Flask + SQLAlchemy + SQLite and React + Vite + Tailwind CSS v4 scaffolding verified with live `/api/health` communication).

---

## Windows PowerShell Setup & Running Both Servers

Run the backend and frontend in **two separate Windows PowerShell terminals**.

### Terminal 1 — Backend (Port 5000)

```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

> **Note**: If `pip install` encounters an SSL certificate inspection error on a college/corporate network, you can install using `uv` with the Windows certificate store:
> ```powershell
> uv pip install --system-certs --python .\.venv\Scripts\python.exe -r requirements.txt
> ```

Backend health endpoint: `http://localhost:5000/api/health`

### Terminal 2 — Frontend (Port 5173)

```powershell
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\frontend
npm install
npm run dev
```

Frontend landing page: `http://localhost:5173` (forwards `/api` and `/mock-tracker` requests to `http://localhost:5000`).

### Running Checks (PowerShell)

```powershell
# Backend tests
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production build
cd C:\Users\Dell\OneDrive\Desktop\Projects\Poshan-verify-tech\frontend
npm run build
```
