# Poshan Verify — Competition Demonstration Guide

All steps below use **only verified, currently working functionality** with `backend/demo.py` (`seed = 42`, `DEMO_DATE = 2026-12-31`).

---

## 0. Pre-Demo Checklist (Before Entering Room)

Run in PowerShell from `d:\Projects\Poshan-verify-tech`:
```powershell
# Stop any existing Flask process first, then reset cleanly:
cd backend
.\.venv\Scripts\python.exe demo.py reset
.\.venv\Scripts\python.exe demo.py
```
In a second PowerShell terminal:
```powershell
cd frontend
npm run dev
```
1. Open `http://localhost:5173` in Chrome/Edge.
2. **Verify initial Overview counts before starting:**
   - Total centres: **30** | Registered children: **1,800** | Children measured: **1,734**
   - High-priority centres: **1** | Pending visits: **1** | Missing vulnerable children: **24**
   - Open cases: **1** | Overdue referrals: **1**
3. **CRITICAL DEMO RULE:** Do **NOT** click `"Sync Measurements"` before the walkthrough unless you explicitly intend to demonstrate sync, because it imports 7 pre-existing synthetic referrals from `demo_source/referrals.csv` and immediately changes Open Cases / Overdue Referrals from `1 / 1` to `8 / 8`. Run sync only at the dedicated sync step (or during Q&A) and run `demo.py reset` afterwards.

---

## 1. 30-Second Presentation Demonstration

**Goal:** Show all 3 layers + scientific evaluation cleanly on one uninterrupted flow.

- **0–7s | Overview (`/`):**
  - Point to `"Prototype • Synthetic child-level data"` and `"Demo date · 2026-12-31"`.
  - Highlight the 8 live cards: `30` centres, `1,800` children (`1,734` measured in Dec), `1` High-priority centre, `24` missing vulnerable children, `1` open case / `1` overdue referral.
  - Click **`Pragati Demo AWC-021`** in **"Centres requiring attention"** (navigates to `/verify?id=21`).
- **7–15s | Verify (`/verify?id=21`):**
  - Point out **`AWC-021` (`High priority`)**: Rounding **`20.69%`** (`23.24 z`), Repeated **`26.41%`** (`48.84 z`), plain-English findings, and the completed targeted scale check (`-0.3 kg` zero offset) alongside the planned random visit.
  - Say: *"Statistical flags prompt supportive verification—never worker punishment—and original measurements remain unchanged."*
- **15–23s | Prioritise (`/prioritise`):**
  - Click **Prioritise** in sidebar. Point to the top **`Urgent`** item (**`Neha Demo-0703`**, `SYN-CH-0703`, `AWC-012`), noting urgent source alerts bypass centre verification (`AWC-012` is Routine).
  - Click the **`Missing · 24`** filter tab to show a previously SAM/MAM child who missed December's weighing, and point to the 6-month weight chart gap + **`Create Case`** button.
- **23–30s | Act & Close (`/cases`) & Evaluation (`/evaluation`):**
  - Click **Act & Close** (`Open · 1` / `Overdue · 1` seeded referral), showing why closure is disabled until referral outcomes and assessment are documented.
  - Click **Evaluation** (`/evaluation`), pointing to the bar chart: **`Rule-based` reaches 99.5% injected problems (76.5% independently confirmed)** vs **`36.0%` (`28.0%` confirmed) for `Random`**, with **`Combined` (`81.0%` / `65.0%`)** reserving 5 random checks per 20 visits.

---

## 2. 90-Second Jury Demonstration (Full End-to-End Live Workflow)

Use the seeded state (`demo.py reset`) at `http://localhost:5173`.

- **0–12s | Overview & Sync Architecture (`/`):**
  - Show the live Overview dashboard (`30` centres, `1,800` children, `1,734` measured, donut chart `1 / 6 / 23`, 6-month coverage line chart).
  - Briefly explain that Poshan Verify sits **alongside** Poshan Tracker via an isolated integration boundary (`/mock-tracker/*` -> `POST /api/sync`), using 100% synthetic data (`is_synthetic = True`) with ground-truth labels strictly isolated outside SQLite.
- **12–30s | Layer 1 — Verify (`/verify?id=21`):**
  - Open **`Pragati Demo AWC-021`** from Overview.
  - Walk through why `AWC-021` is `High priority` (2 independent warnings: `rounding_preference` at `20.69%` / `23.24 z` and `repeated_weights` at `26.41%` / `48.84 z` with `13.38%` non-rounded repeats) whereas `AWC-022` (`70.03%` rounding) is only `Review` thanks to anti-double-counting.
  - Scroll to **Supervisory visits**: show the completed `TARGETED` visit on `AWC-021` (`-0.3 kg` `"Scale zero offset observed"`) and the `PLANNED` `RANDOM` visit.
  - Optional live interaction (if time permits): click **`Generate supervisory visits`** (`+1 TARGETED` on `AWC-022` + `1 RANDOM`), pick a child weight, type an independent weight to show live `Difference · ... kg`, and click **`Save remeasurement`** (demonstrating original measurements stay immutable).
- **30–50s | Layer 2 — Prioritise (`/prioritise`):**
  - Point out the disclaimer banner: *"Urgent source alerts bypass centre verification. Growth changes prompt review only and do not establish a diagnosis."*
  - Inspect **`Neha Demo-0703` (`SYN-CH-0703`)** (`Urgent` + `Growth`, rank 0, at Routine centre `AWC-012`): walk through the 6-month weight drop (`9.76 -> 9.84 -> 9.56 -> 9.43 -> 9.21 -> 9.05 kg`).
  - Switch to **`Missing · 24`** tab -> select the first missing SAM child -> show the missing December point on the chart -> click **`Create Case`** (auto-navigates to `/cases?id=...`).
- **50–75s | Layer 3 — Act & Close (`/cases`):**
  - Show the newly created `Open` case (`Due 2027-01-02`, +2 days SLA for SAM).
  - Step 1 (**Assign**): Enter Role `ANM`, Person `Sector ANM`, keep/set deadline `2026-12-29` (or default), click **`Save assign`** (form auto-advances to `Assessment`).
  - Step 2 (**Assessment**): Enter `"Home visit completed; caregiver counselled"`, click **`Save assessment`** (auto-advances to `Refer`).
  - Step 3 (**Refer**): Enter Facility `"Sector PHC"`, Reason `"SAM missed-visit review"`, click **`Create referral`**. Point out **`Close case` button is now DISABLED** (`Closure requires an assessment and all referral outcomes`).
  - Step 4 (**Outcome**): Enter `"Child weighed at PHC; nutrition support restarted"`, click **`Save outcome`**.
  - Step 5 (**Close**): Now `Close case` unlocks -> enter `"Caregiver informed; follow-up documented"`, click **`Confirm closure`**. Show the complete reverse-chronological **`Case history`** (`CaseEvent` audit trail).
  - Click **`Overdue`** tab to show the seeded pending referral (`Sector PHC`) still awaiting outcome.
- **75–90s | Scientific Evaluation (`/evaluation`) & Sync:**
  - Open **Evaluation**: show the 10-seed × 100-centre bar chart and metrics table (`Random` vs `Rule-based` vs `Combined`), explaining the difference between selection yield (`99.5%` / `81.0%` / `36.0%`) and independent repeat confirmation (`76.5%` / `65.0%` / `28.0%`).
  - *(Optional finale if asked about Tracker Sync)*: Return to Overview and click **`Sync Measurements`** — explain that 10,830 existing records are deduplicated while 7 pre-existing urgent tracker referrals (`PENDING`) are imported into Act & Close (`Open cases: 8`, `Overdue referrals: 8`).

---

## 3. Strongest Three Technical Features to Highlight

1. **Anti-Double-Counting + Non-Punitive Layer 1 Statistical Engine (`quality_engine.py`):** Distinguishes genuine copied weights from rounding-induced repetition (`non_rounded_repeated_pct >= 10%`), guards against small-MAD artifacts with practical percentage floors (`15%`/`8%`), and frames outputs as supportive coaching rather than worker punishment.
2. **Clinical Safety & Separation of Concerns (`workflow.py`):** Urgent clinical alerts and vulnerable-child screening (`Prioritise`) bypass Layer 1 verification queues completely, original reported `Measurement` rows are never overwritten by `VerificationRecord`, and `Act & Close` enforces hard state-machine gates (assessment + completed referral notes required before closure).
3. **Strict Ground-Truth Isolation + Reproducible Synthetic Benchmark (`synthetic_generator.py` & `evaluate.py`):** Evaluation labels live strictly outside operational tables and detector inputs, verified across 10 seeds × 100 centres with both selection yield and simulated independent repeat confirmation.

---

## 4. Features to AVOID Demonstrating (Incomplete, Missing, or Risky)

- **Do NOT claim or demo WHO Z-scores (WAZ/HAZ/WHZ):** They are not implemented; only raw `1–60 kg` / `30–160 cm` bounds and raw kg trajectories exist.
- **Do NOT demo `HttpPoshanTrackerClient` or external Tracker API sync:** No external server exists; `TRACKER_API_BASE_URL` is empty.
- **Do NOT look for an `Exclusion` (`inactive`/`transfer`) editor or `ESCALATED` workflow in the UI:** Exclusions have no API/UI, and `ESCALATED` is not implemented.
- **Do NOT demo `Verify` height remeasurement or multiple remeasurements per visit:** Only 1 weight reading per visit is supported in UI/API.
- **Do NOT run `Sync Measurements` mid-demo without resetting afterwards** (or before showing the `1 / 1` seeded Overview counts), as it jumps Open Cases / Overdue Referrals to `8 / 8`.
- **Do NOT leave `/api/health` or `/api/sync/status` open as UI pages:** They are backend JSON endpoints only (not wired into the React UI).
