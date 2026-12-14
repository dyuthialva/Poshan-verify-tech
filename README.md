# Poshan Verify

> **India @ 71/100 Challenge — Techfest IIT Bombay (Round 2 Finals)**  
> **Team Prism** | Second-Year Computer Engineering, PCCOE Pune

Poshan Verify is a functional proof-of-concept (PoC) **decision-support and data-quality module** designed to work alongside the Government of India's existing **Poshan Tracker** infrastructure. It helps improve the reliability of child growth measurements, prioritise vulnerable children for timely care, and ensure documented follow-up of nutritional concerns.

---

## Important Data & Integration Disclaimer

- **No Live Government Integration**: We do **not** have authorised access to private Poshan Tracker records or authenticated government APIs. This repository does **not** connect to any live government endpoint.
- **Simulated Poshan Tracker API**: Child, centre, and measurement records used in this PoC are **100% synthetic** and served through a separate **Simulated Poshan Tracker API** (`sim_poshan_tracker/`) across a clean integration boundary.
- **Real Public Reference Data**: Anthropometric Z-score calculations will use verifiable, published **WHO Child Growth Standards** reference data, clearly separated from synthetic operational records.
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

- **Frontend**: React, Vite, Tailwind CSS v4, Recharts, Lucide React
- **Backend**: Python 3.12, Flask, SQLAlchemy, SQLite
- **Analytics**: Pandas, NumPy, SciPy, scikit-learn
- **Testing**: Pytest
- **Scheduling**: APScheduler (for scheduled checks where required)

---

## Proposed Repository Structure

*(Currently at Phase 0 — documentation only. Code directories below will be created incrementally from Phase 1 onward.)*

```text
Poshan-verify-tech/
├── AGENTS.md                    # Complete AI & developer reference (rules, constraints, commands)
├── README.md                    # Project overview and quickstart
├── .gitignore                   # Excludes venvs, node_modules, SQLite DBs, secrets, generated data
├── docs/
│   ├── IMPLEMENTATION_PLAN.md   # Phase-by-phase build roadmap and architecture boundaries
│   └── PROGRESS.md              # Live phase checklist and session handoff notes
├── sim_poshan_tracker/          # Independent Simulated Poshan Tracker API + synthetic generator
├── backend/                     # Poshan Verify Flask backend (routes, services, models, tests)
└── frontend/                    # Poshan Verify React + Vite + Tailwind CSS v4 dashboard
```

---

## Documentation & Project Status

- **Implementation Roadmap**: See [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md)
- **Current Progress & Handoff**: See [`docs/PROGRESS.md`](docs/PROGRESS.md)
- **Developer & Agent Guidelines**: See [`AGENTS.md`](AGENTS.md)

**Current Status**: **Phase 0 complete** (initial documentation and governance files created; application scaffolding starts in Phase 1).

---

## Windows PowerShell Setup (Planned for Phase 1+)

Once backend and frontend scaffolding are added in later phases, run commands from **Windows PowerShell**:

```powershell
# Check installed runtime tools
python --version
node --version
npm --version
```

Backend and frontend setup commands will be verified and updated in this README as each phase is implemented.
