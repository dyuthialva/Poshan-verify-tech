# Poshan Verify — Scientific Evaluation & Experimental Results Audit

**Source Files Audited:**
- `backend/scripts/evaluate.py` (169 lines)
- `frontend/public/simulation/results.json` (552 lines)
- `frontend/public/simulation/summary.csv`
- `frontend/public/simulation/runs.csv`
- `frontend/src/Evaluation.jsx` (129 lines)

---

## 1. Exact Reproduction Verification

Running the exact unchanged code of `backend/scripts/evaluate.py` across `seed = 0..9` (`10` seeds × `100` centres/seed = `1,000` simulated centres, `30` children/centre × `6` monthly visits) **reproduces `frontend/public/simulation/summary.csv`, `runs.csv`, and `results.json` identically (`100%` exact match)**.

### Pooled Summary Table (10 Seeds, 1,000 Centres Total, 400 Injected-Problem Centres)
| Method | Visits | Flagged Visits | Injected Hits (`identified`) | Confirmed (`confirmed`) | Confirmed Injected (`confirmed_injected`) | Precision | Recall | False Positive Rate | Selection Yield / 100 | Confirmation Yield / 100 (`confirmed_injected / 200`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Random** | 200 | 61 | 72 | 59 | 56 | 36.0% | 18.0% | 21.33% | 36.0 | **28.0%** (56/200) |
| **Rule-based** | 200 | 200 | 199 | 153 | 153 | 99.5% | 49.75% | 0.17% | 99.5 | **76.5%** (153/200) |
| **Combined** | 200 | 160 | 162 | 130 | 130 | 81.0% | 40.5% | 6.33% | 81.0 | **65.0%** (130/200) |

### Per-Seed Variability Across Seeds `0..9` (Mean ± SD, [Min, Max])
- **Random:** Precision `0.3600 ± 0.0876` `[0.2000, 0.4500]`; Recall `0.1847 ± 0.0588` `[0.1000, 0.3000]`; Confirmed injected `5.60 ± 2.46` visits/seed.
- **Rule-based:** Precision `0.9950 ± 0.0158` `[0.9500, 1.0000]`; Recall `0.5065 ± 0.0747` `[0.4255, 0.6667]`; Confirmed injected `15.30 ± 1.57` visits/seed.
- **Combined:** Precision `0.8100 ± 0.0394` `[0.7500, 0.8500]`; Recall `0.4130 ± 0.0704` `[0.3617, 0.5667]`; Confirmed injected `13.00 ± 1.83` visits/seed.

---

## 2. Experimental Design & Population Generation (`evaluate.py`)

Note that `evaluate.py` uses its **own standalone simulation generator** (`population(seed)`), which differs substantially from `synthetic_generator.py` used in the live web app:
- **Scale:** 100 centres per seed (vs 30 in live demo), **30 children** per centre (vs 60 in live demo), 6 visits (`t = 0..5`), **0% missingness** (`is_missing = False` everywhere).
- **Prevalence & Anomaly Types:** Each centre is sampled independently with probabilities:
  - `ordinary`: **60%** (observed: 600 / 1,000)
  - `rounding`: **10%** (observed: 89 / 1,000) — 65% of readings per centre rounded to `.0`/`.5` kg (`g.random(age.shape) < 0.65`)
  - `repetition`: **10%** (observed: 101 / 1,000) — each visit `t=1..5` repeats previous weight with probability 48% (`g.random(30) < 0.48`)
  - `bias`: **10%** (observed: 112 / 1,000) — uniform `+0.30 kg` added to all weights
  - `mixed`: **10%** (observed: 98 / 1,000) — combines `+0.30 kg` bias, 65% rounding, AND 48% repetition simultaneously!
- **Latent & Observed Weights:**
  - `age`: `[6, 54]` at baseline + `0..5`
  - `latent = 6 + 0.18 * age + N(0, 0.8) + N(0, 0.08)`
  - `weights = round(latent + N(0, 0.07), 2)`
- **Frozen Thresholds:** Uses `QualityThresholds()` defaults verbatim (same thresholds as `quality_engine.py`, not tuned on `evaluate.py`, though both share the same author's synthetic assumptions).
- **Audit Budget & Strategies:** `CAPACITY = 20`, `TARGETED = 15`.
  - **Random:** First 20 of `rng.permutation(ids)`.
  - **Rule-based:** Top 20 ranked by `evaluate_all_centres` (`priority_rank`, `-independent_warning_count`, `centre_code`).
  - **Combined:** Top 15 ranked (`target = ids[:15]`) + first 5 from `draw` not in `target`.
- **Ground-Truth Separation:** `labels` and `checks` are never passed to `evaluate_all_centres()` (`select()` receives only `centres`, `observed`, `rng`).

---

## 3. Exact Metric Definitions, Formulas & Terminology Audit

In `evaluate.py:93-131`, let $P$ = total centres (`1,000`), $A = |\text{truth}|$ = injected-problem centres (`400`), $U = P - A$ = ordinary centres (`600`), $V = |\text{selected}|$ = visited centres (`200`), $F = |\text{flags}|$ = statistically flagged centres (`309`), and $C = \{i : \text{checks}[i] \ge 2\}$ = centres meeting simulated repeat-reading discrepancy criteria.

1. **Statistical Flags (`flagged`):** $|F| = 309 / 1,000$ (`30.9%`). (Classifier sensitivity across all 400 affected centres = `308/400 = 77.0%`; classifier false-positive rate across 600 ordinary centres = `1/600 = 0.17%`.)
2. **Flagged Visits (`flagged_visited`):** $|S \cap F|$ (Random: `61`, Rule-based: `200`, Combined: `160`).
3. **Affected Centres Selected / Injected Hits (`identified`):** $|S \cap \text{truth}|$ (Random: `72`, Rule-based: `199`, Combined: `162`).
4. **Confirmed Discrepancies:**
   - `confirmed` $= |S \cap C|$ (includes ordinary centres with random noise differences $\ge 0.20$ kg: Random `59`, Rule-based `153`, Combined `130`).
   - `confirmed_injected` $= |S \cap C \cap \text{truth}|$ (displayed on `Evaluation.jsx` as **"Confirmed¹"** and **"Also confirmed"**: Random `56`, Rule-based `153`, Combined `130`).
5. **Precision (Selection Yield / 100):**
   $$\text{precision} = \frac{|S \cap \text{truth}|}{|S|}, \qquad \text{yield\_per\_100} = 100 \times \text{precision}$$
   - **Terminology Audit:** `precision` and `yield_per_100` measure **audit-strategy selection precision (selection yield)** under the 20-visit budget, **not** the statistical classifier's precision across all 309 flagged centres (`308/309 = 99.68%`).
6. **Recall (Selection Coverage):**
   $$\text{recall} = \frac{|S \cap \text{truth}|}{|\text{truth}|}$$
   - Note: Bounded above by `CAPACITY / problems` ($\approx 20/40 = 50\%$ per seed!), NOT classifier recall (`308/400 = 77.0%`).
7. **False-Positive Rate (`false_positive_rate`):**
   $$\text{false\_positive\_rate} = \frac{|S| - |S \cap \text{truth}|}{|P| - |\text{truth}|} = \frac{|S \cap U|}{|U|}$$
   - **Terminology Audit (Important Caveat):** This measures the **fraction of all ordinary centres visited** (`Random`: `128/600 = 21.33%`, `Rule-based`: `1/600 = 0.17%`, `Combined`: `38/600 = 6.33%`). In `Combined`, 37 of the 38 ordinary-centre visits were **deliberate random baseline checks**, not statistical classifier false alarms (only 1 ordinary centre across all 1,000 centres was statistically misflagged). The UI text in `Evaluation.jsx:116-117` explicitly notes this (`"including deliberate random checks"`), though calling it `"False positive rate"` in the table header can mislead readers who assume it is the classifier's statistical FPR.
8. **Confirmation Yield vs Selection Yield:**
   - Selection yield (`yield_per_100`): Random `36.0%`, Rule-based `99.5%`, Combined `81.0%`.
   - Confirmation yield (`confirmed_injected / 200`): Random **`28.0%`** (`56/200`), Rule-based **`76.5%`** (`153/200`), Combined **`65.0%`** (`130/200`).
   - **Why they differ:** Not all injected anomalies change individual reading values by $\ge 0.20$ kg on at least 2 of 8 sampled children (notably `rounding` at `0.5 kg`, where max rounding error is `±0.25 kg` and ~65% of readings are rounded).

---

## 4. Independent Confirmation Methodology (`evaluate.py:51-53, 112`)

- **Code Implementation:**
  ```python
  sample = g.choice(30, 8, replace=False)
  repeat = latent[sample, -1] + g.normal(0, 0.05, 8)
  checks[i] = int((abs(weights[sample, -1] - repeat) >= 0.20).sum())
  confirmed = {i for i, n in checks.items() if n >= 2}
  ```
- **Mechanism:** For each centre `i`, 8 of 30 children in the final month (`t=5`) are drawn without replacement. Simulated independent repeat measurements add `N(0, 0.05)` kg noise around the true `latent` weight. A centre is "confirmed" if at least **2 of 8** readings differ from reported `weights[sample, -1]` by $\ge 0.20$ kg.
- **Key Findings:**
  - **Illustrative assumption, NOT a validated clinical/field protocol:** The parameters `8` readings, `0.20` kg cutoff, `2/8` threshold, and `N(0, 0.05)` noise are heuristic experimental assumptions, not derived from published field verification protocols.
  - **Evaluated on ordinary centres too:** Across 600 `ordinary` centres, **11 (`1.8%`)** met `checks >= 2` purely due to random measurement noise (`N(0, 0.07) - N(0, 0.05)` has SD `0.086 kg`, giving ~2% per-child exceedance probability and ~1.0%–1.8% binomial tail for $\ge 2/8$). In `Random` selection, `3` ordinary centres were false-confirmed (`confirmed = 59` vs `confirmed_injected = 56`).
  - **Confirmation relies on ground-truth `latent` weight:** In the real world, supervisors do not know `latent`—they observe another noisy field reading, and **repeated exact weights (`repetition`) are only caught if the child's true weight changed by $\ge 0.20$ kg since the copied reading!** (Confirmed in 76.2% of `repetition` centres.)

---

## 5. Scenario-Wise Performance & Systematic Bias Coverage (New Audit Computation)

Computed directly across all 10 seeds (`1,000` centres) from `evaluate.py`:

| Scenario | Total Centres ($N$) | Statistically Flagged ($N$, %) | Confirmed Overall ($N$, %) | Random: Selected / Confirmed (Recall) | Rule-based: Selected / Confirmed (Recall) | Combined: Selected / Confirmed (Recall) |
|---|---:|---:|---:|---|---|---|
| **`ordinary`** | 600 | 1 (`0.2%`) | 11 (`1.8%`) | 128 / 3 (`21.3%`) | 1 / 0 (`0.2%`) | 38 / 0 (`6.3%`) |
| **`rounding`** | 89 | 89 (`100.0%`) | 30 (`33.7%`) | 16 / 4 (`18.0%`) | 44 / 14 (`49.4%`) | 30 / 8 (`33.7%`) |
| **`repetition`** | 101 | 101 (`100.0%`) | 77 (`76.2%`) | 24 / 21 (`23.8%`) | 48 / 34 (`47.5%`) | 26 / 18 (`25.7%`) |
| **`bias` (+0.3 kg)** | 112 | **20 (`17.9%`)** | **112 (`100.0%`)** | **16 / 16 (`14.3%`)** | **11 / 11 (`9.8%`)** | **10 / 10 (`8.9%`)** |
| **`mixed`** | 98 | 98 (`100.0%`) | 96 (`98.0%`) | 16 / 15 (`16.3%`) | 96 / 94 (`98.0%`) | 96 / 94 (`98.0%`) |

*Note on scenarios NOT included in `evaluate.py` (though present in `synthetic_generator.py` or `AGENTS.md`):* `evaluate.py` does **not** include `UNUSUALLY_SIMILAR` (compressed variation alone), `MISSING_MEASUREMENTS`, coarse `0.1 kg` device precision, or legitimate stable growth cohorts.

### Critical Finding on Uniform `+0.30 kg` Systematic Scale Bias
1. **Low Statistical Detection Rate (`17.9%`):** Out of 112 `bias` centres, `scale_calibration_shift` (`shift >= 0.28 kg` & `z >= 2.5`) flagged only **20 (`17.9%`)** and **missed 92 (`82.1%`)**, because with 30 children per centre and `N(0, 0.8)` weight SD, sampling variability on the centre median (`SE ≈ 0.15 kg`) frequently keeps sample shift below `+0.28 kg` or `z < 2.5`.
2. **Does `Combined` Cover Uniform Bias Missed by `Rule-based`?**
   - **Rule-based (top 20):** Visited **11** `bias` centres — **all 11 were from the 20 statistically flagged `bias` centres** (`0` unflagged `bias` centres reached).
   - **Combined (top 15 + 5 random):** Visited **10** `bias` centres total — **5** in the top 15 targeted slots (all flagged) + **5** in the 5 random slots (**2 flagged + 3 unflagged `bias` centres**).
   - **Conclusion:** Combined auditing **does** provide non-zero discovery of unflagged uniform bias (**3 unflagged `bias` centres** found by its 50 random slots across 10 seeds), whereas pure Rule-based auditing has **0% coverage** of unflagged errors. However, at a 20-visit budget with 10% bias prevalence, giving up 5 targeted slots actually reduced total `bias` centres visited slightly (`10` vs `11`) and spent `37/50` (`74%`) of random slots on `ordinary` centres. **Thus, `evaluate.py` proves higher precision/confirmation yield for `Rule-based` (`99.5%` / `76.5%`) over `Combined` (`81.0%` / `65.0%`), and does NOT quantitatively prove `Combined` is optimal for uniform bias without a defined bias-discovery or deterrent objective.**
