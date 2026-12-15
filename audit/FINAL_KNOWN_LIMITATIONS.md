# Final Known Limitations

## Clinical and scientific

- 100% synthetic data; no real children or field validation.
- WHO calculations are reference implementations on public LMS tables but remain non-diagnostic.
- Statistical flags are screening indicators, never diagnoses or disciplinary findings.
- Independent confirmation in simulation is a heuristic assumption, not a clinical standard.
- Uniform +300 g bias was detected in only 20/112 centres in the baseline simulation.
- Small-MAD values can produce extreme modified Z-scores even though practical floors reduce false flags.
- Extended coarse-device false positives remain relevant: coarse 0.1 kg control was flagged 20.79% of the time.

## Technical

- The prototype is single-instance SQLite and is not production identity or security infrastructure.
- RBAC is prototype session/header authentication.
- No production audit actor identity for every workflow event.
- Scheduler and automated notifications are not implemented.
- Supervisory verification supports one remeasurement per visit.
- Exclusion management API/UI exists but operational ownership and production policy are still required.
- Sync imports referrals and may change seeded case counts intentionally.

## Experimental

- Baseline and extended populations are separate synthetic generators.
- 10 seeds provide limited uncertainty estimation.
- Baseline and enhanced results must not be interpreted as real-world accuracy.
- Combined 15+5 is exploratory, not proven mathematically optimal.
- The proposed 6+4 pilot allocation is separate and untested in this evaluation.

## Production blockers

- Authorised data access and government integration.
- Production identity, privacy and security review.
- Field validation and clinical oversight.
- Data retention, audit ownership and deployment infrastructure.
- Formal referral outcome and escalation operations.
