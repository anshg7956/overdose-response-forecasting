# Reproducibility limits

The committed tract-month panel and compact ACS extract reproduce the final numerical analyses. They are public-data aggregates; the event-level Seattle Fire snapshot is not included. `scripts/prepare_fire_counts.py` reproduced every committed monthly count from the dated 2026-07-24 public snapshot on the researcher's machine, whose SHA-256 is recorded in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). A fresh download of the live feed may differ.

The ACS extract has been independently checked against the official 2022 Planning Database tract CSV: all eight values for all 235 study tracts match exactly. `scripts/prepare_acs_context.py` repeats this check using the public source file.

The 2025 Poisson model selection and the reported final forecast configuration are reproducible. The complete history of earlier candidate predictor screening and four-feature selection is not packaged as a single reproducible pipeline; many exploratory iterations used different inputs. The released code makes no claim to reproduce those exploratory decisions.

Some regenerated figure files can differ in fonts, layout, and metadata from the camera-ready PDF because they are rendered with the current plotting environment. The numerical values are checked by `scripts/verify.py`.
