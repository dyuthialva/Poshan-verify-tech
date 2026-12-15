# Final Jury Q&A

## 1. Is this live Poshan Tracker integration?
No. It uses an isolated synthetic dataset and mock CSV provider. No government credentials or live records are used.

## 2. Does the system diagnose a child?
No. It produces screening indicators for human review only.

## 3. Can a quality warning deny nutrition entitlements?
No. The workflow and implementation explicitly keep urgent care and benefits independent of quality warnings.

## 4. Is AWC-021 real?
No. It is synthetic centre `AWC-021` generated with seed 42.

## 5. Why is AWC-021 high priority?
It has two independent warnings: peer-outlier rounding and repeated weights.

## 6. What is terminal rounding measured on?
The engine checks weight readings ending in `.0` or `.5` kg and reports a terminal-digit histogram.

## 7. How is repeated measurement computed?
It compares adjacent monthly measurements for the same child and exact unchanged weight values.

## 8. Can legitimate stable growth look repeated?
Yes. Coarse scales and stable children can increase repeated readings. This is why repetition is correlated with rounding and subject to floors.

## 9. What is the MAD safeguard?
Modified Z uses median absolute deviation: `0.6745 × (value - median) / MAD`.

## 10. Why can the modified Z become extremely large?
Peer MAD can be very small, inflating the quotient. Practical percentage floors reduce false flags.

## 11. Does the engine implement WHO Z-scores?
Yes for WAZ/HAZ/WHZ/WLZ in the current implementation, using bundled LMS tables and the documented plausibility ranges.

## 12. Are WHO results a clinical diagnosis?
No. They are non-diagnostic reference indicators.

## 13. What does 36% random selection yield mean?
In the baseline simulation, 72 of 200 random selected centres were injected affected centres.

## 14. What does 99.5% rule-based selection yield mean?
199 of 200 rule-based selections were injected affected centres in the preserved baseline.

## 15. Why was Combined 81% instead of 99.5%?
It reserves 5 of 20 slots for random selection, improving exploratory coverage but reducing injected-centre concentration.

## 16. Is Combined optimal?
No. The synthetic evaluation shows trade-offs, not mathematical or field optimum.

## 17. Why is Random useful?
It can discover anomalies missed by ranking and provides a baseline check.

## 18. What systematic bias result matters?
Only 20/112 uniform +300 g baseline bias centres were statistically flagged.

## 19. What does independent confirmation mean?
A simulation assumption comparing 8 noisy repeat readings with latent synthetic values.

## 20. Is 0.20 kg a clinical threshold?
No. It is an illustrative simulation assumption.

## 21. What is urgent bypass?
Source-alert urgent children enter prioritisation directly and do not wait for centre verification.

## 22. How are missing vulnerable children ranked?
SAM is rank 1 and MAM rank 2, subject to current-month missingness and active exclusion rules.

## 23. How is growth concern detected?
Two consecutive negative weight intervals in a six-month window trigger review.

## 24. Does closing a case mean the child recovered?
No. Closure documents administrative follow-up and does not imply clinical recovery.

## 25. What case lifecycle is enforced?
Identify → Assign → Assess → Refer if indicated → Document outcome → Close.

## 26. Can a referral remain pending at closure?
No. The implementation prevents closure while a pending referral exists.

## 27. What happens after sync?
Mock referrals can create additional cases and referrals; duplicate centres/children/measurements are skipped.

## 28. Is prototype RBAC production authentication?
No. Demo roles and passcodes are for the competition prototype.

## 29. Is the backend permission check real?
Yes, routes enforce role permissions server-side; frontend hiding is not relied on.

## 30. What is the resync count observed?
The live test imported 7 referrals, skipped 12,630 duplicates and reported 0 validation errors.

## 31. What data must a real pilot collect?
Authorised records, equipment metadata, field staff actions and validated outcomes.

## 32. What is the proposed field pilot?
30 centres, approximately 1,800 children and a 6-targeted/4-random monthly allocation.

## 33. Is ₹91,300 confirmed?
No. It is a proposed budget needing local cost validation.

## 34. Are impact targets achieved?
No. Targets such as 90% follow-up and 25% disagreement reduction are proposed targets.

## 35. What is the remaining technical blocker?
Production identity, privacy/security review and authorised data access.

## 36. What is the remaining clinical blocker?
Field validation and qualified clinical oversight.

## 37. Can the app work offline?
Yes after dependencies are installed; all demo data and simulation assets are local.

## 38. What screenshots are available?
No actual browser screenshots were captured in this session. Use the manual screenshot checklist during the presentation preparation.

## 39. What is the expected local demo duration?
A 45–60 second main sequence plus a longer backup for jury questions.

## 40. Is the project competition-ready?
The local prototype is runnable and tested, but claims must remain simulation/PoC qualified.
