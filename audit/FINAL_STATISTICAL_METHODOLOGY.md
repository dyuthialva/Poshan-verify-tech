# Final Statistical Methodology

## Terminal-digit preference

The engine estimates 0.01 kg vs 0.1 kg scale precision and checks the percentage of weights ending in 0.5 kg increments.

- Rounding formula: readings where `round(weight, 2) × 2` is an integer.
- Absolute threshold: 40%.
- Peer-modified-Z condition: Z ≥ 4 and raw percentage ≥ 15%.

It is a screen for excessive rounding, not proof of inaccurate records.

## Repeated measurements

Comparable pairs are adjacent valid records for the same child.

- Repetition percentage = exact unchanged pairs / comparable pairs.
- Absolute threshold: 30%.
- Peer condition: Z ≥ 4 and raw percentage ≥ 15%.
- Rounding-induced repetition is not counted as a second independent warning.

## Anthropometric plausibility

Basic range checks use 1–60 kg and 30–160 cm. WHO LMS calculations enrich WAZ, HAZ and WHZ when sex, age and height are valid.

## Peer comparison

For peer values:

- Median
- MAD = median absolute deviation
- Modified Z = `0.6745 × (centre value - peer median) / MAD`
- Peer pool minimum: 3 for modified Z
- Zero MAD: modified Z returns `None`

Practical percentage floors prevent tiny-MAD false flags.

## Missingness

Missing percentage = missing slots / all reporting slots.

- Absolute threshold: 10%.
- Peer condition: Z ≥ 4 and raw missing percentage ≥ 8%.

## Priority

- Insufficient data: fewer than 10 plausible records.
- Routine: no independent warnings.
- Review: one independent warning.
- High priority: at least two independent warnings.

Priority means verification is warranted, not misconduct or clinical diagnosis.
