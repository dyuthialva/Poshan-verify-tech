# Poshan Verify — Technical Jury Questions & Verified Answers (34 Q&As)

Every answer below is strictly grounded in the audited source code (`Poshan-verify-tech`, `main` @ `9bf81e9`).

---

### A. Purpose, Ecosystem & Architecture

**Q1. Why is Poshan Verify necessary when Poshan Tracker already collects growth data?**  
Poshan Tracker is a beneficiary-tracking and reporting platform, whereas Poshan Verify adds an analytical data-quality and follow-up assurance layer alongside it. Our PoC screens for measurement patterns (half-kg rounding, consecutive unchanged weights, missingness, compressed dispersion, positive scale shifts), prioritises vulnerable/declining children independently, and enforces documented referral outcomes before closing cases.

**Q2. How does Poshan Verify differ from Poshan Tracker technically?**  
Poshan Tracker stores submitted records; Poshan Verify does not replace it and never mutates original measurements (`Measurement` table stays immutable). Instead, `tracker_client.py` (`BasePoshanTrackerClient`) syncs records idempotently into Poshan Verify's analytical layer (`quality_engine.py`), supervisory verification log (`VerificationRecord`), and case-tracking state machine (`FollowUpCase`, `Referral`, `CaseEvent`).

**Q3. Are you connected to live government Poshan Tracker APIs?**  
No. We have no authorised access to live government APIs or beneficiary records. All operational data is 100% synthetic (`SYNTHETIC_POSHAN_DEMO`, `is_synthetic=True`), served through local `/mock-tracker/*` endpoints (`LocalMockTrackerClient`), while `HttpPoshanTrackerClient` provides a swappable interface for future authorised integration.

**Q4. Can this run completely offline during a field or jury demo?**  
Yes. Once `backend/.venv` and `frontend/node_modules` are installed, both Flask (`SQLite`) and Vite/React (including `/evaluation` static artifacts) run 100% offline with zero external API calls.

**Q5. Why didn't you use an external standalone simulator process as originally planned?**  
For Round 2 demo reliability on a single laptop, `/mock-tracker/*` routes are registered inside the Flask app (`mock_tracker_routes.py`) and called over the HTTP contract via `LocalMockTrackerClient`, reading from isolated CSV directories (`data/synthetic/` or `instance/demo_source/`). Replacing it with an external HTTP server requires only setting `TRACKER_API_BASE_URL` in config.

---

### B. Statistical Verification Engine & `AWC-021`

**Q6. Why use interpretable statistical rules and median/MAD instead of black-box machine learning like Isolation Forest?**  
Supervisors and CDPOs need transparent, actionable explanations (e.g., *"72 of 348 measurements end in .0 or .5 kg (20.7%)"*) to coach workers or calibrate scales. `quality_engine.py` uses deterministic rules plus robust median/MAD peer comparison (`0.6745 * (x - median) / MAD`), which avoids black-box opacity, requires no training labels, and runs in milliseconds without `scikit-learn`.

**Q7. How does half-kg rounding detection work, and does it check all `.0`–`.9` digits?**  
`_is_half_kg_rounded()` checks `abs(2 * round(w, 2) - round(2 * round(w, 2))) < 1e-6`, measuring exact `.00`/`.50` kg endings across all pooled historical plausible measurements. Full `.0`–`.9` chi-square digit profiling is proposed for future scope, not implemented in the current engine.

**Q8. How are repeated measurements detected, and how do you handle missing months?**  
`quality_engine.py` sorts each centre's plausible records by `(child_id, visit_index)` and pairs only strictly adjacent visits (`prev_visit == visit_index - 1`). A missing or invalid month breaks the pair—no values are carried forward across gaps. Pairs with `|w_t - w_{t-1}| < 1e-6` count as repeated (requiring `comparable_pairs >= 5`).

**Q9. How do you prevent rounding from double-triggering the repetition warning?**  
In `quality_engine.py:336-341`, if `rounding_preference` is already flagged AND `non_rounded_repeated_pct < 10.0%`, repetition is treated as rounding-induced (`"not counted as a separate warning"`). That is why `AWC-022` (`70.03%` rounding, `42.91%` repeated, `0.00%` non-rounded repeats) receives `Review` (`1` warning) instead of `High priority`.

**Q10. Why is `AWC-021` `High priority` when `AWC-022` has 70% rounding and `AWC-024` has 54% repeated weights?**  
Priority requires `>= 2` **independent** warnings (`High priority`), `1` warning (`Review`), or `0` (`Routine`). `AWC-021` triggers **two** independent warnings via peer comparison: `rounding_preference` (`20.69% >= 15%`, `z = 23.24 >= 4.0`) AND `repeated_weights` (`26.41% >= 15%`, `z = 48.84 >= 4.0`) because its `non_rounded_repeated_pct` is `13.38% >= 10.0%`, bypassing the anti-double-counting guard. Meanwhile `AWC-022` suppresses repetition (`0.0%` non-rounded), and `AWC-024` has only repetition (`0.0%` rounding).

**Q11. Why are modified Z-scores on `AWC-021` and `AWC-024` so large (`48.84`, `101.26`)?**  
Because 20+ routine centres cluster tightly (`repeated_pct` median `0.705%`, MAD `0.355%`; `rounding_pct` median `2.26%`, MAD `0.535%`), dividing by a small MAD (`0.355%`) amplifies deviations. We prevent small-MAD false alarms using `mad <= 1e-9 -> None` and practical percentage floors (`peer_rounding_min_pct = 15%`, `peer_repetition_min_pct = 15%`, `peer_missing_min_pct = 8%`), which blocked `AWC-027` (`7.05%` repeated, `z = 12.06`) from false-flagging. Adding a MAD floor for display readability is a top post-audit recommendation.

**Q12. Are WHO Child Growth Standards (WAZ, HAZ, WHZ) implemented?**  
No—not in the current MVP. `quality_engine.py` uses basic physical plausibility bounds (`1.0–60.0 kg`, `30.0–160.0 cm`), and `data/public/` is currently empty. Integrating published WHO LMS tables is an explicit next step.

**Q13. How does `quality_engine.py` check distribution spread and scale bias?**  
Distribution spread flags `weight_std_kg < 1.70 kg` (`plausible_count >= 20` and `std_z <= -2.5` or `< peer_median - 0.5`). Scale shift computes each centre's median residual relative to global 6-month age-band medians and flags **positive** shifts `>= +0.28 kg` (`shift_z >= 2.5`)—staying one-sided so genuinely undernourished centres like `AWC-029` (`shift = -0.53 kg`) are never falsely flagged as broken scales.

**Q14. Why wasn't uniform `+0.30 kg` scale bias detected on `AWC-025` or `AWC-021`?**  
On `AWC-025`, random baseline weight variation (`SD 0.45 kg`) kept its sample age-adjusted median shift at `+0.180 kg < 0.28 kg`. On `AWC-021`, 14/60 children had baseline SAM/MAM (`-1.15` to `-1.95 kg`) and declining growth, pulling the centre's overall median shift to `-0.390 kg` and masking the `+0.30 kg` bias injected into 10 children.

---

### C. Hybrid Auditing & Scientific Evaluation

**Q15. Why does `Verify` generate 2 visits while `Evaluation` uses 20 visits (`15 + 5`)?**  
In the interactive UI (`workflow.py:generate`), clicking `"Generate supervisory visits"` adds a small batch (`1 TARGETED` + `1 RANDOM`) so a presenter can inspect and complete a visit live. In the 100-centre offline simulation (`evaluate.py`), each strategy receives a uniform 20-visit budget (`20%` of 100 centres): `20` random, `20` top-ranked (`Rule-based`), or `15` top-ranked + `5` random (`Combined`).

**Q16. Why did `Rule-based` outperform `Combined` in selection yield (`99.5%` vs `81.0%`)?**  
Because `Rule-based` spends all 20 visits on statistically flagged centres (which had `308/309 = 99.68%` classifier precision in `evaluate.py`), hitting `199/200` injected centres (`76.5%` confirmed). `Combined` deliberately reserves `5` of `20` visits (`25%`) for un-targeted random selection—spending `37/50` random slots on `ordinary` centres—which lowers immediate yield to `81.0%` (`65.0%` confirmed).

**Q17. Then why propose `Combined` auditing at all?**  
Pure `Rule-based` auditing has **zero visibility (`0%`)** into unflagged centres, creating blind spots for errors that fall below statistical thresholds—such as uniform `+0.30 kg` scale bias, where `scale_calibration_shift` flagged only **`20/112` (`17.9%`)** of affected centres. Across our 10 seeds, `Combined`'s random slots caught `3` unflagged `+0.30 kg` bias centres that `Rule-based` could never reach (while total bias hits were `10` vs `11` because `Combined` yielded `5` targeted slots). Random checks also discourage gaming statistical rules, though `evaluate.py` does not prove `15+5` is optimal.

**Q18. Is uniform `+0.30 kg` bias actually detected by `Combined` or `quality_engine`?**  
Partially: `scale_calibration_shift` detects `17.9%` (`20/112`) in `evaluate.py` (30 children/centre) and `1/2` pure-bias centres (`AWC-026`, 60 children/centre) in the 30-centre demo. Because small-sample median noise masks `+0.30 kg` shifts in most 30-child centres, independent physical calibration checks via random sampling remain necessary.

**Q19. What does `"False positive rate"` (`6.33%` for `Combined`, `21.33%` for `Random`) mean in your Evaluation table?**  
In `evaluate.py`, `false_positive_rate = (visited - identified) / (population - problems)` measures the **share of ordinary centres visited** under each 20-visit strategy—including deliberate random checks. The **statistical classifier's** false-positive rate across all 1,000 centres was only **`1/600 = 0.17%`**.

**Q20. Why do you simulate independent confirmation (`>=2/8` readings `>=0.20 kg`) instead of stopping at flags?**  
Statistical flags indicate *patterns*, not confirmed ground-truth errors (e.g., half-kg rounding could reflect coarse scale precision, or repetition could reflect stable growth). In `evaluate.py`, confirmation checks whether 8 sampled final readings differ from noisy independent repeat measurements (`latent + N(0, 0.05)`) by `>=0.20 kg` at least twice—dropping yield from `99.5%` flagged-hits to `76.5%` confirmed (`Rule-based`), and `81.0%` to `65.0%` (`Combined`). Note that this `2/8` rule is an illustrative experimental assumption, not a validated field protocol.

**Q21. Can `Evaluation` produce false confirmations on ordinary centres?**  
Yes. Because both reported weights (`N(0, 0.07)`) and repeat checks (`N(0, 0.05)`) include random measurement noise, `11/600` (`1.8%`) ordinary centres met `checks >= 2` by chance (`3` of which were sampled by `Random` selection: `confirmed=59` vs `confirmed_injected=56`).

---

### D. Child Prioritisation, Referrals & Safety

**Q22. How are missing vulnerable children identified, and how are transfers/migrations handled?**  
`screening()` in `workflow.py` identifies children with `baseline_nutrition_status in ("SAM", "MAM")` whose current month (`2026-12`) measurement is missing (`previous is None` and `scheduled_date <= today()`), yielding **24** children (`10` SAM, `14` MAM). Dated `Exclusion` rows (`inactive`, `transfer`, `exception`) exclude a child during active dates; this works in DB/tests, though no UI editor exists yet.

**Q23. How does declining growth detection work, and what happens across a missing month?**  
`screening()` checks consecutive observed monthly weights across the 6-month window. If `delta < 0` in at least 2 consecutive monthly intervals (`drops >= 2`), it flags `"Growth"`. Any missing month sets `previous = None` and resets `drops = 0`, so a gap breaks the streak rather than interpolating across missing months.

**Q24. Explain `SYN-CH-0703` (`Neha Demo-0703`). Is her `"Urgent"` flag an automated diagnosis?**  
No. `SYN-CH-0703` (age 30m at baseline, baseline `SAM`, at **Routine** centre `AWC-012`) carries a pre-existing `has_urgent_clinical_alert = True` from the synthetic source, PLUS 4 consecutive monthly weight drops (`9.84 -> 9.56 -> 9.43 -> 9.21 -> 9.05 kg`). Poshan Verify never generates a clinical diagnosis; it surfaces source alerts immediately (`rank = 0`) and flags consecutive weight declines for human review.

**Q25. How do you guarantee data-quality flags never delay urgent child care?**  
Layer 2 (`screening()`) reads `Child` and `Measurement` directly and never queries `quality_engine.py` or `SupervisoryVisit`. For example, `SYN-CH-1250` and `SYN-CH-1251` reside in `High priority` centre `AWC-021` yet surface immediately at `rank = 0` (`Urgent`, `bypassed_verification = True`, SLA `0` days), as do urgent children in Routine centres (`AWC-012`, `014`, `030`).

**Q26. How does `Act & Close` enforce referral accountability?**  
`workflow.py:update()` enforces a strict state machine: a case cannot transition to `"Closed"` if any linked `Referral` has `status != "COMPLETED"` or empty `notes` (`"Document referral outcome first"`), nor without at least one `"Assessment"` `CaseEvent` (`"Record assessment first"`). Direct `Status="Closed"` transitions are rejected with HTTP `400`.

**Q27. Why did `Overview` show 1 open case / 1 overdue referral initially, while `Act & Close` showed 8 after clicking Sync?**  
`demo.py reset` seeds 2 cases (1 Closed, 1 Open overdue referral) without loading `referrals.csv`. Clicking `"Sync Measurements"` imports the 7 pre-existing `PENDING` referrals (dated `2026-12-15`) from `demo_source/referrals.csv`, creating 7 new overdue `Referred` cases (`1 + 7 = 8`).

**Q28. Are original measurements ever overwritten when a supervisor records a discrepancy?**  
Never. `Measurement` rows remain untouched. `verify()` appends a new `VerificationRecord` storing both `original_weight_kg` and `verified_weight_kg`, signed difference, and optional equipment issue note.

---

### E. Limitations, Privacy, Integration & Pilot Feasibility

**Q29. Does Poshan Verify score or penalise Anganwadi workers?**  
No. `quality_engine.py` computes centre-level profiles with supportive recommendations (e.g., *"Provide supportive coaching on reading exact 0.1 kg scale decimals"*, *"Verify weighing scale zeroing"*), and there is no worker ID or punitive rating anywhere in the schema.

**Q30. What are the biggest limitations of your synthetic dataset and evaluation?**  
(1) Weights/heights use synthetic polynomials rather than WHO LMS tables; (2) `evaluate.py` has 0% missingness and strong injected effect sizes (`65%` rounding, `48%` repetition) coupled with `0.01 kg` scale precision; (3) `evaluate.py` confirmation assumes access to `latent` + `N(0, 0.05)` repeats; (4) no field validation with real AWCs has been conducted yet.

**Q31. How would Poshan Verify integrate with real Poshan Tracker in a pilot?**  
By implementing a read-only authenticated client subclassing `BasePoshanTrackerClient` (or configuring `HttpPoshanTrackerClient` with authorised token/gateway support), ingesting anonymised or role-scoped centre/child/measurement payloads via `POST /api/sync` without modifying upstream Poshan Tracker records.

**Q32. What happens to privacy and security before a real-world pilot?**  
Currently the PoC is unauthenticated single-user SQLite with synthetic data only. Before any pilot with real child data, it requires OAuth/SSO authentication, role-based access control (AWW/ANM/Supervisor/CDPO), TLS, encrypted database storage, PII minimisation/tokenised child IDs, and formal government data-governance approval.

**Q33. Can this scale from 30 centres to a district or state?**  
Statistically, yes—evaluating 1,000 centres × 30 children × 6 months runs in seconds in Pandas/NumPy. Engineering-wise, moving beyond a single block requires migrating SQLite to PostgreSQL, pre-computing/caching quality profiles asynchronously rather than loading all `Measurement` rows on every `GET`, and adding pagination/sector-scoped filtering.

**Q34. What would a realistic Phase-2 pilot look like?**  
A shadow-mode pilot in 1 ICDS project/sector (~20–30 AWCs) running on anonymised exports for 2–3 monthly cycles: (1) load official WHO LMS tables into `data/public/`, (2) calibrate rounding thresholds to local scale precision (`0.1 kg` vs `0.01 kg`), (3) track supervisor visit feasibility and equipment fault rates, and (4) measure whether referral outcome gating reduces lost-to-follow-up delays.
