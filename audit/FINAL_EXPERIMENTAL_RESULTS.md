# Final Experimental Results

## Execution

Command:
```powershell
cd D:\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe scripts\evaluate.py
```

The script reproduced the preserved baseline and the updated 8-scenario population.

## Preserved baseline

- 10 seeds: 0–9
- 100 centres per seed
- 20 audit visits per strategy per seed
- 400 affected/problem-labelled centres across 1,000 centre-seed observations

| Method | Visits | Injected hits | Confirmed injected | Selection yield | Confirmation yield |
|---|---:|---:|---:|---:|---:|
| Random | 200 | 72 | 56 | 36.0% | 28.0% |
| Rule-based | 200 | 199 | 153 | 99.5% | 76.5% |
| Combined | 200 | 162 | 130 | 81.0% | 65.0% |

Baseline scenarios:

| Scenario | Total | Statistically flagged | Statistically flag rate |
|---|---:|---:|---:|
| Ordinary | 600 | 1 | 0.17% |
| Rounding | 89 | 89 | 100% |
| Repetition | 101 | 101 | 100% |
| +300 g bias | 112 | 20 | 17.86% |
| Mixed | 98 | 98 | 100% |

Uniform bias: 20/112 statistically flagged. Rule-based reached 11 bias centres, all statistically flagged. Combined reached 10 bias centres, including 3 unflagged bias centres among random slots.

## Enhanced 8-scenario run

10 seeds × 120 centres = 1,200 centre-seed observations.

| Method | Affected/problem observations | Visits | Selection yield | Confirmation yield |
|---|---:|---:|---:|---:|
| Random | 449 | 200 | 36.0% | 28.0% |
| Rule-based | 449 | 200 | 96.5% | 81.0% |
| Combined | 449 | 200 | 80.0% | 70.5% |

Enhanced scenario counts:

| Scenario | Total | Flagged | Flag rate |
|---|---:|---:|---:|
| Ordinary | 554 | 3 | 0.54% |
| Legitimate stable | 96 | 1 | 1.04% |
| Coarse 0.1 kg | 101 | 21 | 20.79% |
| Rounding | 87 | 87 | 100% |
| Repetition | 89 | 89 | 100% |
| +300 g bias | 90 | 9 | 10.0% |
| Compressed | 86 | 85 | 98.84% |
| Mixed | 97 | 97 | 100% |

## Interpretation

- These are synthetic selection and confirmation results.
- Independent confirmation is a simulation threshold of at least 2 of 8 readings differing by at least 0.20 kg.
- This threshold is not a WHO, clinical or government field standard.
- Rule-based selection is strongest for injected affected centres in this population.
- Random auditing provides exploratory coverage of anomalies the ranker misses.
- Combined 15+5 is not mathematically proven optimal.
