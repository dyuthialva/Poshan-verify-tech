# WHO Child Growth Standards (2006) — Public Reference Data Provenance

- **Reference Standard:** World Health Organization (WHO) Child Growth Standards (0–60 months), Box-Cox LMS method (`L`, `M`, `S`) with restricted `|Z| > 3` adjustment for weight-based indicators (`WAZ`, `WFL`, `WFH`).
- **Source Package:** Extracted verbatim from `pygrowup==0.8.2` (BSD-licensed open-source package; `tables/` and `testdata/survey_z_rc.csv`).
- **Files Included:**
  - `wfa_boys_0_5_zscores.json`, `wfa_girls_0_5_zscores.json` — Weight-for-Age (`0`–`60` months)
  - `lhfa_boys_0_2_zscores.json`, `lhfa_girls_0_2_zscores.json` — Length-for-Age (`0`–`24` months, recumbent)
  - `lhfa_boys_2_5_zscores.json`, `lhfa_girls_2_5_zscores.json` — Height-for-Age (`24`–`60` months, standing)
  - `wfl_boys_0_2_zscores.json`, `wfl_girls_0_2_zscores.json` — Weight-for-Length (`45.0`–`110.0 cm`)
  - `wfh_boys_2_5_zscores.json`, `wfh_girls_2_5_zscores.json` — Weight-for-Height (`65.0`–`120.0 cm`)
  - `who_anthro_reference_survey.csv` — Independent WHO Anthro (`igrowup`) validation dataset (`498` records with `_ZWEI`, `_ZLEN`, `_ZWFL`).
- **Usage Scope:** Strictly separated from synthetic child-level records (`data/synthetic/`). Computed WHO Z-scores serve as non-diagnostic data-quality and growth-screening indicators only.
