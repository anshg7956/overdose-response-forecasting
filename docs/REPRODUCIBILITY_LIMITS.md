# Reproducibility and interpretation limits

The included [tract-month panels and ACS extract](../data/derived/) reproduce the 259-tract forecast, typologies, contextual audit, temporal-validation sensitivity, and manuscript assets without event-level records. The 2024 BPR search input and its [selection path](../results/frozen/selection/) are included. Run [reproduce.sh](../scripts/reproduce.sh) with the pinned dependencies, then [verify.py](../scripts/verify.py) compares the generated results with the committed outputs.

The event-level Seattle Fire, SPD crime, and SPD arrest files are dated July 24, 2026 snapshots and are not committed. Their official source links and SHA-256 values are in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). The compact panels were checked against those files; a later download of a live feed may differ. The SPD files are not archived month-end snapshots, so record dates alone cannot establish exactly what the feed displayed at each 2026 forecast origin. Prospective use would require point-in-time feed capture and latency monitoring.

The official 2022 Census Planning Database supplies selected 2016–2020 ACS five-year estimates. All eight committed ACS values for each of the 259 study tracts were checked against its tract CSV. The ACS fields define context and the [study area](STUDY_AREA.md); no ACS indicator or typology label enters prediction.

The BPR-guided feature search uses 2024 outcomes, and a post-selection check uses 2025 origins. Neither step reads 2026 outcomes. At each January–June 2026 origin, the model fit uses completed months before the target month. The four-feature endpoint is a fixed-size interpretability choice: the five-feature path step has a slightly higher 2024 selection score.

CARE-EBM has higher pooled BPR@10 and BPR@20 than three-month persistence, but also higher MAE; the six-origin RMSE difference interval crosses zero. Expanded Poisson XGBoost has the best count-error metrics. The SPD feature measures reported police activity, which can vary with enforcement and reporting. Its association does not establish causal overdose spillover or justify punitive allocation.

Figures rendered on another system may differ in fonts or image metadata. [verify.py](../scripts/verify.py) compares numerical outputs and formatted table blocks with frozen references; it checks figure existence, not pixel identity. The manuscript PDF will be added to [paper](../paper/) when the final file is available.
