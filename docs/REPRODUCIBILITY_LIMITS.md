# Reproducibility limits

The committed tract-month panel and compact ACS extract reproduce the final numerical analyses. They are public-data aggregates; the event-level Seattle Fire snapshot is not included. `scripts/prepare_fire_counts.py` reproduced every committed monthly count from the dated 2026-07-24 public snapshot on the researcher's machine, whose SHA-256 is recorded in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). A fresh download of the live feed may differ.

The ACS extract has been independently checked against the official 2022 Planning Database tract CSV: all eight values for all 235 study tracts match exactly. `scripts/prepare_acs_context.py` repeats this check using the public source file.

The study-area ledger identifies a historical missing-data error: 24 tracts labeled “zero population” in earlier project scripts have positive official Census population. The final paper's 235-tract analysis is reproducible, but the stated population rationale for that historical exclusion is not supported by the source. See [STUDY_AREA.md](STUDY_AREA.md). The exact dated Fire snapshot is not committed; a later live download may differ.

The 2025 Poisson model selection, final four-feature CARE-EBM configuration, and reported 2026 forecasts are reproducible. The paper also describes backward elimination from 12 candidate predictors using pre-2026 data, with 2025 part of model development. This release does not independently reproduce that earlier selection decision. One surviving 2025 pruning script in the research workspace fits an EBM with interactions, while the released final CARE-EBM is additive; that script alone does not establish the final selection sequence. This limitation concerns the provenance of the feature-selection decision, not the ability to rerun the reported final model and evaluation.

Some regenerated figure files can differ in fonts, layout, and metadata from the camera-ready PDF because they are rendered with the current plotting environment. The numerical values are checked by `scripts/verify.py`.
