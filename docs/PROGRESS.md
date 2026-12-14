# Progress Tracker — Poshan Verify

> **Rule Reminder**: Update this file at the end of every implementation phase so any future coding session can resume seamlessly without losing context.

---

## Simplified Round 2 MVP Phase Checklist

*(Original detailed enterprise/WHO/APScheduler/external-HTTP-service items remain preserved in `AGENTS.md` under Future Scope.)*

- [x] **Phase 0 — Repository Inspection & Foundation Documentation**
  - [x] Inspect `https://github.com/dyuthialva/Poshan-verify-tech.git`
  - [x] Create `AGENTS.md`, `README.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/PROGRESS.md`, `.gitignore`

- [x] **Phase 1 — Project Scaffolding**
  - [x] Scaffold `backend/`, `frontend/`, and `data/` (`synthetic/`, `public/`, `evaluation/`)
  - [x] Implement Flask factory, SQLAlchemy + SQLite config, consistent JSON error handlers, and `GET /api/health`
  - [x] Implement React + Vite + Tailwind CSS v4 landing page calling `GET /api/health` via Vite proxy
  - [x] Verify `pytest`, `npm run build`, and live proxy communication

- [x] **Phase 2 — Database Models & Reproducible Synthetic Dataset**
  - [x] Add `pandas` and `numpy` to `backend/requirements.txt` and install into `backend\.venv`
  - [x] Create 7 SQLAlchemy models: `AnganwadiCentre`, `Child`, `Measurement`, `SupervisoryVisit`, `VerificationRecord`, `FollowUpCase`, `Referral`
  - [x] Build deterministic synthetic data generator (`seed = 42`) in `backend/app/integrations/synthetic_generator.py`
  - [x] Generate 30 centres, 60 children/centre (1,800 synthetic children), 6 months history (10,800 potential measurement slots: 10,545 recorded, 255 missing)
  - [x] Include all 8 scenarios + mixed-error demo centre `AWC-021`
  - [x] Isolate injected error labels in `data/evaluation/injected_error_labels.csv` (never stored in SQLite or `data/synthetic/`)
  - [x] Create CLI command `backend/scripts/init_synthetic_data.py`
  - [x] Run validation tests (`pytest`: 8 passed) and verify actual database counts

- [ ] **Phase 3 — Layer 1 MVP (Verify): Data Quality Analytics, Centre Profiles, Visits & Verification Records**
  - [ ] Implement statistical detectors (rounding/digit preference, repeated weights, systematic scale bias/peer anomalies, unusually similar values, missingness) without reading `data/evaluation/`
  - [ ] Build explainable non-punitive centre quality profiles API
  - [ ] Build supervisory visits & verification/remeasurement record APIs preserving original measurements
  - [ ] Add pytest tests for Layer 1 analytics and verification workflows

- [ ] **Phase 4 — Layer 2 & Layer 3 MVP (Prioritise, Act & Close)**
  - [ ] Implement longitudinal declining growth screening & missed SAM/MAM visit detection
  - [ ] Implement urgent clinical alert bypass (skips Layer 1 verification queue) & prioritised worklist API
  - [ ] Implement follow-up case creation, assignment, status updates, closure, and referral APIs
  - [ ] Add pytest tests for urgent bypass, prioritisation, cases, and referrals

- [ ] **Phase 5 — Frontend MVP Dashboard & End-to-End Evaluation**
  - [ ] Build multi-page React + Tailwind v4 + Recharts + Lucide UI connected to live Flask endpoints
  - [ ] Clearly display synthetic data disclaimers across UI
  - [ ] Run post-hoc blind evaluation against `data/evaluation/injected_error_labels.csv`
  - [ ] Verify full `pytest` suite and `npm run build`

---

## Latest Handoff

- **Date**: 2026-12-14
- **Completed Phase**: Phase 2 — Database Models & Reproducible Synthetic Dataset
- **What Was Built in Phase 2**:
  - **SQLAlchemy Models (`backend/app/models/`)**:
    - `centre.py`: `AnganwadiCentre`
    - `child.py`: `Child`
    - `measurement.py`: `Measurement` (original measurements preserved immutably; no error-injection columns)
    - `verification.py`: `SupervisoryVisit`, `VerificationRecord`
    - `case.py`: `FollowUpCase`, `Referral`
  - **Synthetic Generator (`backend/app/integrations/synthetic_generator.py`) & CLI (`backend/scripts/init_synthetic_data.py`)**:
    - Reproducible generation with `seed = 42` using Python, Pandas, and NumPy.
    - Operational files written to `data/synthetic/` (`centres.csv`, `children.csv`, `measurements.csv`) and seeded into `backend/instance/poshan_verify.db`.
    - Ground-truth injected error labels written **only** to `data/evaluation/injected_error_labels.csv` and `data/evaluation/generation_summary.json`.
- **Actual Record Counts Observed (Seed = 42)**:
  - `anganwadi_centres`: **30** (`AWC-001`..`AWC-030`)
  - `children`: **1,800** (`60` per centre; baseline `NORMAL`: 1,485, `MAM`: 212, `SAM`: 103; `urgent_clinical_alerts`: 7)
  - `measurements`: **10,800** potential slots across 6 months (`2026-07`..`2026-12`): **10,545** recorded, **255** missing.
  - `AWC-021` (mixed-error demo centre, 360 slots): `NORMAL`: 79, `EXCESSIVE_ROUNDING`: 63, `SCALE_BIAS_PLUS_0_3`: 60, `REPEATED_WEIGHT`: 40, `PREVIOUSLY_MAM`: 39, `UNUSUALLY_SIMILAR`: 32, `DECLINING_GROWTH`: 24, `MISSING_MEASUREMENT`: 12, `PREVIOUSLY_SAM`: 11.
- **Checks Run & Observed Results**:
  - `backend\.venv\Scripts\python.exe scripts\init_synthetic_data.py --reset` completed cleanly.
  - `backend\.venv\Scripts\python.exe -m pytest -v`: **8 passed in 1.38s** (`test_health.py`: 4 tests; `test_models_and_synthetic.py`: 4 tests covering all 7 tables, CRUD relationships, reproducibility, label isolation, and `AWC-021`).
- **Next Action (Phase 3)**:
  - Wait for explicit user prompt requesting Phase 3 (Layer 1 MVP analytics, centre quality profiles, supervisory visits, and verification records).
