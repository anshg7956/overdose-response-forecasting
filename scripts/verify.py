"""Check the regenerated 259-tract BPR-guided study against frozen outputs."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
FROZEN = ROOT / "results/frozen"
REPRO = ROOT / "results/reproduced"


def table_equal(
    reference: Path, actual: Path, keys: list[str], numeric_tolerance: float = 1e-8,
    column_tolerances: dict[str, float] | None = None,
) -> None:
    left = pd.read_csv(reference, dtype={"GEOID": str})
    right = pd.read_csv(actual, dtype={"GEOID": str})
    columns = list(left.columns)
    missing = set(columns) - set(right.columns)
    assert not missing, f"{actual}: missing columns {sorted(missing)}"
    left = left.sort_values(keys).reset_index(drop=True)
    right = right.sort_values(keys).reset_index(drop=True)
    assert len(left) == len(right), f"{actual}: row count differs"
    for column in columns:
        if pd.api.types.is_numeric_dtype(left[column]):
            a = pd.to_numeric(left[column], errors="coerce").to_numpy(float)
            b = pd.to_numeric(right[column], errors="coerce").to_numpy(float)
            tolerance = (column_tolerances or {}).get(column, numeric_tolerance)
            assert np.allclose(a, b, atol=tolerance, rtol=0, equal_nan=True), (
                f"{actual}: {column} differs by {np.nanmax(np.abs(a-b))}"
            )
        else:
            assert left[column].fillna("").tolist() == right[column].fillna("").tolist(), (
                f"{actual}: {column} differs"
            )
    print(f"OK {actual.relative_to(ROOT)} ({len(left)} rows)")


def main() -> None:
    study = pd.read_csv(ROOT / "data/derived/study_area_tracts.csv", dtype={"GEOID": str})
    included = study.loc[study.included_in_paper, "GEOID"]
    acs_geoids = pd.read_csv(ROOT / "data/derived/acs_context_tract.csv", dtype={"GIDTR": str}).GIDTR
    assert len(study) == 261 and study.GEOID.is_unique
    assert len(included) == len(acs_geoids) == 259 and set(included) == set(acs_geoids)
    assert study.exclusion_reason.value_counts().to_dict() == {
        "included": 259, "missing_acs_median_income": 1, "zero_2020_population": 1,
    }
    assert study.loc[study.included_in_paper, "overdose_calls_2022_07_to_2026_06"].sum() == 6734
    print("OK study area: 259 of 261 Fire-service tracts, 6,734 held-window calls")

    pre = pd.read_csv(ROOT / "data/derived/candidate_panel_259.csv", dtype={"GEOID": str})
    extended = pd.read_csv(ROOT / "data/derived/bpr_candidate_panel_259_through_2026.csv", dtype={"GEOID": str})
    assert len(pre) == 259 * 43 and len(extended) == 259 * 49
    assert pre.GEOID.nunique() == extended.GEOID.nunique() == 259
    assert not pre.duplicated(["GEOID", "year", "month"]).any()
    assert not extended.duplicated(["GEOID", "year", "month"]).any()
    before = extended.loc[extended.year.le(2025), pre.columns].sort_values(["GEOID", "year", "month"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(before, pre.sort_values(["GEOID", "year", "month"]).reset_index(drop=True),
                                  check_dtype=False, atol=1e-12, rtol=1e-12)
    import json
    from paper_repro.forecast import FOUR
    summary = json.loads((FROZEN / "selection/bpr_greedy_summary.json").read_text())
    assert set(summary) == {"selection_rule", "selected_four", "selected_2024",
                            "selected_2025", "best_2024_path_size"}
    assert summary["selected_four"] == list(FOUR)
    trials = pd.read_csv(FROZEN / "selection/bpr_greedy_2024_trials.csv")
    path = pd.read_csv(FROZEN / "selection/bpr_greedy_2024_path.csv")
    assert len(trials) == 68 and path.n_features.tolist() == list(range(12, 3, -1))
    assert int(path.loc[path.score.idxmax(), "n_features"]) == 5
    assert summary["best_2024_path_size"] == 5
    for n in range(12, 4, -1):
        step = trials.loc[trials.from_n.eq(n)].sort_values(["score", "rmse", "removed"], ascending=[False, True, True])
        chosen = path.loc[path.n_features.eq(n - 1)].iloc[0]
        assert chosen.removed == step.iloc[0].removed
        assert np.isclose(chosen.score, step.iloc[0].score)
    print("OK pre-2026 selection input and 68-trial BPR-guided path")

    comparisons = {
        "model_metrics.csv": ["model"],
        "model_predictions.csv": ["month", "GEOID"],
        "poisson_2025_selection.csv": ["candidate", "scale"],
        "monthly_bpr.csv": ["month", "capacity"],
        "origin_uncertainty.csv": ["metric"],
        "contextual_cells.csv": ["model", "demand_cluster", "acs_cluster"],
        "acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv": ["GEOID"],
        "acs_typology/acs_7var_k3_cluster_profile_stability_summary.csv": ["cluster"],
        "demand_typology/reference_cluster_assignments.csv": ["GEOID"],
        "demand_typology/bootstrap_cluster_summary.csv": ["cluster"],
        "typology_selection/acs_k2_k8_candidate_metrics.csv": ["k"],
        "typology_selection/demand_k2_k8_candidate_diagnostics.csv": ["k"],
        "contextual_audit/discordance_omnibus_tests.csv": ["metric"],
        "contextual_audit/discordance_cell_tests.csv": ["metric", "cell"],
        "contextual_audit/acs_dimension_omnibus_tests.csv": ["dimension", "metric"],
        "contextual_audit/acs_dimension_tertile_stratification.csv": ["audit", "stratum"],
        "contextual_audit/acs_typology_omnibus_tests.csv": ["dimension", "metric"],
        "contextual_audit/acs_typology_stratification.csv": ["audit", "stratum"],
        "contextual_audit/tract_level_audit_data.csv": ["GEOID"],
        "temporal_validation/metrics_overall.csv": ["model"],
        "temporal_validation/metrics_by_origin.csv": ["target_month", "model"],
        "temporal_validation/fit_diagnostics.csv": ["target_month"],
        "figures/acs_k3_by_demand_k5_overlap_counts.csv": ["cluster_label"],
        "figures/acs_k3_by_demand_k5_overlap_enrichment.csv": ["cluster_label"],
    }
    for relative, keys in comparisons.items():
        tolerance = 1e-7
        columns = None
        if relative == "typology_selection/demand_k2_k8_candidate_diagnostics.csv":
            columns = {"bootstrap_ari_mean": 1e-4, "bootstrap_ari_lower_95": 1e-3}
        table_equal(FROZEN / relative, REPRO / relative, keys, tolerance, columns)
    metrics = pd.read_csv(REPRO / "model_metrics.csv").set_index("model")
    assert metrics.loc["care_ebm_additive", "n"] == 1554
    assert metrics.bpr_10.idxmax() == metrics.bpr_20.idxmax() == "care_ebm_additive"
    assert metrics.mae.idxmin() == metrics.rmse.idxmin() == "xgb_poisson_expanded"
    assert metrics.bpr_5.idxmax() == "xgboost_four_input"
    selected_poisson = pd.read_csv(REPRO / "poisson_2025_selection.csv").iloc[0]
    assert (selected_poisson.candidate, selected_poisson.scale,
            selected_poisson.max_depth, selected_poisson.n_estimators) == (2, 0.8, 3, 500)
    acs = pd.read_csv(REPRO / "contextual_audit/acs_dimension_tertile_stratification.csv")
    assert len(acs) == 18 and acs.delta_mae.gt(0).all()

    for relative in (
        "extracted_images/fig-005-additive.png", "acs-demand_crossover-tract.png",
        "panels/ebm_2026_panel_a_added_value.png",
        "panels/ebm_2026_panel_b_top10_coverage.png",
        "panels/ebm_2026_panel_c_top10_frequency.png", "traj.png",
    ):
        assert (REPRO / "manuscript_figures" / relative).stat().st_size > 1000
        assert (FROZEN / "figures" / relative).stat().st_size > 1000
    for name in ("table1_forecast.tex", "table2_sources.tex", "table3_discordance_tests.tex",
                 "table4_acs_tertiles.tex", "table5_acs_tests.tex", "table6_monthly_bpr.tex",
                 "table7_uncertainty.tex"):
        assert (REPRO / "tables" / name).read_text() == (FROZEN / "tables" / name).read_text(), name
    print("All 259-tract BPR-guided reproduction checks passed.")


if __name__ == "__main__":
    main()
