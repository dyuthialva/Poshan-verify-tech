# AGENTS.md — Poshan Verify Project Guide for AI Coding Assistants

## 1. Project Context

- **Project Name**: Poshan Verify
- **Event**: India @ 71/100 Challenge, Techfest IIT Bombay — Round 2 Finals
- **Team**: Team Prism (Second-year Computer Engineering students, PCCOE Pune)
- **Repository**: `https://github.com/dyuthialva/Poshan-verify-tech.git`
- **Purpose**: A functional proof-of-concept (PoC) decision-support and data-quality module designed to work alongside the Government of India's existing **Poshan Tracker** infrastructure. It improves the reliability of child growth measurements, prioritises vulnerable children, and ensures documented follow-up of nutritional concerns.
- **Simulation Boundary**: We do **not** have authorised access to private Poshan Tracker records or authenticated government APIs. Therefore, the system includes a **Simulated Poshan Tracker API** backed by **synthetic child-level data**, strictly separated across an explicit integration boundary from the **Poshan Verify** application.

---

## 2. Final Architecture (Three Layers)

### Layer 1 — VERIFY (Measurement Reliability & Quality Assurance)
- Terminal-digit preference detection (heaping on `.0`, `.5`, etc.).
- Repeated measurement detection (identical/copied values across visits or children).
- Anthropometric plausibility checks (out-of-range values, biologically implausible Z-scores/velocities).
- Abnormal measurement distribution detection (unusual variance, clustering, or skewness at centre level).
- Robust peer comparison (comparing an Anganwadi Centre against peer centres using robust statistics such as median/MAD/IQR rather than fragile means).
- Explainable centre-level quality profiles (human-readable reasons and evidence for every flag, **never** punitive worker scoring).
- Targeted and random supervisory visits (scheduling visits based on quality profiles plus random baseline sampling).
- Independent remeasurement (recording supervisor/independent measurements alongside original entries).
- Equipment fault reporting (capturing weighing scale / stadiometer / infantometer issues separately from personnel performance).
- Audited corrections (preserving original measurements immutably and recording every correction with actor, timestamp, and reason).

### Layer 2 — PRIORITISE (Child Vulnerability & Triage)
- Longitudinal growth trend analysis (faltering weight/height trajectories across visits).
- Growth concern screening (identifying emerging or persistent growth concerns without automated medical diagnosis).
- Previously vulnerable SAM/MAM children who miss scheduled measurements (loss-to-follow-up detection).
- Prioritised child follow-up worklists (ranked action queues for supervisors/workers).
- **Urgent clinical bypass rule**: Urgent existing clinical alerts (e.g., severe acute malnutrition flags or red-flag clinical symptoms) **must bypass** the data-quality verification queue and go directly to immediate follow-up.

### Layer 3 — ACT AND CLOSE (Case Management & Accountability)
- Case creation (manual or rule-triggered follow-up cases linked to child & centre).
- Responsible personnel assignment (ASHA, AWW, ANM, Supervisor, CDPO roles as appropriate).
- Programme-configurable deadlines (SLAs/turnaround times configurable by severity/category, not hardcoded).
- Assessment tracking (home visits, nutritional counselling, growth reassessment).
- Referral tracking (NRC / PHC / CHC / medical referral status).
- Escalation (automatic or manual escalation when deadlines lapse or status worsens).
- Outcome documentation (structured resolution notes and observed growth recovery/stabilisation).
- Follow-up and closure (post-intervention check before closing a case).
- Audit history (immutable, chronological audit trail across all case actions).

---

## 3. Technology Stack

- **Frontend**: React, Vite, Tailwind CSS v4, Recharts, Lucide React
- **Backend**: Python 3.12, Flask, SQLAlchemy, SQLite *(Note: verify local Python version; initial environment check showed Python 3.11.9 and Node.js v24.15.0 / npm 11.12.1)*
- **Analytics**: Pandas, NumPy, SciPy, scikit-learn
- **Testing**: Pytest
- **Additional**: APScheduler (for scheduled checks if required)

---

## 4. Proposed Repository Structure

*(Not yet scaffolded — see `docs/IMPLEMENTATION_PLAN.md` for phase-wise rollout.)*

```text
Poshan-verify-tech/
├── AGENTS.md                        # Project context, rules, architecture, commands, status
├── README.md                        # Overview, setup, architecture & data disclaimers
├── .gitignore                       # Ignores venvs, node_modules, DBs, secrets, generated data
├── docs/
│   ├── IMPLEMENTATION_PLAN.md       # Incremental phase-by-phase build plan
│   └── PROGRESS.md                  # Phase checklist & latest session handoff
├── sim_poshan_tracker/              # SEPARATE Simulated Poshan Tracker API & synthetic data generator
│   ├── generator/                   # Synthetic child/centre/visit generation + hidden evaluation labels
│   ├── api/                         # Read/sync HTTP or service boundary mimicking Poshan Tracker exports
│   └── tests/                       # Simulator unit tests
├── backend/                         # Poshan Verify Flask application
│   ├── app/
│   │   ├── api/                     # Thin Flask Blueprints / routes (no business logic)
│   │   ├── integrations/            # Adapter client talking ONLY to Simulated Poshan Tracker API boundary
│   │   ├── models/                  # SQLAlchemy ORM models (Verify, Prioritise, Act & Close, Audit)
│   │   ├── services/                # Business logic & analytics (Layer 1, Layer 2, Layer 3)
│   │   ├── reference_data/          # Verifiable public WHO Child Growth Standards reference tables
│   │   └── scheduler/               # Optional APScheduler jobs
│   ├── tests/                       # Pytest test suite
│   └── requirements.txt
└── frontend/                        # React + Vite + Tailwind CSS v4 + Recharts + Lucide React UI
    ├── src/
    ├── package.json
    └── vite.config.js
```

---

## 5. Development Rules (Mandatory)

1. **Develop incrementally.**
2. **Implement only the phase requested in each prompt.**
3. **Preserve previously working functionality.**
4. **Keep business logic separate from API routes.** (Routes parse/validate requests and call service-layer functions.)
5. **Never hardcode statistical results or dashboard counts.** (All metrics must be computed from database/analytics state.)
6. **Never use injected synthetic error labels as input to detection algorithms.** (Hidden ground-truth anomaly tags in the simulator may only be used in offline evaluation/test assertions *after* detection runs.)
7. **Never fabricate evaluation results or WHO standards.** (Use verifiable published WHO Child Growth Standards parameters/tables and real test outputs only.)
8. **Clearly distinguish synthetic data from real public data.** (Label simulated child/centre records explicitly as synthetic; cite real public reference data such as WHO standards.)
9. **Never automatically diagnose or prescribe.** (Outputs are decision-support flags and follow-up prompts, never clinical diagnoses or treatment prescriptions.)
10. **No data-quality flag should block urgent care or nutrition entitlements.** (Urgent clinical alerts bypass verification; benefits/care are never withheld due to a quality flag.)
11. **Do not implement punitive worker scoring.** (Centre-level profiles must be supportive, explainable, and separate equipment/system issues from human error—no worker rankings or punishment scores.)
12. **Preserve original measurements and all corrections.** (Original measurements are immutable; corrections create versioned/audited correction records.)
13. **Use Windows PowerShell-compatible instructions.** (No bash-only syntax like `&&` in PowerShell 5.1; use `;` or separate lines.)
14. **Avoid unnecessary dependencies and overengineering.**
15. **Do not commit virtual environments, `node_modules`, generated databases, secrets, or private data.**
16. **Do not automatically commit or push changes.**
17. **Run relevant tests after each implementation phase.**
18. **Explain changes in beginner-friendly language.**
19. **Do not regenerate large datasets during routine app startup or unrelated tests.**
20. **Do not implement live government integrations.**

---

## 6. Technical & Integration Constraints

- **Strict Integration Boundary**:
  - `sim_poshan_tracker` represents the external Poshan Tracker system.
  - `backend` (Poshan Verify) must ingest data **only** through `backend/app/integrations/` calling the simulated API contract (or explicit API payloads), **never** by importing simulator internals or reading synthetic error-injection label columns.
- **Immutability & Auditability**:
  - Raw synced measurements must never be overwritten in place.
  - Remeasurements and audited corrections are stored with full provenance (`original_value`, `corrected_value`, `reason`, `actor_role`, `timestamp`).
  - All Layer 3 case transitions append to an immutable audit log.
- **Urgent Bypass**:
  - Any incoming or existing urgent clinical alert must route straight to Layer 2/3 priority queues regardless of whether the centre or measurement is under Layer 1 verification review.

---

## 7. Windows PowerShell Commands

*(Commands below reflect the planned structure; executable code will be added starting in Phase 1.)*

### Environment Check
```powershell
python --version
node --version
npm --version
```

### Planned Backend Setup & Tests (Phase 1+)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```

### Planned Frontend Setup & Dev Server (Phase 7+)
```powershell
cd frontend
npm install
npm run dev
```

---

## 8. Current Implementation Status

- **Current Phase**: Phase 0 — Repository Inspection & Foundation Documentation (**Complete**)
- **Implemented So Far**:
  - Inspected `https://github.com/dyuthialva/Poshan-verify-tech.git` (initial commit contained only `README.md`).
  - Created `AGENTS.md`, `README.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, and `.gitignore`.
- **Not Yet Implemented**:
  - Application scaffolding (`sim_poshan_tracker/`, `backend/`, `frontend/`) — awaiting Phase 1 prompt.
- **Reference Source of Truth for Handoff**: Always read `docs/PROGRESS.md` and `docs/IMPLEMENTATION_PLAN.md` before starting a new phase, and update `docs/PROGRESS.md` at the end of every phase.
