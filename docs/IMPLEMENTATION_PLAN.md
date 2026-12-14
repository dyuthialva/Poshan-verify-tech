# Implementation Plan — Poshan Verify

This document defines the incremental build plan for **Poshan Verify** (Team Prism, PCCOE Pune — India @ 71/100 Challenge, Techfest IIT Bombay Round 2 Finals).

Each phase must be implemented **only when requested**, keeping previously working features intact and running relevant tests after every phase.

---

## 1. System Architecture & Integration Boundary

To respect privacy, legal boundaries, and realistic system design, the codebase keeps two systems strictly separate:

```text
+------------------------------------------+         HTTP / JSON Contract         +------------------------------------------+
|     Simulated Poshan Tracker API         |  (No internal imports or ground-truth |       Poshan Verify Application          |
|         (sim_poshan_tracker/)            |   error-label leakage allowed!)       |          (backend/ + frontend/)          |
+------------------------------------------+ -----------------------------------> +------------------------------------------+
| - Synthetic centres, children, visits    |                                      | - integrations/poshan_tracker_client.py  |
| - Synthetic clinical alerts              |                                      | - Layer 1: Verify (Quality & Audit)      |
| - Hidden evaluation labels (test-only!)  |                                      | - Layer 2: Prioritise (Trends & Bypass)  |
+------------------------------------------+                                      | - Layer 3: Act & Close (Cases & SLAs)    |
                                                                                  | - SQLite DB (immutable raw + audits)   |
                                                                                  +------------------------------------------+
```

### Key Architectural Guarantees
1. **Boundary Isolation**: `backend/app/integrations/` acts as the sole adapter pulling data from `sim_poshan_tracker` via explicit API endpoints/JSON schemas. Poshan Verify never imports simulator generator code or accesses synthetic error-injection labels.
2. **Real Public Reference vs. Synthetic Operational Data**:
   - Child/centre/visit records are explicitly tagged as `is_synthetic = True` and sourced from the simulator.
   - Anthropometric Z-score calculations (WAZ, HAZ, WHZ) use verifiable, published **WHO Child Growth Standards** LMS/reference tables stored in `backend/app/reference_data/` with documented provenance. Never fabricate WHO tables or statistical results.
3. **Business Logic Separation**: Flask route handlers only parse parameters, invoke service-layer functions, and serialize responses. Statistical analytics, triage rules, and case state machines live in `backend/app/services/`.
4. **Safety & Ethics by Design**:
   - Urgent clinical alerts bypass the Layer 1 verification queue immediately.
   - Data-quality flags never block urgent care or nutrition entitlements.
   - Centre profiles are explainable and supportive — never punitive worker scores.
   - Original measurements are preserved immutably; corrections append audited versions.

---

## 2. Proposed Repository Layout

```text
Poshan-verify-tech/
├── AGENTS.md
├── README.md
├── .gitignore
├── docs/
│   ├── IMPLEMENTATION_PLAN.md
│   └── PROGRESS.md
├── sim_poshan_tracker/
│   ├── __init__.py
│   ├── app.py                       # Standalone Simulated Poshan Tracker Flask API
│   ├── config.py
│   ├── generator/
│   │   ├── seed_data.py             # Deterministic synthetic population & realistic measurement patterns
│   │   └── error_injector.py        # Injects known anomalies + saves hidden ground-truth manifest for offline eval
│   ├── storage/                     # Separate simulator SQLite/JSON store (gitignored when generated)
│   └── tests/
│       └── test_simulator_api.py
├── backend/
│   ├── requirements.txt
│   ├── run.py                       # Flask entrypoint
│   ├── app/
│   │   ├── __init__.py              # App factory, extensions, blueprint registration
│   │   ├── config.py                # DB paths, configurable deadlines, thresholds
│   │   ├── extensions.py            # SQLAlchemy, APScheduler setup
│   │   ├── models/
│   │   │   ├── core.py              # Centres, Children, RawMeasurements, MeasurementCorrections
│   │   │   ├── verify.py            # QualityProfiles, QualityFlags, SupervisoryVisits, Remeasurements, EquipmentFaults
│   │   │   ├── prioritise.py        # ChildPriorityItems, ClinicalAlerts
│   │   │   └── cases.py             # FollowUpCases, CaseAssessments, CaseReferrals, CaseAuditLogs
│   │   ├── reference_data/
│   │   │   └── who_standards.py     # Verifiable WHO Child Growth Standards loader & Z-score helper
│   │   ├── integrations/
│   │   │   └── tracker_client.py    # Adapter syncing from Simulated Poshan Tracker API
│   │   ├── services/
│   │   │   ├── sync_service.py      # Ingests records idempotently without mutating raw history
│   │   │   ├── verify_analytics.py  # Layer 1 statistical detectors + robust peer comparison
│   │   │   ├── verify_workflow.py   # Supervisory visits, remeasurement, equipment faults, audited corrections
│   │   │   ├── prioritise_service.py# Layer 2 longitudinal trends, missed SAM/MAM visits, urgent bypass
│   │   │   └── case_service.py      # Layer 3 case lifecycle, SLAs, escalation, closure, audit logs
│   │   ├── api/
│   │   │   ├── health_routes.py
│   │   │   ├── sync_routes.py
│   │   │   ├── verify_routes.py
│   │   │   ├── prioritise_routes.py
│   │   │   └── case_routes.py
│   │   └── scheduler/
│   │       └── jobs.py              # Optional APScheduler checks (missed visits, deadline escalations)
│   └── tests/
│       ├── conftest.py
│       ├── test_sync_boundary.py
│       ├── test_verify_analytics.py
│       ├── test_verify_workflow.py
│       ├── test_prioritise.py
│       └── test_cases.py
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── index.html
    └── src/
        ├── api/                     # Typed fetch wrappers for backend endpoints
        ├── components/              # Reusable UI cards, badges, charts, audit timelines
        ├── pages/
        │   ├── OverviewPage.jsx     # Live computed summary across Verify, Prioritise, Act & Close
        │   ├── VerifyPage.jsx       # Centre quality profiles, statistical flags, visits, faults, corrections
        │   ├── PrioritisePage.jsx   # Urgent bypass banner + prioritised child follow-up worklist
        │   └── CasesPage.jsx        # Case management, assignments, referrals, escalations, audit log
        ├── App.jsx
        └── main.jsx
```

---

## 3. Phase-by-Phase Roadmap

### Phase 0 — Repository Documentation & Governance *(Completed)*
- Inspect `Poshan-verify-tech` repository.
- Create `AGENTS.md`, `README.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, and `.gitignore`.
- Establish architectural boundaries, 20 development rules, and handoff structure.
- **No application scaffolding yet.**

### Phase 1 — Project Scaffolding, Database Schema & Integration Boundary Skeleton
- Scaffold `sim_poshan_tracker/`, `backend/`, and `frontend/` minimal skeletons (keep `frontend/` minimal or ready for Vite without bloating dependencies).
- Define SQLAlchemy models for immutable raw measurements, corrections, verification entities, priority queues, cases, and audit logs.
- Define the Simulated Poshan Tracker API JSON contract and `backend/app/integrations/tracker_client.py` boundary.
- Add health-check endpoints and initial pytest configuration (`test_health`, schema creation tests).

### Phase 2 — Synthetic Data Generator & Simulated Poshan Tracker API
- Implement deterministic synthetic data generator (centres, children, longitudinal visits, missed SAM/MAM visits, urgent clinical alerts).
- Generate realistic synthetic measurement issues (terminal-digit preference, repeated values, implausible entries, abnormal centre distributions, equipment bias) while storing injected ground-truth labels **only inside the simulator's private evaluation manifest** (never exposed on the sync API).
- Build CLI/script to pre-generate the synthetic dataset once (Rule 19: never regenerate large datasets on routine app startup or unrelated tests).
- Add simulator API endpoints (`/api/sim/centres`, `/api/sim/children`, `/api/sim/measurements`, `/api/sim/alerts`) and `sync_service.py` in Poshan Verify.
- Verify with pytest tests that Poshan Verify syncs cleanly and never accesses hidden labels.

### Phase 3 — Layer 1 (VERIFY): Statistical Analytics & Explainable Centre Profiles
- Integrate verifiable published **WHO Child Growth Standards** LMS/SD reference tables in `backend/app/reference_data/` for anthropometric Z-scores (WAZ, HAZ, WHZ).
- Implement Layer 1 detectors in `verify_analytics.py` using Pandas, NumPy, SciPy, and scikit-learn:
  - Terminal-digit preference detection (chi-square / digit distribution checks).
  - Repeated measurement detection (exact duplicate rate / consecutive identical trajectories).
  - Anthropometric plausibility checks (WHO extreme Z-score cutoffs & impossible height shrinkage / extreme velocity).
  - Abnormal measurement distribution detection (variance/kurtosis/clustering checks).
  - Robust peer comparison (median + MAD / IQR across peer centres).
  - Explainable centre-level quality profiles (reason codes, plain-language explanations, non-punitive framing).
- Expose Verify analytics endpoints and test thoroughly with synthetic fixtures (without ever feeding injected labels to detectors).

### Phase 4 — Layer 1 (VERIFY): Supervisory Visits, Remeasurement, Equipment Faults & Audited Corrections
- Implement `verify_workflow.py` and routes:
  - Targeted supervisory visit scheduling (driven by quality profiles) + random baseline sampling.
  - Independent remeasurement recording linked to original measurements.
  - Equipment fault reporting (weighing scale, infantometer/stadiometer calibration/damage) linked to centres/visits.
  - Audited corrections workflow preserving original raw measurement values alongside correction history (`actor`, `role`, `reason`, `timestamp`).
- Verify immutability of original values and complete audit trail via pytest.

### Phase 5 — Layer 2 (PRIORITISE): Longitudinal Screening, Missed Visits & Urgent Bypass
- Implement `prioritise_service.py` and routes:
  - Longitudinal growth trend analysis (faltering velocity / downward Z-score crossings).
  - Growth concern screening (decision-support flags only — no automated diagnosis or prescription).
  - Tracking previously vulnerable SAM/MAM children who miss scheduled measurements.
  - **Urgent clinical bypass**: Urgent clinical alerts bypass the Layer 1 verification queue immediately and surface at top priority regardless of any pending data-quality flag.
  - Prioritised child follow-up worklist endpoint with transparent priority scoring breakdown.
- Verify urgent bypass, missed SAM/MAM detection, and zero-entitlement-blocking guarantees via pytest.

### Phase 6 — Layer 3 (ACT & CLOSE): Case Lifecycle, Deadlines, Escalation, Closure & Scheduler
- Implement `case_service.py` and routes:
  - Case creation from prioritised children or urgent alerts.
  - Responsible personnel assignment (role + assignee name/ID).
  - Programme-configurable deadlines (stored in config/DB settings, editable without code changes).
  - Assessment tracking, referral tracking (NRC/PHC/CHC), escalation workflow (manual & deadline-triggered), outcome documentation, follow-up verification, and closure.
  - Chronological immutable `CaseAuditLog` for every state transition.
  - Optional APScheduler job for periodic missed-visit and overdue-case escalation checks (disabled cleanly during unit tests unless explicitly invoked).
- Verify complete case lifecycle and audit history via pytest.

### Phase 7 — Frontend Application (React + Vite + Tailwind CSS v4 + Recharts + Lucide React)
- Build responsive, clean, accessible UI connected to live Flask endpoints (zero hardcoded stats or counts):
  - **Overview Dashboard**: Live counts, data-source indicator (explicitly marking Simulated Poshan Tracker synthetic data vs. WHO public standards), urgent alert indicators.
  - **Layer 1 — Verify View**: Explainable centre quality profiles, digit-heaping & distribution charts (Recharts), supervisory visit scheduler, remeasurement & equipment fault forms, audited correction history drawer.
  - **Layer 2 — Prioritise View**: Urgent clinical bypass section, prioritised child follow-up worklist, longitudinal child growth chart, missed SAM/MAM follow-up filter.
  - **Layer 3 — Act & Close View**: Case queue, assignment & configurable deadline badges, assessment/referral/escalation actions, closure & full audit timeline.

### Phase 8 — End-to-End Verification, Blind Detection Evaluation & Demo Readiness
- Write an offline evaluation script/test comparing Layer 1 detectors against the simulator's hidden ground-truth manifest *strictly post-hoc* (reporting real precision/recall/F1 observed on the synthetic benchmark — never fabricated).
- Run full backend pytest suite and frontend production build (`npm run build`).
- Finalize `README.md` demo walkthrough and `docs/PROGRESS.md` for presentation at Techfest IIT Bombay Round 2 Finals.
