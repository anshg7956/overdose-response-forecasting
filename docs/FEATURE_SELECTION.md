# BPR-guided feature selection

The revised CARE-EBM uses the four-feature endpoint of a 2024 backward greedy search on the same 259 tracts as the final evaluation. The search input is [candidate_panel_259.csv](../data/derived/candidate_panel_259.csv), ending in December 2025; it contains no 2026 outcomes. The selected order is:

1. `fire_overdose_calls_mean_3mo`
2. `fire_overdose_calls_lag1`
3. `fire_overdose_calls_momentum_3mo`
4. `W_crime_narcotic_violations_includes_drug_equip_mean3`

The fourth input is the Queen-neighbor average of each tract's mean `log1p` reported SPD narcotics violations (including drug equipment) in the previous three completed months. It is a lagged administrative predictor, not neighboring overdose calls.

## Search rule and evidence

[rerun_2024_bpr_greedy.py](../scripts/feature_selection/rerun_2024_bpr_greedy.py) starts with 12 candidate columns. At each step it evaluates every one-feature deletion, fits an additive EBM at each of 12 expanding monthly origins in 2024, and retains the deletion with the highest equal-weight mean of pooled BPR@5, @10, and @20. Ties use lower RMSE and then feature name. The complete [68 trials](../results/frozen/selection/bpr_greedy_2024_trials.csv), [nine path rows](../results/frozen/selection/bpr_greedy_2024_path.csv), and [summary](../results/frozen/selection/bpr_greedy_summary.json) are committed.

The five-feature path step has the highest 2024 score, **0.913287**; the chosen four-feature endpoint scores **0.912651**. Four is therefore a fixed-size interpretability choice, not the unconstrained score maximum. The 2025 evaluation in the summary is a post-selection check and does not choose deletions. The older [importance-pruning helper](../scripts/feature_selection/rerun_historical_pruning.py) is retained to clarify the historical comparison; it is not the selection rule for the revised model.

This revised specification was chosen retrospectively after the original 2026 analysis had been examined. Although each final monthly fit withholds its target and later months, the **feature choice itself is not a prospective pre-2026 freeze**. The reported 2026 comparison should be interpreted with that limitation.

## Re-run the search

With the pinned environment installed, from the repository root:

    PYTHON_BIN=.venv/bin/python
    "$PYTHON_BIN" scripts/feature_selection/rerun_2024_bpr_greedy.py
    "$PYTHON_BIN" scripts/feature_selection/finalize_comparison.py
    "$PYTHON_BIN" scripts/verify.py

The outputs go to `results/reproduced/selection/`. The full search fits hundreds of models and is intentionally separate from [the ordinary reproduction](../scripts/reproduce.sh). The ordinary verifier checks the frozen path's feature order, trial count, deletion choices, and selected endpoint; it does not rerun every search fit. [Data provenance](DATA_PROVENANCE.md) explains how to rebuild the panel from the dated public event snapshots.
