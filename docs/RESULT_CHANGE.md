# What changes from the accepted paper

Two revisions determine the contents of this repository: the cohort correction from **235 to 259** tracts, followed by a new **BPR-guided four-input** CARE-EBM on that 259-tract cohort. The original accepted paper's four inputs were all Fire-history variables; the new fourth term is lagged neighboring reported SPD narcotics violations. The four-input XGBoost challenger was refit on the same new inputs. The three-month persistence and expanded Poisson predictions remain the corrected-cohort comparators.

| Result | Accepted PDF, 235 tracts | Corrected 259, Fire-only EBM | Current 259, BPR-guided EBM |
| --- | ---: | ---: | ---: |
| January–June 2026 tract-month forecasts | 1,410 | 1,554 | **1,554** |
| MAE | 0.330 | 0.324 | **0.364** |
| RMSE | 0.660 | 0.640 | **0.669** |
| R² | 0.715 | 0.710 | **0.683** |
| Any-call PR-AUC | 0.780 | 0.749 | **0.743** |
| BPR@5 | 0.854 | 0.848 | **0.854** |
| BPR@10 | 0.882 | 0.879 | **0.890** |
| BPR@20 | 0.848 | 0.829 | **0.844** |

The middle column isolates the feature change at the same cohort size; it comes from the prior corrected-cohort analysis, not from the current frozen comparison table. The accepted-PDF column has a different cohort and is an editorial reference only. The current [Table 1](../results/frozen/tables/table1_forecast.tex) and [metrics CSV](../results/frozen/model_metrics.csv) are the source for the revised paper.

The new CARE-EBM has the highest BPR@10 and BPR@20 among the five final models, but the four-input XGBoost has the highest BPR@5 and expanded Poisson XGBoost has the lowest MAE and RMSE. CARE-EBM's MAE is **worse than three-month persistence** (0.364 versus 0.298); its RMSE is lower (0.669 versus 0.705), but the six-origin resampling interval for the RMSE difference is **−0.089 to +0.018**, crossing zero. CARE-EBM minus persistence BPR@10 is **+5.9 percentage points** (interval +1.2 to +12.0); BPR@20 is **+6.1 points** (+3.3 to +9.4). See [origin uncertainty](../results/frozen/origin_uncertainty.csv).

The forecast-linked contextual results also changed. The discordance-cell selection-gap omnibus FDR q is **0.009**, with eta-squared **0.127**. CARE-EBM has higher MAE than persistence in **all 18 direct ACS tertiles**; poverty and renter-share tertiles vary significantly in the size of that disadvantage (global q **0.038** and **0.036**). The temporally blocked internal-validation sensitivity gives CARE-EBM RMSE **0.700**, BPR@10 **0.869**, and BPR@20 **0.837**. See [Tables 3–7](../results/frozen/tables/) and [audit outputs](../results/frozen/contextual_audit/).

The revised manuscript must describe the 2024 BPR-guided selection and rolling-origin evaluation, show SPD Crime as a retained input in Figure 1 and Table 2, and avoid interpreting the neighboring SPD term as neighboring overdose activity or causal spillover. It must report the ranking/count-error tradeoff. The revised paper PDF has not yet been placed in this repository; [paper/README.md](../paper/README.md) tracks that handoff.
