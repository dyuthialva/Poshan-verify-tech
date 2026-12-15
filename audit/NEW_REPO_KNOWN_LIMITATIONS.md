# Poshan Verify — Known Scientific, Clinical & Engineering Limitations

This document records every verified limitation found in the current `Poshan-verify-tech` codebase (`main` @ `9bf81e9`) so the team can qualify claims accurately during presentation and jury Q&A.

---

## 1. Dataset & Simulation Limitations

1. **100% Synthetic Data (`data/public/` is empty):**
   - No real Poshan Tracker records, real Anganwadi data, or real public WHO/NFHS reference tables are loaded anywhere in the system.
   - Weights and heights are generated from simple quadratic polynomials (`_baseline_anthropometry` in `synthetic_generator.py:67-82`, and linear `6 + 0.18 * age` in `evaluate.py:39`), not LMS growth curves.
2. **Overly Clean / Favourable Anomaly Injection:**
   - In `synthetic_generator.py` (`seed=42`), problem centres inject anomalies into 50%–90% of children (`AWC-022`: 70% rounding; `AWC-024`: 54% repeated), while routine centres have ~2.3% rounding and ~0.7% repetition.
   - In `evaluate.py`, `mixed` centres simultaneously combine `+0.30 kg` bias, `65%` rounding, AND `48%` repetition (`98/98` flagged, `94/98` confirmed), and `bias` centres have `+0.30 kg` applied to 100% of children. Real field errors are subtler, seasonal, and intertwined with scale wear, clothing weight, and age-heaping.
3. **Zero Missingness in Experimental Simulation (`evaluate.py`):**
   - `evaluate.py` sets `is_missing = False` for all `18,000` measurements per seed (`100 × 30 × 6`), so missingness (`Check 3b`) and missing-month breaks in repetition (`Check 2`) are never stress-tested in the 10-seed benchmark.
4. **Device Precision Assumptions:**
   - The rounding detector and thresholds (`peer_rounding_min_pct = 15.0%`, `rounding_threshold_pct = 40.0%`) assume `0.01 kg` digital scale precision (where random `.00`/`.50` occurrence is `2%`). On coarse `0.1 kg` mechanical or older digital scales, `.0` and `.5` occur `20%` of the time by chance alone, which would trigger false rounding warnings whenever `z >= 4.0`.
5. **Two Different Generators for Demo vs Experiment:**
   - The web app uses `synthetic_generator.py` (30 centres, 60 children/centre, 8 scenarios, missingness, SAM/MAM). The evaluation benchmark uses a separate generator in `evaluate.py` (100 centres, 30 children/centre, 5 scenarios, 0% missingness). Performance on the 30-centre demo configuration is not directly tested at 100-centre scale with missingness/narrow-SD scenarios.

---

## 2. Statistical & Experimental Limitations

6. **Threshold Calibration & Coupling (Shared Design Bias):**
   - While `evaluate.py` does not tune `QualityThresholds()` on its test seeds, both the thresholds in `quality_engine.py` and the synthetic error strengths in `evaluate.py` (`65%` rounding vs `40%` threshold, `48%` repetition vs `30%` threshold) were authored together. Thus, high precision/recall on synthetic data demonstrates internal consistency under assumed effect sizes, **not** external validity.
7. **Small-Sample & MAD-Collapse Artifacts:**
   - Because routine centres have tiny variance (`repeated_pct` MAD = `0.355%`, `rounding_pct` MAD = `0.535%`), modified Z-scores reach extreme values (`48.84`, `85.44`, `101.26`). Although `peer_*_min_pct` floors prevent false flags below `15%` (`8%` for missingness), the displayed Z-scores themselves are uncapped.
   - Conversely, in `evaluate.py` (`30` children/centre), `scale_calibration_shift` detects only **`17.9%` (`20/112`)** of uniform `+0.30 kg` bias centres because random sampling variability on 30-child medians (`SE ≈ 0.15 kg`) keeps most shifts below `+0.28 kg` or `z < 2.5`.
   - In `AWC-021`, high SAM/MAM prevalence pulls `age_adjusted_weight_shift_kg` to **`-0.390 kg`**, completely masking the `+0.30 kg` bias injected in 10 of its 60 children.
8. **Independent Confirmation Assumptions (`evaluate.py`):**
   - Confirmation (`>= 2` of `8` sampled final-month readings differing from `latent + N(0, 0.05)` by `>= 0.20 kg`) is an **illustrative simulation rule**, not a validated field protocol.
   - It compares noisy reported weights against `latent` (true underlying weight) plus `N(0, 0.05)`—something unavailable in real field audits—and produces a `1.8%` (`11/600`) false-confirmation rate on ordinary centres due to Gaussian tail noise.
9. **Terminology & Objective Limitations in Evaluation:**
   - `precision`, `recall`, and `false_positive_rate` in `evaluate.py` measure **20-visit audit-budget selection outcomes**, not statistical classifier ROC metrics. Calling ordinary-centre random checks `"false_positive_rate"` (`6.33%` for `Combined`) conflates deliberate random baseline sampling with classifier error.
   - `Combined` auditing (`15 targeted + 5 random`) is **not proven optimal** by `evaluate.py`: it trades 18.5 percentage points of selection yield (`99.5 -> 81.0`) and 11.5 percentage points of confirmation yield (`76.5% -> 65.0%`) for exploratory coverage (`3` unflagged `+0.30 kg` bias centres discovered across 10 seeds out of `92` unflagged bias centres). No formal multi-objective loss function is defined or optimised.
10. **Uncertain Sample Size & Seed Scope:**
    - `10` seeds (`seed = 0..9`) show noticeable per-seed variance (e.g., `Random` confirmed_injected ranges from `2` to `9` per 20 visits; `Rule-based` recall ranges from `42.55%` to `66.67%`). No confidence intervals or statistical significance tests are displayed in `Evaluation.jsx`.

---

## 3. Clinical & Operational Limitations

11. **No WHO Anthropometric Z-Scores (WAZ, HAZ, WHZ):**
    - Neither Layer 1 plausibility nor Layer 2 child screening computes WHO Z-scores. Layer 1 checks only `1–60 kg` and `30–160 cm`; Layer 2 checks only consecutive raw monthly weight declines (`delta < 0` twice in a row) and missed visits for baseline SAM/MAM children.
    - Consequence: Stunting (`HAZ`), wasting (`WHZ`), oedema, MUAC, and implausible height errors (e.g., child shrinking by 5 cm) are **not** detected.
12. **Weight-Only Declining Screening Edge Cases:**
    - Any 2 consecutive negative monthly deltas anywhere in the 6-month window flag `"Growth"` (`workflow.py:87-91`), even if the child subsequently recovered weight in the latest month.
    - Conversely, alternating decline-flat-decline or sharp 1-month drops (`-0.8 kg` followed by missing month) do **not** trigger `"Growth"`.
13. **No Field Validation or Stakeholder Testing:**
    - No Anganwadi workers, Supervisors, ANMs, or CDPOs have validated the UI, thresholds, workloads, or referral workflows in field conditions.

---

## 4. Engineering & Security Limitations

14. **No Authentication, Authorization, or Audit Actor Identity:**
    - Zero login, session management, or RBAC. `verified_by` is unused/null on `VerificationRecord`, `supervisor_name` is hardcoded to `"Sector supervisor"`, and `CaseEvent` does not record which authenticated user performed an action.
15. **No Automated Escalation or Notifications:**
    - `APScheduler` is not installed; `"ESCALATED"` status cannot be reached; overdue cases/referrals are computed passively on `GET /api/cases` without alerts or SMS/push integration.
16. **Single Remeasurement & Weight-Only Verification:**
    - `SupervisoryVisit` closes (`COMPLETED`) after **1** remeasurement (`workflow.py:365`), preventing multi-child sample audits per visit (contrast with the `8` repeat readings assumed in `evaluate.py`). `verified_height_cm` and `correction_reason` are never written by `verify()`.
17. **Demo Sync Behaviour & No Exclusion Editor:**
    - Clicking `"Sync Measurements"` after `demo.py reset` imports 7 pending referrals (`Open cases`: `1 -> 8`, `Overdue referrals`: `1 -> 8`).
    - `Exclusion` (`inactive`, `transfer`, `exception`) has no REST API or UI editor.
18. **Zero Frontend & E2E Automated Tests:**
    - `frontend/` has no unit or Playwright/Cypress tests; `backend/` tests currently cannot run in this fresh environment until `.venv` is created.

---

## 5. What the Experiments Support vs Do Not Support

- **Supported Claims:**
  - On synthetic cohorts with `0.01 kg` scale precision and injected `65%` half-kg rounding / `48%` exact repetition / combined mixed anomalies, the frozen Layer 1 statistical engine cleanly separates affected centres from ordinary centres (`308/400` affected flagged, `1/600` ordinary misflagged) without accessing ground-truth labels.
  - Under a fixed 20% audit visit budget (`20/100` centres), `Rule-based` targeting yields `2.76×` higher selection precision (`99.5%` vs `36.0%`) and `2.73×` higher simulated confirmation yield (`76.5%` vs `28.0%`) than `Random` selection.
  - Adding 5 random slots (`Combined`) preserves `81.0%` selection yield (`65.0%` confirmation yield) while providing non-zero random exposure to unflagged uniform bias (`3` unflagged `+0.30 kg` centres discovered vs `0` under pure `Rule-based`).
- **Unsupported Claims (Must NOT Be Made):**
  - Do **not** claim real-world field accuracy, clinical sensitivity/specificity, or WHO standard compliance.
  - Do **not** claim that `Combined` auditing outperforms `Rule-based` on uniform bias overall (total `bias` hits were `10` vs `11`) or that `15+5` is mathematically optimal.
  - Do **not** claim automated diagnosis, live Poshan Tracker integration, or Isolation Forest ML detection.
