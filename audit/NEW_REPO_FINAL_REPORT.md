# Poshan Verify — Consolidated Technical Audit Report

**Project:** Poshan Verify (Team Prism — PCCOE Pune | India @ 71/100 Challenge, Techfest IIT Bombay Round 2 Finals)  
**Repository:** `https://github.com/dyuthialva/Poshan-verify-tech.git`  
**Audited Revision:** Branch `main` @ `9bf81e9` (`Implement Phase 6, Phase 7, statistical evaluation and finals-ready demo`)  
**Audit Nature:** Read-only code, data, statistical, experimental, and safety audit (no source files modified).

---

## Executive Summary

Poshan Verify is a functional, offline-capable proof-of-concept (PoC) web application built with **Flask + SQLAlchemy + SQLite + Pandas/NumPy/SciPy** (`backend/`) and **React 19 + Vite + Tailwind CSS v4 + Recharts** (`frontend/`). It implements all three layers of the proposed decision-support loop:
1. **Verify (Layer 1):** Statistical screening of centre-level growth records across five active checks (half-kg rounding, consecutive unchanged weights with anti-double-counting, basic physical bounds + missingness, narrow weight dispersion, and positive age-adjusted median weight shift) plus robust median/MAD peer comparison and supervisory remeasurement logging without mutating raw measurements.
2. **Prioritise (Layer 2):** Independent child-level triage separating urgent clinical source alerts (`rank 0`, bypassing Layer 1 centre flags), missed current-month visits by baseline SAM/MAM children (`rank 1/2`), and two-consecutive-month weight declines (`rank 3`).
3. **Act & Close (Layer 3):** A strict case-management state machine (`FollowUpCase`, `Referral`, `CaseEvent`) enforcing personnel assignment, documented assessments, completed referral outcomes before closure, and an immutable chronological event timeline.

**Key Verification Findings:**
- All live dashboard numbers (`30` centres, `1,800` children, `10,800` slots, `10,545` observed, `255` missing, `1,734` Dec measured, `1 High / 6 Review / 23 Routine`, `100` prioritised children [`7` Urgent, `24` Missing, `74` Growth], `AWC-021` metrics, `SYN-CH-0703` trajectory) were **100% reproduced** from the underlying code (`synthetic_generator.py`, `quality_engine.py`, `workflow.py`) using Python 3.11.9.
- The 10-seed × 100-centre offline simulation (`backend/scripts/evaluate.py`) **reproduces `frontend/public/simulation/results.json` identically**: `Rule-based` achieves `99.5%` selection precision (`76.5%` simulated confirmation yield), `Combined` achieves `81.0%` (`65.0%` confirmed), and `Random` achieves `36.0%` (`28.0%` confirmed).
- **Critical Gaps Identified:** WHO Child Growth Standards (`WAZ`/`HAZ`/`WHZ`), terminal-digit `.0`–`.9` chi-square profiling, `APScheduler` escalation, `scikit-learn` Isolation Forest, user authentication/RBAC, and an `Exclusion` management UI/API are **not implemented** (`data/public/` is empty). Additionally, in this fresh clone without `backend/.venv` or `frontend/node_modules`, `pytest` and `npm run build/lint` could not execute without installing dependencies.

---

## 1. Architecture, Stack & Integration Boundary

- **Backend (`backend/app/`):** Application factory `create_app()` (`__init__.py`) initializes SQLite via `db.create_all()` and registers 5 Flask blueprints: `health_bp` (`/api/health`), `sync_bp` (`/api/sync*`), `quality_bp` (`/api/quality/*`), `mock_tracker_bp` (`/mock-tracker/*`), and `workflow.bp` (`/api/priorities`, `/api/cases*`, `/api/visits*`).
- **Database Schema (9 SQLite Tables):** `anganwadi_centres`, `children`, `measurements` (immutable original readings), `supervisory_visits`, `verification_records` (remeasurements & equipment faults), `follow_up_cases`, `referrals`, `sync_runs`, `exclusion`, and `case_event`.
- **Integration Boundary:** `sync_service.py` fetches data through `BasePoshanTrackerClient` (`tracker_client.py`). By default (`TRACKER_API_BASE_URL=""`), `LocalMockTrackerClient` queries `/mock-tracker/*` inside Flask via `test_client()`, reading CSVs from `MOCK_TRACKER_DATA_DIR` (`backend/instance/demo_source` in `demo.py`, or `data/synthetic/` in `run.py`). Ground-truth labels (`injected_error_labels.csv`) are written only to `data/evaluation/` (or `instance/demo_labels/`), never stored in SQLite and never imported by `quality_engine.py`.
- **Frontend (`frontend/src/`):** `App.jsx` (890 lines) provides `Overview`, `Verify`, `Prioritise`, and `Act & Close` via live `fetch("/api/...")` calls proxied by Vite (`5173 -> 5000`); `Evaluation.jsx` (129 lines) reads static `/simulation/results.json`. Six Phase-1 scaffolding files (`LandingPage.jsx`, `MainLayout.jsx`, `StatusBadge.jsx`, `useBackendHealth.js`, `healthService.js`, `apiClient.js`) remain unused.
- **Offline Capability:** 100% offline once `backend/.venv` and `frontend/node_modules` are installed.
- **Startup Commands (PowerShell):** Setup `python -m venv .venv`, install `requirements.txt`, run `.\.venv\Scripts\python.exe demo.py reset`, `npm ci` in `frontend/`; run `.\.venv\Scripts\python.exe demo.py` (port 5000) and `npm run dev` (port 5173).

---

## 2. Synthetic Dataset (`synthetic_generator.py`, `seed = 42`)

- **Scale & Coverage:** `30` centres (`AWC-001`..`AWC-030`), `1,800` children (`F`: 909, `M`: 891; baseline age 6–52 months, mean 28.88), `6` monthly slots (`2026-07-15` to `2026-12-15`) = `10,800` slots (`10,545` observed, `255` missing; Dec 2026: `1,734` measured, `66` missing).
- **Anthropometry & Vulnerability:** Synthetic quadratic baseline curves + linear/quadratic monthly gains (`DECLINING_GROWTH` loses `0.18–0.36 kg/month` in visits 3–6), `0.01 kg` weight precision (`N(0, 0.04)` noise). Baseline status: `1,485` `NORMAL`, `212` `MAM`, `103` `SAM`.
- **Centres & Injected Scenarios:** `AWC-001..020` (`NORMAL`), `AWC-021` (`MIXED_ERROR_DEMO`), `AWC-022/023` (`EXCESSIVE_ROUNDING`), `AWC-024` (`REPEATED_WEIGHTS`), `AWC-025/026` (`SCALE_BIAS_PLUS_0_3`), `AWC-027` (`UNUSUALLY_SIMILAR`), `AWC-028` (`MISSING_MEASUREMENTS`), `AWC-029` (`PREVIOUSLY_SAM_MAM`), `AWC-030` (`DECLINING_GROWTH`).
- **Urgent Alerts & Referrals:** `7` children carry `has_urgent_clinical_alert=True`, generating `7` `PENDING` tracker referrals in `referrals.csv`.

---

## 3. Layer 1 Statistical Engine & `AWC-021` Verification (`quality_engine.py`)

Five checks are evaluated per centre using configurable `QualityThresholds` (default values below):
1. **Half-kg Rounding:** Exact `.00`/`.50` kg fraction (`rounding_pct >= 40.0%` OR `Z_mod >= 4.0` & `>= 15.0%`). *(Full `.0`–`.9` chi-square profiling is NOT implemented.)*
2. **Repeated Weights:** Adjacent same-child identical weights (`prev_visit == visit_index - 1`, `|Δw| < 1e-6`, `comparable_pairs >= 5`; `>= 30.0%` OR `Z_mod >= 4.0` & `>= 15.0%`). **Anti-double-counting:** suppressed when `rounding_preference` is active and `non_rounded_repeated_pct < 10.0%`.
3. **Physical Plausibility & Missingness:** Rectangular bounds `1–60 kg`, `30–160 cm` (`invalid_or_negative_count > 0` triggers warning; **no WHO WAZ/HAZ/WHZ Z-scores**); missingness `>= 10.0%` OR (`Z_mod >= 4.0` & `>= 8.0%`).
4. **Narrow Dispersion:** `plausible_count >= 20` and raw `weight_std_kg < 1.70 kg` (`Z_mod <= -2.5` or `< peer_median - 0.5`).
5. **Positive Scale Shift:** Median residual vs global 6-month age-band medians `>= +0.28 kg` (`Z_mod >= 2.5`; one-sided so undernourished centres are not penalised).
- **Peer Modified Z-score:** $0.6745 \cdot (x - \text{median}_{\text{peer}}) / \text{MAD}_{\text{peer}}$, returning `None` if `peer_count < 3` or `MAD <= 1e-9`.

**`AWC-021` Verification & Priority Explanation:**
- `AWC-021` has `rounding_pct = 20.69%` (`72/348`, `z = 23.24`), `repeated_pct = 26.41%` (`75/284`, `z = 48.84`, `non_rounded_repeated_pct = 13.38%`), `missing_pct = 3.33%` (`12/360`, `z = 0.96`).
- `AWC-021` is the **sole `High priority` centre** (`2` independent warnings: `rounding_preference` + `repeated_weights`), whereas `AWC-022`/`023` (`70.03%`/`69.92%` rounding, `0.0%` non-rounded repeats) suppress repetition to stay `Review` (`1` warning), and `AWC-024` (`54.00%` repeated, `0%` rounding) has only `1` warning (`Review`).
- Tiny peer MADs (`repeated_pct` MAD = `0.355%`, `rounding_pct` MAD = `0.535%`) inflate displayed Z-scores (`48.84`, `85.44`, `101.26`), mitigated against false positives by the `15%`/`8%` minimum percentage floors (preventing `AWC-027` at `7.05%` repeated, `z = 12.06` from false-flagging).
- **Operational Visit Allocation (`workflow.py:generate`):** Creates up to `2` visits per click (`1` top-ranked `TARGETED` + `1` `RANDOM`), unlike the `20`-visit experimental budgets. `verify()` stores 1 weight remeasurement per visit in `VerificationRecord` and leaves `Measurement` immutable.

---

## 4. Layer 2 (`Prioritise`) & Layer 3 (`Act & Close`)

- **Layer 2 (`screening()`):** Surfaces **100** children (`Urgent`: **7**, `Missing`: **24** [10 SAM, 14 MAM], `Growth`: **74**, with **5** `Urgent + Growth` overlaps). Operates independently of Layer 1 flags.
- **`SYN-CH-0703` (`Neha Demo-0703`):** Baseline `SAM` in **Routine** centre `AWC-012`, carries synthetic `has_urgent_clinical_alert = True` (`rank = 0`, NOT an automated diagnosis) plus 4 consecutive monthly drops (`9.84 -> 9.56 -> 9.43 -> 9.21 -> 9.05 kg` after `9.76 kg` in July).
- **Layer 3 (`update()`):** Strict state machine supporting `Assign`, `Assessment`, `Refer`, `Outcome`, `Status`, `Close`. Rejects invalid transitions (`400`), requires `Assessment` + completed `notes` on all referrals before `Close`, logs immutable `CaseEvent` rows, and computes `overdue` relative to `today()` (`2026-12-31` in demo). **Why Overview shows `1/1` vs Act & Close `8/8`:** `demo.py reset` seeds 1 Closed + 1 Open overdue case without loading `referrals.csv`; clicking `"Sync Measurements"` imports 7 pending referrals dated `2026-12-15` from `demo_source/referrals.csv` (`1 + 7 = 8` open cases and `8` overdue referrals).

---

## 5. Scientific Evaluation & Scenario Analysis (`evaluate.py`)

Across `10` seeds × `100` centres (`30` children/centre, `0%` missingness, `400` affected centres: `89` rounding, `101` repetition, `112` +0.3 kg bias, `98` mixed; `200` visits/strategy):

| Method | Flagged Visits | Injected Hits | Confirmed Injected (`>=2/8` repeats `>=0.20 kg`) | Selection Precision (Yield/100) | Confirmation Yield / 100 | Recall (of 400) | Ordinary-Centre Visit Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Random** | 61 | 72 | 56 | 36.0% | 28.0% | 18.0% | 21.33% |
| **Rule-based (top 20)** | 200 | 199 | 153 | 99.5% | 76.5% | 49.75% | 0.17% |
| **Combined (15 + 5)** | 160 | 162 | 130 | 81.0% | 65.0% | 40.5% | 6.33% |

- **Scenario-Wise Findings:** `quality_engine.py` flagged `100%` of `rounding` (`89/89`), `repetition` (`101/101`), and `mixed` (`98/98`), `0.2%` of `ordinary` (`1/600`), and **`17.9%` (`20/112`) of `+0.30 kg` `bias`**. Under `Combined`, its `50` random slots visited `37` ordinary centres and caught **`3` unflagged `bias` centres** (`Rule-based`: `0` unflagged; total `bias` hits `10` vs `11`). Thus `Combined` provides non-zero discovery of unflagged bias at a cost of `-18.5 pp` selection yield, without proving optimality under a formal objective.
- **Confirmation Caveat:** Confirmation uses simulated noisy repeats around true `latent` weights (`>=2/8` differences `>=0.20 kg`), producing `11/600` (`1.8%`) false confirmations on `ordinary` centres.

---

## 6. Test, Build & Safety Verification

- **Safety/Privacy:** Synthetic-only data, no automated diagnosis, no worker scoring, no entitlement blocking, immutable raw measurements, urgent care bypass, gated referral closure—all enforced in code. Single-user unauthenticated PoC.
- **Test & Build Status in Current Clean Clone:**
  - `backend/tests/`: **19** tests authored (`test_health`: 4, `test_models_and_synthetic`: 4, `test_mock_tracker_and_sync`: 4, `test_quality_verify`: 6, `test_workflow`: 1); `python -m pytest -v` exited `1` (`No module named 'flask'` because `backend/.venv` is absent).
  - `frontend/`: **0** automated tests; `npm run lint` / `npm run build` exited `1` (`eslint` / `vite` absent because `node_modules` is absent).
  - **Direct Read-Only Python 3.11.9 Verification:** `quality_engine.py`, `synthetic_generator.py`, and `evaluate.py` executed cleanly and verified every figure in this report.

---

## 7. Complete Feature Classification Table

| Classification | Components / Features |
|---|---|
| **IMPLEMENTED AND TESTED** | • Deterministic synthetic dataset generator (`seed=42`, 30 centres, 1,800 children, isolated labels)<br>• Layer 1 statistical engine (`quality_engine.py`: rounding, repetition, anti-double-counting, bounds/missingness, weight SD, age-adjusted shift, median/MAD Z-scores)<br>• Layer 2 child screening logic (`Urgent` bypass, `Missing` SAM/MAM, `Growth` 2-month drop)<br>• Offline 10-seed × 100-centre benchmark (`evaluate.py` & static artifacts) |
| **IMPLEMENTED BUT NOT FULLY TESTED** | • Flask app factory, 9 SQLAlchemy models, JSON error handlers (19 backend tests written; blocked here by absent `.venv`)<br>• `/mock-tracker/*` & `/api/sync` (`HttpPoshanTrackerClient` untested)<br>• Layer 1 supervisory visits & single-weight remeasurement (`verify()`)<br>• Layer 3 case lifecycle, referral gating & `CaseEvent` timeline (1 E2E workflow test; edge cases partial)<br>• Dated `Exclusion` DB filtering (no API/UI)<br>• React 5-tab SPA (`App.jsx`, `Evaluation.jsx` — 0 frontend/E2E tests; `node_modules` absent) |
| **SIMULATED** | • All centres, children, measurements, urgent clinical alerts, tracker referrals, equipment notes, repeat readings |
| **PROPOSED** | • External live Poshan Tracker HTTP integration (`HttpPoshanTrackerClient`)<br>• Full `.0`–`.9` chi-square terminal-digit profiling & kurtosis/IQR spread |
| **MISSING** | • WHO Child Growth Standards LMS tables & WAZ/HAZ/WHZ scoring (`data/public/` empty)<br>• Automated deadline escalation (`APScheduler` / `ESCALATED` state) & notifications<br>• Authentication, RBAC, multi-remeasurement visits, height verification, `Exclusion` UI/API, human priority override, Isolation Forest |
| **BLOCKED** | • Live execution of Flask `pytest` suite & `npm run lint` / `npm run build` in current workspace until `.venv` and `node_modules` are installed |

---

## 8. Prioritised Recommended Changes (Do Not Implement During Audit)

1. **[P0] Demo Reset / Sync Alignment:** Either seed `referrals.csv` during `demo.py reset` or guard the live demo script against the `1 -> 8` open-case jump when clicking `"Sync Measurements"`.
2. **[P0] Environment Verification:** Install `backend/.venv` and `frontend/node_modules` on the presentation machine and execute `pytest -v`, `npm run lint`, `npm run build`, and `demo.py reset`.
3. **[P1] Statistical Readability & Evaluation Labels:** Add a MAD floor (or IQR alongside Z-score) to prevent `z = 101.26`-scale artifacts, and rename `Evaluation.jsx` headers to clearly distinguish *Selection Yield / Ordinary-Centre Visit Rate* from *Classifier Precision / Classifier FPR*.
4. **[P1] WHO Growth Standards Integration:** Populate `data/public/` with verifiable WHO LMS tables and compute WAZ/HAZ/WHZ for Layer 1 plausibility and Layer 2 screening.
5. **[P2] Workflow Completeness:** Allow multiple remeasurements + `verified_height_cm` per supervisory visit; add `facility_type` (`NRC`/`PHC`/`CHC`) in UI referral creation; add `Exclusion` management endpoints/UI.
6. **[P2] Code Hygiene:** Harmonise `FollowUpCase.status` casing across `sync_service.py`, `workflow.py`, and `models/case.py`; wire remaining `QualityThresholds` fields to `config.py`; remove the 6 orphaned Phase-1 frontend files.
7. **[P3] Test Coverage:** Add frontend component tests, `HttpPoshanTrackerClient` mock tests, and negative-path case transition tests.
