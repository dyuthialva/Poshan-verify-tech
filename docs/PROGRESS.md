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
  - [x] Create core SQLAlchemy models: `AnganwadiCentre`, `Child`, `Measurement`, `SupervisoryVisit`, `VerificationRecord`, `FollowUpCase`, `Referral`
  - [x] Build deterministic synthetic data generator (`seed = 42`) in `backend/app/integrations/synthetic_generator.py`
  - [x] Generate 30 centres, 60 children/centre (1,800 synthetic children), 6 months history (10,800 potential measurement slots: 10,545 recorded, 255 missing)
  - [x] Include all 8 scenarios + mixed-error demo centre `AWC-021`
  - [x] Isolate injected error labels in `data/evaluation/injected_error_labels.csv` (never stored in SQLite or `data/synthetic/`)
  - [x] Create CLI command `backend/scripts/init_synthetic_data.py`

- [x] **Phase 3 — Simulated Poshan Tracker API & Sync Integration**
  - [x] Create mock provider (`backend/app/integrations/mock_tracker_provider.py`) and endpoints `GET /mock-tracker/centres`, `/children`, `/measurements`, `/referrals`
  - [x] Create swappable tracker boundary (`backend/app/integrations/tracker_client.py`: `BasePoshanTrackerClient`, `LocalMockTrackerClient`, `HttpPoshanTrackerClient`)
  - [x] Add `SyncRun` model and implement `POST /api/sync` and `GET /api/sync/status` with validation, deduplication, and sync timestamp tracking
  - [x] Verify sync import, duplicate prevention, validation, and `referrals.csv` generation

- [x] **Phase 4 — Layer 1: VERIFY (Statistical Verification Engine)**
  - [x] Install `scipy==1.17.1` and update `backend/requirements.txt`
  - [x] Implement `backend/app/analytics/quality_engine.py` (rounding detection, repeated measurements, basic plausibility/missingness, abnormal spread SD, median+MAD peer comparison with zero-MAD/small-sample guards)
  - [x] Implement explainable rule-based priority system (`Routine`, `Review`, `High priority`, `Insufficient data`) with configurable thresholds and anti-double-counting
  - [x] Implement `backend/app/services/quality_service.py` and `backend/app/routes/quality_routes.py`: `GET /api/quality/centres`, `GET /api/quality/centres/<centre_id>`, `GET /api/quality/summary`
  - [x] Add `backend/tests/test_quality_verify.py` (never accessing hidden evaluation labels) and inspect `AWC-021` calculated profile

- [x] **Phase 6 (includes Phase 5 visits) — Layer 1 Workflows + Layer 2 & Layer 3 MVP (Prioritise, Act & Close)**
  - [x] Supervisory visits & verification/remeasurement record APIs preserving original measurements
  - [x] Longitudinal declining growth screening & missed SAM/MAM visit detection
  - [x] Urgent clinical alert bypass (skips Layer 1 verification queue) & prioritised worklist API
  - [x] Follow-up case creation, assignment, status updates, closure, and referral APIs
  - [x] Add pytest tests for workflows, urgent bypass, prioritisation, cases, and referrals

- [x] **Phase 7 — Frontend MVP Dashboard & End-to-End Evaluation**
  - [x] Build multi-page React + Tailwind v4 + Recharts + Lucide UI connected to live Flask endpoints
  - [x] Clearly display synthetic data disclaimers across UI
  - [x] Evaluate 100 independently simulated centres over ten seeds with hidden scoring labels
  - [x] Verify full `pytest` suite and `npm run build`

---

## Phase 4 archive

- **Date**: 2026-12-14
- **Completed Phase**: Phase 4 — Layer 1: VERIFY (Statistical Verification Engine)
- **Files Added/Updated in Phase 3 & Phase 4**:
  - Phase 3: `backend/app/models/sync_run.py`, `backend/app/integrations/mock_tracker_provider.py`, `backend/app/integrations/tracker_client.py`, `backend/app/services/sync_service.py`, `backend/app/routes/mock_tracker_routes.py`, `backend/app/routes/sync_routes.py`, `backend/tests/test_mock_tracker_and_sync.py`.
  - Phase 4: `backend/requirements.txt` (`scipy>=1.13.0,<2.0`), `backend/app/config.py` (configurable quality thresholds), `backend/app/analytics/quality_engine.py`, `backend/app/services/quality_service.py`, `backend/app/routes/quality_routes.py`, `backend/tests/test_quality_verify.py`.
- **Calculated Quality Summary Observed Across 30 Centres (Live SQLite, Seed = 42)**:
  - `total_centres`: **30** (`High priority`: **1**, `Review`: **6**, `Routine`: **23**, `Insufficient data`: **0**)
  - `total_measurement_slots`: **10,800** (`10,545` recorded, `255` missing)
  - Peer benchmarks (median / MAD): `rounding_pct` `2.26% / 0.535`, `repeated_pct` `0.705% / 0.355`, `missing_pct` `1.94% / 0.975`, `weight_std_kg` `2.28 kg / 0.115`, `age_adjusted_weight_shift_kg` `-0.028 kg / 0.08`.
  - **`AWC-021` Calculated Profile**:
    - `priority`: **`High priority`** (`independent_warning_count: 2` — `rounding_preference`, `repeated_weights`)
    - Metrics: `72 of 348` measurements end in `.0` or `.5` kg (`20.7%`, peer modified Z `23.24`); `75 of 284` comparable weights unchanged (`26.4%`, peer modified Z `48.84`); `12 of 360` missing (`3.33%`).
    - Flagged centres (`Review`): `AWC-022` & `AWC-023` (`rounding_preference`, anti-double-counting avoided inflating rounding-induced repetition), `AWC-024` (`repeated_weights`), `AWC-026` (`scale_calibration_shift`), `AWC-027` (`narrow_distribution`), `AWC-028` (`missing_measurements`).
- **Checks Run & Observed Results**:
  - `backend\.venv\Scripts\python.exe -m pytest -v`: **18 passed in 3.46s** across `test_health.py` (4), `test_mock_tracker_and_sync.py` (4), `test_models_and_synthetic.py` (4), and `test_quality_verify.py` (6).

## Phase 6
Added priorities, cases, event history and visit endpoints. Active by default unless a dated exclusion applies. Two consecutive weight losses prompt review only. Tested missed measurement through closure and equipment reporting. 19 tests passed.

## Phase 7
Connected React Router views for Overview, Verify, Prioritise and Act & Close. Built and linted the frontend and exercised sync, visit generation, remeasurement and referral closure in Chromium. Synced pending referrals must not treat administrative notes as outcomes.

## Synthetic evaluation
The frozen default rules scored ten independent 100-centre simulations. Each method used 20 visits per seed. Random, rule-based and combined selection reached 72, 199 and 162 injected centres respectively out of 400 affected. Independent repeats confirmed discrepancies at 56, 153 and 130 of these. See frontend/public/simulation for JSON and CSV, Evaluation for the bar chart, and README for assumptions. These are synthetic selection results only.

## Latest handoff · 14 December 2026
- Completed the requested Phase 6, Phase 7, simulation and final review. Earlier roadmap numbering is historical.
- Start with README PowerShell instructions and docs/DEMO_GUIDE.md. Demo date is 31 December 2026. The reset command isolates the database, tracker CSVs and hidden labels under backend/instance.
- Verified Flask startup, SQLite initialisation, Vite proxy, synthetic sync, profile search, visit generation and remeasurement. Chromium covered the Missing filter through case creation, assignment, assessment, referral, outcome and closure. All five routes fit widths 1366, 1920 and 390. Reviewed the calculated evaluation table and chart. Reset afterwards.
- Backend pytest passed 19 tests. Frontend ESLint and production build passed. Checks ran on Linux with Python 3.12, Node 24 and Chromium. Windows commands were documented but not executed on Windows.
- Remaining limitations include simulated sources and outcomes, illustrative weight-only screening, database-managed exclusions, single-user operation and one verification record per visit. No live integration, authentication, scheduler, notifications, clinical validation or Isolation Forest.
