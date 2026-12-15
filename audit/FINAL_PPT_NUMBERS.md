# Final PPT Numbers

All numbers below come from executed tests, live APIs or reproduced simulation files.

## Dataset

| Item | Verified value |
|---|---:|
| Synthetic seed | 42 |
| Centres | 30 |
| Registered children | 1,800 |
| Reporting months | 6: 2026-07 to 2026-12 |
| Potential measurement slots | 10,800 |
| Recorded measurements | 10,545 |
| Missing measurements | 255 |
| Coverage | 97.6389% |

## Live quality dashboard

| Priority | Count |
|---|---:|
| High priority | 1 |
| Review | 6 |
| Routine | 23 |
| Insufficient data | 0 |

## AWC-021

Use this centre only as a synthetic demonstration.

- Centre code: `AWC-021`
- Reporting slots: 360
- Recorded/plausible: 348
- Missing: 12 (3.33%)
- Rounding: 72/348 = 20.69%
- Repeated pairs: 75/284 = 26.41%
- Priority: High priority
- Independent warnings: 2
- Demonstrated reasons: rounding preference and repeated weights
- Peer rounding median: 2.26%
- Peer repetition median: 0.705%

## Preserved baseline simulation

10 seeds × 100 centres = 1,000 centres; 400 injected affected centres; 20 visits per strategy per seed.

| Strategy | Selection yield | Confirmation yield |
|---|---:|---:|
| Random | 36.0% (72/200) | 28.0% (56/200) |
| Rule-based | 99.5% (199/200) | 76.5% (153/200) |
| Combined (15 targeted + 5 random) | 81.0% (162/200) | 65.0% (130/200) |

## Enhanced 8-scenario simulation

10 seeds × 120 centres = 1,200 centres; 449 injected or problem-centre classifications.

| Strategy | Selection yield | Confirmation yield |
|---|---:|---:|
| Random | 36.0% (72/200) | 28.0% (56/200) |
| Rule-based | 96.5% (193/200) | 81.0% (162/200) |
| Combined | 80.0% (160/200) | 70.5% (141/200) |

The 6 targeted + 4 random allocation is a proposed pilot assumption, not an experimental result.
