# Interpretable forecasting of overdose-response demand

Code and reproducibility material for **[“Interpretable Forecasting of Overdose-Response Demand for Accountable Public-Health Prioritization”](paper/camera_ready.pdf),** accepted at the Trustworthy AI for Good (AI4GOOD) Workshop at NeurIPS 2026. The study forecasts *recorded Seattle Fire overdose-response calls* for 235 census tracts at six monthly origins (January–June 2026). Its four-feature Capacity-Aware Response Estimation Explainable Boosting Machine (CARE-EBM) is evaluated alongside persistence rules and two XGBoost models. Separate socioeconomic and historical-demand typologies support a contextual audit; they are **not** forecasting inputs.

This is a research reproduction, not an operational prioritization system. The ranked tracts describe recorded response demand, not overdose incidence, individual risk, or the effect of an intervention.

## Reproducibility status

The included data and scripts regenerate the paper's main forecast table, all 1,410 held-out predictions, the 235 tract assignments for each typology, their `k=2,...,8` cluster-count comparisons, formal audit statistics, and uncertainty analysis. All eight committed ACS context fields were checked against the [official 2022 Planning Database tract CSV](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) for every study tract and matched exactly. The verified source contains **2016–2020 ACS**, as stated in the paper. See [data provenance](docs/DATA_PROVENANCE.md) and the [derived-data dictionary](data/derived/README.md).

## Contents

| Path | Purpose |
| --- | --- |
| `paper/` | Camera-ready PDF. The analysis and figure code is in `src/`. |
| `src/paper_repro/` | Forecasting, development-period Poisson selection, both typologies, uncertainty, contextual audit, and figures. |
| `data/derived/` | Study-area tract-month counts, compact ACS context fields, and a 261-tract inclusion ledger. |
| `data/geometry/` | 2025 Census TIGER/Line Washington tract geometry used for assignment and Queen neighbors. |
| `results/frozen/` | Camera-ready numerical outputs for comparison. |
| `results/reproduced/` | Generated locally by the reproduction script; ignored by Git. |
| `docs/` | Paper-to-code map, study-area and typology-selection audits, data provenance, and reproducibility limits. |

## Source data

| Source | Direct link | What this repository uses |
| --- | --- | --- |
| Seattle Real Time Fire 911 Calls | [City of Seattle dataset](https://data.seattle.gov/Public-Safety/Seattle-Real-Time-Fire-911-Calls/kzjm-xkqj) | Overdose-response dispatches aggregated to tract and month. The public feed is updated, so a current download may differ from the July 24, 2026 snapshot used for the paper. |
| 2022 Census Planning Database, tract level | [Official tract CSV](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) | Eight study-specific fields from the 2016–2020 ACS estimates, included in `data/derived/acs_context_tract.csv`. |
| 2025 TIGER/Line census tracts for Washington | [Official shapefile ZIP](https://www2.census.gov/geo/tiger/TIGER2025/TRACT/tl_2025_53_tract.zip) | Tract boundaries, included in `data/geometry/`. |

The analysis-ready extracts are included in the repository; downloading these sources is optional for rerunning the paper results. See [data provenance](docs/DATA_PROVENANCE.md) for the dated Fire snapshot's hash, the Census source hash, and the reconstruction checks.

## Reproduce

Use Python 3.11.5 on a machine with enough memory for the 1,000-resample typology analyses and six model fits. From the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
bash scripts/reproduce.sh
```

The last command checks the regenerated values against the frozen paper outputs. To use an existing environment, set `PYTHON_BIN=/path/to/python` before the command. No API key is required for the included derived data. The full run can take several minutes on a laptop.

### Model fitting and evaluation

After installing dependencies, run just the forecast comparison with:

```bash
PYTHONPATH=src python -m paper_repro.forecast
```

This command builds lagged and spatial features, fits CARE-EBM and both XGBoost models separately at each of the six held-out monthly origins, evaluates them alongside two persistence baselines, and writes `results/reproduced/model_predictions.csv` and `results/reproduced/model_metrics.csv`. The model settings and feature lists are in [`forecast.py`](src/paper_repro/forecast.py). The full `scripts/reproduce.sh` additionally runs the typologies, uncertainty and contextual audits, and figures; its final `scripts/verify.py` step compares regenerated numerical outputs with `results/frozen/`. Run `python scripts/verify.py` directly only after completing the full reproduction script.

## Main forecast results

The table shows selected metrics over 1,410 held-out tract-month predictions (235 tracts × January–June 2026). Lower MAE and RMSE are better; higher R², any-call PR-AUC, and BPR@10 are better. BPR@10 measures the calls captured by the ten highest-ranked tracts each month relative to the ten tracts with the most observed calls.

| Model | MAE | RMSE | R² | Any-call PR-AUC | BPR@10 |
| --- | ---: | ---: | ---: | ---: | ---: |
| One-month persistence | 0.323 | 0.820 | 0.561 | 0.561 | 0.786 |
| Three-month persistence | 0.308 | 0.726 | 0.655 | 0.676 | 0.834 |
| XGBoost Poisson, expanded inputs | 0.290 | 0.642 | 0.731 | 0.780 | 0.872 |
| XGBoost, four inputs | 0.329 | 0.737 | 0.645 | 0.775 | 0.848 |
| CARE-EBM, additive | 0.330 | 0.660 | 0.715 | 0.768 | 0.882 |

Values are rounded from the [frozen camera-ready metrics](results/frozen/model_metrics.csv), which also include BPR@5 and BPR@20. The commands above regenerate the full metric table and underlying predictions. Other outputs include `results/reproduced/contextual_audit/` and `results/reproduced/figures/`; see [PAPER_MAP.md](docs/PAPER_MAP.md) for each paper component.

To independently check the included ACS extract against the full public Census file, download `pdb2022tr.csv` and run `python scripts/prepare_acs_context.py /path/to/pdb2022tr.csv`. The script verifies every included value; the full 174 MB source file is not committed. See [data provenance](docs/DATA_PROVENANCE.md) for the exact download and source hash.

## Data and scope

The committed data are tract-level aggregates and a study-specific extract of ACS contextual indicators, not the entire Census Planning Database. The event-level Seattle Fire snapshot is deliberately absent. `scripts/prepare_fire_counts.py` can reconstruct the outcome aggregates from the versioned raw snapshot described in [DATA_PROVENANCE.md](docs/DATA_PROVENANCE.md). The public live feed may have changed since that snapshot. The included tract-month panel and ACS extract allow the reported analyses to run without a live download.

**Study-area provenance:** The original code excluded 24 tracts under a “zero population” label, but the official Census file reports positive population in all 24. An earlier merge had filled missing ACS matches with zero. The released analysis retains the paper's 235 tracts; [the study-area audit](docs/STUDY_AREA.md) explains the historical rule, source evidence, and its limitation.

This repository reproduces the reported four-feature forecast model, its 2026 evaluation, and the 2025 Poisson development selection. It does not independently reproduce the paper's earlier backward-elimination decision that led to those four features; see [reproducibility limits](docs/REPRODUCIBILITY_LIMITS.md). The paper's use restrictions and proposed shadow-mode protocol apply to any prospective use.

## Citation and reuse

Use [CITATION.cff](CITATION.cff) to cite the paper. The analysis code in `src/` and `scripts/` is available under the [MIT License](LICENSE). That license does not cover the paper PDF, the Census and Seattle source data, or the Census geometry; consult the linked source pages and their terms for those materials. See [reproducibility limits](docs/REPRODUCIBILITY_LIMITS.md) for what the included inputs and scripts can and cannot reconstruct.
