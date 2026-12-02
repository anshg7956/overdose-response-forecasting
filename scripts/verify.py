"""Check regenerated camera-ready results against the committed reference files."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "results/frozen"
REPRO = ROOT / "results/reproduced"


def table_equal(reference: Path, actual: Path, keys: list[str], numeric_tolerance: float = 1e-8) -> None:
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
            assert np.allclose(a, b, atol=numeric_tolerance, rtol=0, equal_nan=True), (
                f"{actual}: {column} differs by {np.nanmax(np.abs(a-b))}"
            )
        else:
            assert left[column].fillna("").tolist() == right[column].fillna("").tolist(), (
                f"{actual}: {column} differs"
            )
    print(f"OK {actual.relative_to(ROOT)} ({len(left)} rows)")


def main() -> None:
    table_equal(FROZEN / "model_metrics.csv", REPRO / "model_metrics.csv", ["model"])
    table_equal(FROZEN / "model_predictions.csv", REPRO / "model_predictions.csv", ["month", "GEOID"], 1e-7)
    table_equal(
        FROZEN / "acs_typology.csv",
        REPRO / "acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv",
        ["GEOID"],
    )
    table_equal(
        FROZEN / "demand_typology.csv",
        REPRO / "demand_typology/reference_cluster_assignments.csv",
        ["GEOID"],
    )
    table_equal(
        FROZEN / "discordance_omnibus.csv",
        REPRO / "contextual_audit/discordance_omnibus_tests.csv",
        ["metric"],
    )
    table_equal(FROZEN / "monthly_bpr.csv", REPRO / "monthly_bpr.csv", ["month", "capacity"])
    table_equal(FROZEN / "origin_uncertainty.csv", REPRO / "origin_uncertainty.csv", ["metric"])
    table_equal(
        FROZEN / "poisson_2025_selection.csv",
        REPRO / "poisson_2025_selection.csv",
        ["candidate", "scale"], 1e-7,
    )
    selection = pd.read_csv(REPRO / "poisson_2025_selection.csv").iloc[0]
    assert (selection.candidate, selection.scale, selection.max_depth, selection.n_estimators) == (3, 0.8, 3, 400)
    temporal = pd.read_csv(REPRO / "temporal_validation/metrics_overall.csv")
    blocked = temporal.loc[temporal.prediction_column.eq("ebm_temporal_internal_validation")].iloc[0]
    assert np.isclose(blocked.rmse, 0.6841836778854274, atol=1e-7)
    assert np.isclose(blocked.bpr_10, 0.8615916955017301, atol=1e-7)
    acs_tests = pd.read_csv(REPRO / "contextual_audit/acs_dimension_omnibus_tests.csv")
    age = acs_tests.loc[
        acs_tests.dimension.eq("Age 25--44 share") & acs_tests.metric.eq("delta_mae")
    ].iloc[0]
    assert np.isclose(age.fdr_q_across_all_dimensions_and_metrics, 0.005249737513124343, atol=1e-7)
    expected_figures = [
        "figure2_additive_main_effects.png",
        "acs_k3_by_demand_k5_discordance_matrix.png",
        "ebm_2026_panel_a_added_value.png",
        "ebm_2026_panel_b_top10_coverage.png",
        "ebm_2026_panel_c_top10_frequency.png",
    ]
    for name in expected_figures:
        assert (REPRO / "figures" / name).stat().st_size > 1000, name
    print("OK temporal sensitivity, ACS tertile test, and figure outputs")
    print("All camera-ready numerical checks passed.")


if __name__ == "__main__":
    main()
