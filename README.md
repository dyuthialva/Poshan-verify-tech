# Poshan Verify

> **India @ 71/100 Challenge — Techfest IIT Bombay (Round 2 Finals)**  
> **Team Prism** | Second-Year Computer Engineering, PCCOE Pune

Poshan Verify is a functional proof-of-concept (PoC) **decision-support and data-quality module** designed to work alongside the Government of India's existing **Poshan Tracker** infrastructure. It helps improve the reliability of child growth measurements, prioritise vulnerable children for timely care, and ensure documented follow-up of nutritional concerns.

**Prototype • Synthetic child-level data**

The demo runs on local Flask, SQLite and React. It uses a simulated tracker and a fixed review date of 31 December 2026. It makes no government requests, diagnoses or treatment recommendations. Follow the [75-second demonstration](docs/DEMO_GUIDE.md).

## Install once in PowerShell

Use Python 3.12 and Node.js 22.12+ or 24. Start at the repository root. Installation requires internet. The demo and evaluation run offline afterwards.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py reset
cd ..\frontend
npm ci
cd ..
```

## Start the demo

Open two PowerShell windows at the repository root. Start Flask in the first.

```powershell
cd backend
.\.venv\Scripts\python.exe demo.py
```

Start Vite in the second.

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173. Check http://127.0.0.1:5000/api/health for the database connection. Use Ctrl+C to stop each server. The ordinary development launcher, run.py, uses a different database and the current date.

## Reset for a new presentation

Stop Flask first. From the repository root run the following and refresh the browser.

```powershell
cd backend
.\.venv\Scripts\python.exe demo.py reset
.\.venv\Scripts\python.exe demo.py
```

This replaces only backend/instance/synthetic_demo.sqlite3 and refreshes its isolated demo_source and demo_labels files. It discards prior demo actions. It ignores DATABASE_URL and external tracker configuration. Seed 42 fixes the sample, selection and scenario. Record identifiers may vary. Sync imports source referrals and skips known measurements, so queue counts may change.

## Checks and optional evaluation

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\evaluate.py
cd ..\frontend
npm run lint
npm run build
```

Refresh Evaluation after regeneration. The app ships with [pooled CSV](frontend/public/simulation/summary.csv), [per-seed CSV](frontend/public/simulation/runs.csv) and [JSON including thresholds](frontend/public/simulation/results.json).

## What works

- **Verify** calculates quality profiles using half-kg rounding, adjacent unchanged weights, missingness, plausibility, spread and peer comparisons. Two independent warnings give high priority. A modified z-score uses 0.6745 times the deviation from the peer median divided by the median absolute deviation. Undefined comparisons are unavailable. Visits save one independent weight and optional equipment note without changing source measurements.
- **Prioritise** reviews six monthly slots. Two successive weight declines prompt review. A gap breaks the sequence. Previously vulnerable children use baseline SAM/MAM and a missed scheduled slot, with the 15th as fallback. Children default to active. Dated inactive, transfer and exception rows exclude missed visits. Urgent source alerts bypass centre checks. Concerns can overlap and remain visible while the underlying data persist.
- **Act & Close** records role, person, due date, assessment, referral, outcome, closure and event history. All non-closed cases count as open. Overdue means the deadline precedes the review date. Assessment and closure notes are required, plus completed outcomes for every referral.
- **REST** uses GET /api/priorities, GET and POST /api/cases, PATCH /api/cases/{id} with Assign, Assessment, Status, Refer, Outcome or Close actions, GET and POST /api/visits and POST /api/visits/{id}/verify. Existing health, sync, mock tracker and quality endpoints remain available.

## Synthetic evaluation

Each of ten seeds generates 100 independent centres of 30 children with six monthly records. Each centre has a 60% chance of ordinary measurements and 10% each of half-kg rounding, repeated readings, +0.3 kg offset or mixed errors. The quality engine sees only reported observations. Frozen default rules rank centres by priority, warning count and code. The simulation draws 20 random visits, takes the top 20, or takes the top 15 plus five random remaining centres. These budgets differ from the smaller interactive visit batches.

The selection metrics use hidden problem labels after ranking. Precision divides affected centres visited by visits, recall divides by affected centres and false-positive rate divides ordinary visits by ordinary centres. Yield is precision times 100. For random selection this false-positive rate measures ordinary-centre sampling. A separate check compares eight sampled final readings with independently noisy repeats at the same underlying weight. At least two absolute differences of 0.20 kg or more confirm a simulated discrepancy. The confirmed column includes ordinary centres with such differences. The confirmed_injected column counts only affected centres with a discrepancy. Strong injected patterns and this sampling model limit generalisation. These numbers do not estimate clinical or field accuracy.

## Scope and limitations

The tracker, children, equipment fault, personnel, deadlines, referrals and repeat readings are simulated. There is no real dispatch, clinical validation, WHO growth scoring, authentication, notification service, scheduler, live integration or Isolation Forest. Exclusions are supported as database records without an administrative editor. The single-user demonstration is intended for synthetic records only. See [progress](docs/PROGRESS.md).
