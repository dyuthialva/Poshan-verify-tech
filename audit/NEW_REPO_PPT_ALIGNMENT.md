# Poshan Verify — 11-Slide PPT Alignment & Claim Verification

All figures and technical claims below are verified directly against `Poshan-verify-tech` (`main` @ `9bf81e9`). Claims from the earlier `docs/IMPLEMENTATION_PLAN.md` / `AGENTS.md` Future Scope that are **not** implemented in code are explicitly flagged for removal or qualification.

---

## Slide-by-Slide Verification & Content Guide

### Slide 1: Introduction
- **Verified Claims:** Poshan Verify is a 3-layer decision-support and data-quality PoC (`Verify -> Prioritise -> Act & Close`) built by Team Prism (PCCOE Pune) for the India @ 71/100 Challenge, designed to complement Poshan Tracker on 100% synthetic child-level data.
- **Suggested Visual:** Clean 3-layer loop diagram + Overview screenshot (`30` centres, `1,800` children, `"Prototype • Synthetic child-level data"`).
- **Remove / Qualify:** Do not imply live government deployment or real beneficiary data.

### Slide 2: Problem Validation
- **Verified Claims:** Measurements in field monitoring can suffer from terminal-digit rounding (`.0`/`.5` kg), copied/repeated weights across months, uniform scale zero-offset bias (`+0.3 kg`), artificially compressed weight dispersion, and missed weighings for vulnerable SAM/MAM children—masking growth faltering and delaying follow-up.
- **Qualify:** State clearly that operational prevalence of these patterns in our PoC is **modelled synthetically** (`seed=42` demo and 10-seed simulation), not measured from private Poshan Tracker field logs. *(If citing external public literature/NFHS/CAG stats, explicitly label them as external public context, not repository outputs.)*

### Slide 3: Stakeholder Understanding
- **Verified Roles Supported in Code:**
  - **Supervisor / CDPO:** Reviews centre quality profiles (`Verify`), generates targeted + random supervisory visits, records independent remeasurements and equipment faults.
  - **AWW / ASHA / ANM:** Assigned to child follow-up cases (`Assign` role + person + deadline), records home/field assessments, facility referrals, and referral outcomes (`Act & Close`).
- **Remove / Qualify:** Qualify that multi-user login/RBAC and mobile push notifications are not yet built; the PoC operates as a unified single-user supervisor/coordinator console.

### Slide 4: Existing Ecosystem (Poshan Tracker Boundary)
- **Verified Claims:** Poshan Verify sits **alongside** Poshan Tracker via an abstract client boundary (`BasePoshanTrackerClient` -> `LocalMockTrackerClient` / `HttpPoshanTrackerClient` in `tracker_client.py`) and idempotent sync (`POST /api/sync` with deduplication and `SyncRun` tracking).
- **Difference from Earlier Proposal:** Originally proposed a separate standalone `sim_poshan_tracker/` Flask service; current implementation integrates `/mock-tracker/*` routes inside the same Flask app reading isolated CSVs, keeping the adapter swappable without changing business logic.
- **Remove / Qualify:** Explicitly state there is no live Poshan Tracker API connection.

### Slide 5: Solution Architecture
- **Verified Claims:**
  - **Backend:** Python / Flask / SQLAlchemy / SQLite (9 tables) + Pandas / NumPy / SciPy (`quality_engine.py`).
  - **Frontend:** React 19 + Vite + Tailwind CSS v4 + Recharts + Lucide React (`Overview`, `Verify`, `Prioritise`, `Act & Close`, `Evaluation`).
  - **Safety by Design:** Immutable raw `Measurement` table (remeasurements stored separately in `VerificationRecord`); urgent clinical alerts bypass Layer 1 verification; `CaseEvent` immutable audit trail; closure requires assessment + completed referral notes.
- **Difference from Earlier Proposal:** `APScheduler`, `scikit-learn` (Isolation Forest), and WHO LMS tables (`data/public/`) from the earlier proposal are **not** in the current build.

### Slide 6: Statistical Verification (Layer 1 — VERIFY)
- **Verified Algorithms & Figures (`quality_engine.py`, 30 demo centres, `seed=42`):**
  1. **Half-kg Rounding:** `.0`/`.5` kg frequency (`>=40%` or `Z_mod >= 4.0` with `>=15%`).
  2. **Repeated Consecutive Weights:** Identical adjacent monthly weights (`>=30%` or `Z_mod >= 4.0` with `>=15%`), with **anti-double-counting** (`non_rounded_repeated_pct < 10%` prevents rounding-induced repeats from double-triggering).
  3. **Basic Plausibility & Missingness:** Bounds `1–60 kg`, `30–160 cm`; missingness `>=10%` or (`Z_mod >= 4.0` & `>=8%`).
  4. **Narrow Dispersion:** `weight_std_kg < 1.70 kg` (`N >= 20`, peer `Z_mod <= -2.5` or `< median - 0.5`).
  5. **Positive Age-Adjusted Shift:** 6-month age-band median residual `>= +0.28 kg` (`Z_mod >= 2.5`) to screen positive scale calibration offsets without penalising undernourished centres.
  6. **Peer Modified Z-score:** $0.6745 \cdot (x - \text{median}) / \text{MAD}$ with zero-MAD (`<=1e-9`) and small-sample (`<3`) guards.
- **Verified Demo Example (`AWC-021`):** `High priority` (`2` warnings): Rounding `20.69%` (`72/348`, `z=23.24`) + Repeated `26.41%` (`75/284`, `z=48.84`, `13.38%` non-rounded); Missing `3.33%` (`z=0.96`). Meanwhile `AWC-022` (`70.03%` rounding) is `Review` (`1` warning) because `non_rounded_repeated_pct = 0.0%`.
- **Suggested Screenshot:** `/verify?id=21` showing `AWC-021` metrics, weight distribution chart, quality findings, and completed targeted check (`-0.3 kg` zero offset).
- **Remove / Qualify:** Do **not** claim chi-square `.0`–`.9` digit profiling, kurtosis/IQR, WHO WAZ/HAZ/WHZ Z-scores, or Isolation Forest.

### Slide 7: Scientific Validation (10-Seed Synthetic Benchmark)
- **Verified Setup (`evaluate.py`):** 10 seeds × 100 centres (30 children × 6 months, 60% ordinary, 10% each rounding / repetition / +0.3 kg bias / mixed), 20 visits/seed (`Rule-based`: top 20; `Combined`: top 15 + 5 random; `Random`: 20 random). Ground-truth labels never enter ranking.
- **Exact Verified Numbers (Pooled 200 visits/strategy across 1,000 centres, 400 affected):**
  - **Random:** `72` injected hits (**`36.0%`** selection precision), `56` confirmed (`28.0%` confirmation yield), `18.0%` recall, `21.33%` ordinary-centre visit rate.
  - **Rule-based:** `199` injected hits (**`99.5%`** selection precision), `153` confirmed (`76.5%` confirmation yield), `49.75%` recall, `0.17%` ordinary-centre visit rate.
  - **Combined (15+5):** `162` injected hits (**`81.0%`** selection precision), `130` confirmed (`65.0%` confirmation yield), `40.5%` recall, `6.33%` ordinary-centre visit rate.
- **Scenario-Wise Nuance (Audit Finding):** `scale_calibration_shift` flags `17.9%` (`20/112`) of `+0.3 kg` bias centres alone; `Combined`'s random slots caught `3` unflagged bias centres (`0` under `Rule-based`) while spending `37/50` random slots on ordinary centres.
- **Suggested Screenshot:** `/evaluation` bar chart + table.
- **Remove / Qualify:**
  - Qualify that confirmation (`>=2/8` repeat readings differing by `>=0.20 kg` from noisy `latent`) is a **simulated verification assumption**, not field accuracy.
  - Clarify that `"False positive rate"` (`6.33%` for `Combined`) reflects deliberate random baseline sampling of ordinary centres, not statistical classifier false alarms (`1/600 = 0.17%`).
  - Do **not** claim `Combined` is mathematically optimal or beats `Rule-based` on uniform bias overall (`10` vs `11` total bias centres reached).

### Slide 8: Prototype Demonstration (Layer 2 & Layer 3)
- **Verified Claims:**
  - **Overview:** `30` centres, `1,800` children, `1,734` measured in Dec (`96.33%`), `1` High / `6` Review / `23` Routine, `24` missing vulnerable children (`10` SAM, `14` MAM).
  - **Prioritise:** `100` concerns (`7` Urgent, `24` Missing, `74` Growth, with `5` Urgent+Growth overlap); `SYN-CH-0703` (`Neha Demo-0703`, Routine centre `AWC-012`) demonstrates urgent bypass + 4-month decline (`9.84 -> 9.05 kg`).
  - **Act & Close:** Complete workflow from `Create Case` -> `Assign` -> `Assessment` -> `Refer` -> `Outcome` -> gated `Close` + reverse-chronological `CaseEvent` timeline.
- **Suggested Screenshots:** `/prioritise` (`SYN-CH-0703` + Missing filter) and `/cases` (referral outcome gating + timeline).

### Slide 9: Implementation & Feasibility
- **Verified Claims:** Lightweight offline-capable stack (`Flask + SQLite + Pandas/NumPy/SciPy + React/Vite`), 7 environment-configurable thresholds (`config.py`), zero GPU or heavy ML dependencies, sub-second scoring on 1,800 children / 10,800 measurements.
- **Remove / Qualify:** Note that `backend/.venv` and `frontend/node_modules` are installed once offline-ready; current PoC is single-user without auth/RBAC.

### Slide 10: Scalability
- **Verified Claims:**
  - Architecture isolates tracker ingestion behind `BasePoshanTrackerClient` and executes vectorised Pandas/NumPy operations per centre in milliseconds (`1,000` simulated centres across 10 seeds evaluated in seconds).
  - Configurable thresholds allow adaptation across blocks/districts.
- **Qualify:** Current persistence uses single-file SQLite (`db.create_all()`) and loads all measurements into memory per `GET /api/quality/centres` call; block/state scale would require PostgreSQL, incremental/scheduled batch scoring, pagination, and auth.

### Slide 11: Impact & Conclusion
- **Verified Claims:** Demonstrates an ethical, non-punitive, safety-first verification loop: targets scarce supervisory visits (`99.5%` / `81.0%` selection yield vs `36.0%` random), protects urgent child care from verification delays, preserves raw data immutably, and enforces documented referral outcomes before case closure.
- **Next Steps (Honest Roadmap):** Integrate official WHO Child Growth Standards LMS tables into `data/public/`, add multi-reading visit confirmation, add RBAC/auth and automated escalation, and conduct supervised field validation with block CDPOs/supervisors.
