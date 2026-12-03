# Interpretable forecasting of overdose-response demand

Reproduction code and compact, analysis-ready data for **“Interpretable Forecasting of Overdose-Response Demand for Accountable Public-Health Prioritization,”** accepted at the Trustworthy AI for Good (AI4GOOD) Workshop at NeurIPS 2026. This repository represents the **revised 259-tract, BPR-guided four-feature analysis**. The accepted PDF reported an earlier 235-tract, Fire-only model and is awaiting revision; see [paper status](paper/README.md).

The target is **recorded Seattle Fire overdose-response calls**, not overdose incidence, individual risk, residence, unmet need, or intervention effect. The model is research decision support for possible voluntary public-health outreach, not an operational allocator or a tool for policing.

## What the revised study contains

- A common cohort of 259 populated Seattle census tracts with all seven ACS typology fields, evaluated at six monthly origins from January through June 2026 (1,554 held-out tract-month predictions).
- The additive CARE-EBM, using (1) the prior three-month Fire mean, (2) prior-month Fire calls, (3) three-month Fire momentum, and (4) the Queen-neighbor mean of lagged, log-transformed **reported SPD narcotics violations including drug equipment**. No socioeconomic indicator or typology label enters prediction.
- A 12-to-4 backward greedy feature-selection path using 12 expanding 2024 origins and an equal-weight mean of pooled BPR@5, @10, and @20. Its five-feature step scored slightly higher; the four-feature endpoint is the chosen fixed-size specification. The revised selection was performed retrospectively after the original 2026 results were known. Within each 2026 monthly fit, target and later months remain withheld.
- One- and three-month persistence, a square-loss XGBoost **refit on the same new four inputs**, and an expanded Poisson XGBoost selected on 2025 origins.
- Separate 259-tract socioeconomic and pre-holdout demand typologies; their overlap, forecast error and selection audits, temporal-validation sensitivity, and six-origin uncertainty analysis.

## Main forecast results

Pooled over 1,554 2026 forecasts. Lower MAE and RMSE are better; higher R² and BPR are better.

| Model | MAE | RMSE | R² | BPR@5 | BPR@10 | BPR@20 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| One-month persistence | 0.313 | 0.800 | 0.547 | 0.790 | 0.779 | 0.763 |
| Three-month persistence | 0.298 | 0.705 | 0.648 | 0.856 | 0.831 | 0.783 |
| Expanded Poisson XGBoost | **0.285** | **0.616** | **0.732** | 0.848 | 0.872 | 0.837 |
| Four-input XGBoost, new inputs | 0.339 | 0.706 | 0.647 | **0.869** | 0.859 | 0.837 |
| BPR-guided CARE-EBM | 0.364 | 0.669 | 0.683 | 0.854 | **0.890** | **0.844** |

The CARE-EBM improves medium-capacity ranking relative to persistence but has **higher MAE**. Its RMSE point estimate is lower, while the six-origin resampling interval for that difference crosses zero. The SPD feature records police activity and can vary with enforcement, reporting, classification, and data latency; its fitted contribution is not a causal or overdose-spillover interpretation. See [result changes](docs/RESULT_CHANGE.md), [reproducibility limits](docs/REPRODUCIBILITY_LIMITS.md), and the [frozen metrics](results/frozen/model_metrics.csv).

## Contents

| Path | Purpose |
| --- | --- |
| [src/paper_repro](src/paper_repro/) | Forecasting, Poisson selection, typologies, audit, uncertainty, and figure generators. |
| [scripts/feature_selection](scripts/feature_selection/) | 2024 BPR-guided search and optional dated-source panel reconstruction. |
| [data/derived](data/derived/) | 259-tract Fire and ACS extracts and the two compact candidate panels. |
| [data/geometry](data/geometry/) | 2025 TIGER/Line Washington tract geometry. |
| [results/frozen](results/frozen/) | Frozen numeric outputs, feature-selection path, manuscript table blocks, and figure files for this revised analysis. |
| [docs](docs/) | Study area, data provenance, selection, typology, paper map, result changes, and limits. |
| [paper](paper/) | Status of the revised manuscript PDF. |

## Reproduce from the included data

Use Python 3.11.5 and install the pinned [requirements](requirements.txt). From the repository root:

    python3.11 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    bash scripts/reproduce.sh

The last command generates forecast, typology, audit, uncertainty, and manuscript assets under results/reproduced, then compares numerical outputs with results/frozen. It does **not** need event-level Fire or SPD data or the full Census Planning Database. To use an existing environment, set PYTHON_BIN to its Python executable before running the script. The 1,000-draw typology checks and 20,000-permutation audit may take several minutes.

For the forecast table alone:

    PYTHONPATH=src python -m paper_repro.forecast

For the full 2024 feature-selection search, use the committed pre-2026 panel and [selection instructions](docs/FEATURE_SELECTION.md). That expensive search is separate from the ordinary paper reproduction command; its complete 68-trial path and selected features are already frozen under [results/frozen/selection](results/frozen/selection/).

## Public data sources

| Source | Link | Repository role |
| --- | --- | --- |
| Seattle Real Time Fire 911 Calls | [City of Seattle Fire dataset](https://data.seattle.gov/Public-Safety/Seattle-Real-Time-Fire-911-Calls/kzjm-xkqj) | Overdose-response outcome and lagged Fire predictors. |
| SPD Crime Data: 2008–Present | [City of Seattle SPD crime dataset](https://data.seattle.gov/Public-Safety/SPD-Crime-Data-2008-Present/tazs-3rd5) | Reported narcotics-violation predictor and candidate features. |
| SPD Arrest Data | [City of Seattle SPD arrest dataset](https://data.seattle.gov/Public-Safety/SPD-Arrest-Data/9bjs-7a7w) | Candidate features in the 2024 selection search. |
| 2022 Census Planning Database, tract level | [Official Census tract CSV](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) | 2016–2020 ACS estimates used for socioeconomic typology and audit only. |
| 2025 TIGER/Line Washington tracts | [Official tract shapefile](https://www2.census.gov/geo/tiger/TIGER2025/TRACT/tl_2025_53_tract.zip) | Spatial assignment, Queen adjacency, and audits. |

The committed extracts are sufficient for downstream reproduction. The dated July 24, 2026 event-level snapshots are **not** committed; public feeds can change. [Data provenance](docs/DATA_PROVENANCE.md) lists their hashes and optional reconstruction commands. No API key is needed for the included derived data.

## Citation and reuse

Use [CITATION.cff](CITATION.cff) for citation metadata. The analysis code is under the [MIT License](LICENSE). The paper, Census and Seattle data, and Census geometry have separate rights and source terms; MIT does not relicense them. The proposed use remains human-reviewed, supportive, and subject to feed-quality and contextual monitoring.
