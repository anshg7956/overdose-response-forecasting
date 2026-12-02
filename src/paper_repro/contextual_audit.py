#!/usr/bin/env python3
"""Formal discordance-cell tests and tract-level ACS stratification audit.

Inference is performed at the tract level.  The six held-out months are first
aggregated within tract, and permutations shuffle static tract labels rather
than treating 1,410 tract-months as independent observations.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/contextual_audit"
PREDICTIONS = ROOT / "results/reproduced/model_predictions.csv"
ACS_SOURCE = ROOT / "data/derived/acs_context_tract.csv"
ACS_LABELS = (
    ROOT
    / "results/reproduced/acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv"
)
DEMAND_LABELS = (
    ROOT
    / "results/reproduced/demand_typology/reference_cluster_assignments.csv"
)

N_PERMUTATIONS = 20_000
N_BOOTSTRAP = 10_000
SEED = 20261119
K = 10

ACS_DIMENSIONS = {
    "Poverty share": "pct_Prs_Blw_Pov_Lev_ACS__",
    "Non-Hispanic Black share": "pct_NH_Blk_alone_ACS__",
    "Uninsured share": "Pct_No_Health_Ins_CALCULATED_ACS__",
    "Renter share": "pct_Renter_Occp_HU_ACS__",
    "Median household income": "Med_HHD_Inc_Thousands_ACS__",
    "Age 25--44 share": "pct_Pop_25_44_ACS__",
}


def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    frame = pd.read_csv(PREDICTIONS, dtype={"GEOID": str})
    frame["GEOID"] = frame.GEOID.astype(str).str.zfill(11)
    frame = frame.rename(
        columns={
            "care_ebm_additive": "care_prediction",
            "three_month_persistence": "persistence_prediction",
        }
    )
    required = [
        "GEOID",
        "month",
        "true_value",
        "care_prediction",
        "persistence_prediction",
    ]
    missing = set(required) - set(frame.columns)
    if missing:
        raise ValueError(f"Prediction data missing fields: {sorted(missing)}")
    frame = frame[required].copy()
    if len(frame) != 1_410 or frame.GEOID.nunique() != 235:
        raise ValueError("Expected six origins for 235 tracts.")

    acs_labels = pd.read_csv(ACS_LABELS, dtype={"GEOID": str})[
        ["GEOID", "reference_cluster_label"]
    ].rename(columns={"reference_cluster_label": "acs_typology"})
    acs_labels["GEOID"] = acs_labels.GEOID.str.zfill(11)
    demand = pd.read_csv(DEMAND_LABELS, dtype={"GEOID": str})[
        ["GEOID", "cluster_label"]
    ].rename(columns={"cluster_label": "demand_typology"})
    demand["GEOID"] = demand.GEOID.str.zfill(11)

    # Use the same compact 2022 PDB (2016-2020 ACS) values used for the
    # socioeconomic typology; see docs/DATA_PROVENANCE.md.
    static = pd.read_csv(ACS_SOURCE, dtype={"GIDTR": str})[
        ["GIDTR", *ACS_DIMENSIONS.values()]
    ].rename(columns={"GIDTR": "GEOID"})
    static["GEOID"] = static.GEOID.str.zfill(11)
    static = static.loc[static.GEOID.isin(frame.GEOID.unique())].copy()
    if static.GEOID.duplicated().any():
        raise ValueError("Frozen ACS source contains duplicate tract rows.")
    tract_data = acs_labels.merge(demand, on="GEOID", validate="one_to_one").merge(
        static, on="GEOID", validate="one_to_one"
    )
    if len(tract_data) != 235 or tract_data.isna().any().any():
        raise ValueError("Expected complete contextual data for all 235 tracts.")
    return frame.sort_values(["month", "GEOID"]), tract_data


def tie_aware_membership(frame: pd.DataFrame, score: str, k: int) -> pd.Series:
    pieces = []
    for _, group in frame.groupby("month", sort=True):
        values = group[score].to_numpy(float)
        k_month = min(k, len(group))
        cutoff = np.sort(values)[-k_month]
        above = values > cutoff
        tied = values == cutoff
        remaining = k_month - int(above.sum())
        weights = np.zeros(len(group), dtype=float)
        weights[above] = 1.0
        if remaining > 0:
            weights[tied] = remaining / int(tied.sum())
        pieces.append(pd.Series(weights, index=group.index))
    return pd.concat(pieces).sort_index()


def add_audit_quantities(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["care_abs_error"] = (frame.true_value - frame.care_prediction).abs()
    frame["persistence_abs_error"] = (
        frame.true_value - frame.persistence_prediction
    ).abs()
    frame["delta_abs_error"] = frame.care_abs_error - frame.persistence_abs_error
    frame["care_signed_error"] = frame.care_prediction - frame.true_value
    frame["care_top10"] = tie_aware_membership(frame, "care_prediction", K)
    frame["persistence_top10"] = tie_aware_membership(
        frame, "persistence_prediction", K
    )
    frame["actual_top10"] = tie_aware_membership(frame, "true_value", K)
    frame["selection_gap"] = frame.care_top10 - frame.actual_top10
    return frame


def tract_summary(frame: pd.DataFrame, context: pd.DataFrame) -> pd.DataFrame:
    summary = (
        frame.groupby("GEOID", as_index=False)
        .agg(
            care_mae=("care_abs_error", "mean"),
            persistence_mae=("persistence_abs_error", "mean"),
            delta_mae=("delta_abs_error", "mean"),
            care_signed_error=("care_signed_error", "mean"),
            care_selection_rate=("care_top10", "mean"),
            realized_top10_rate=("actual_top10", "mean"),
            selection_gap=("selection_gap", "mean"),
        )
    )
    return summary.merge(context, on="GEOID", validate="one_to_one")


def between_group_ss(values: np.ndarray, labels: np.ndarray) -> float:
    grand = float(np.mean(values))
    total = 0.0
    for label in np.unique(labels):
        group = values[labels == label]
        total += len(group) * float((group.mean() - grand) ** 2)
    return total


def omnibus_permutation(
    values: np.ndarray,
    labels: np.ndarray,
    rng: np.random.Generator,
) -> tuple[float, float, float]:
    observed = between_group_ss(values, labels)
    total_ss = float(np.square(values - values.mean()).sum())
    exceed = 0
    for _ in range(N_PERMUTATIONS):
        permuted = rng.permutation(labels)
        exceed += between_group_ss(values, permuted) >= observed - 1e-15
    p_value = (exceed + 1) / (N_PERMUTATIONS + 1)
    eta_squared = observed / total_ss if total_ss > 0 else 0.0
    return observed, eta_squared, p_value


def bh_adjust(p_values: pd.Series) -> pd.Series:
    values = p_values.to_numpy(float)
    order = np.argsort(values)
    adjusted = np.empty(len(values), dtype=float)
    running = 1.0
    for rank_index in range(len(values) - 1, -1, -1):
        original_index = order[rank_index]
        rank = rank_index + 1
        candidate = values[original_index] * len(values) / rank
        running = min(running, candidate)
        adjusted[original_index] = min(running, 1.0)
    return pd.Series(adjusted, index=p_values.index)


def bootstrap_mean_interval(values: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    draws = rng.choice(values, size=(N_BOOTSTRAP, len(values)), replace=True).mean(axis=1)
    return float(np.quantile(draws, 0.025)), float(np.quantile(draws, 0.975))


def discordance_tests(tracts: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    work = tracts.copy()
    work["cell"] = work.acs_typology + " / " + work.demand_typology
    labels = work.cell.to_numpy()
    rng = np.random.default_rng(SEED)
    omnibus_rows = []
    for metric in ("care_mae", "delta_mae", "selection_gap"):
        statistic, eta_squared, p_value = omnibus_permutation(
            work[metric].to_numpy(float), labels, rng
        )
        omnibus_rows.append(
            {
                "metric": metric,
                "n_tracts": len(work),
                "n_observed_cells": work.cell.nunique(),
                "between_cell_ss": statistic,
                "eta_squared": eta_squared,
                "permutation_p": p_value,
                "permutations": N_PERMUTATIONS,
                "unit": "tract-level six-month mean",
            }
        )

    cell_rows = []
    unique_cells = sorted(work.cell.unique())
    for metric in ("care_mae", "delta_mae", "selection_gap"):
        values = work[metric].to_numpy(float)
        grand = values.mean()
        observed = {
            cell: float(work.loc[work.cell.eq(cell), metric].mean() - grand)
            for cell in unique_cells
        }
        exceed = {cell: 0 for cell in unique_cells}
        for _ in range(N_PERMUTATIONS):
            permuted = rng.permutation(labels)
            for cell in unique_cells:
                difference = float(values[permuted == cell].mean() - grand)
                exceed[cell] += abs(difference) >= abs(observed[cell]) - 1e-15
        for cell in unique_cells:
            subset = work.loc[work.cell.eq(cell), metric].to_numpy(float)
            low, high = bootstrap_mean_interval(subset, rng)
            cell_rows.append(
                {
                    "metric": metric,
                    "cell": cell,
                    "n_tracts": len(subset),
                    "cell_mean": float(subset.mean()),
                    "grand_mean": float(grand),
                    "cell_minus_grand": observed[cell],
                    "bootstrap_95_low": low,
                    "bootstrap_95_high": high,
                    "permutation_p": (exceed[cell] + 1) / (N_PERMUTATIONS + 1),
                }
            )
    cells = pd.DataFrame(cell_rows)
    cells["fdr_q_within_metric"] = cells.groupby("metric")["permutation_p"].transform(
        bh_adjust
    )
    omnibus = pd.DataFrame(omnibus_rows)
    omnibus["fdr_q_across_metrics"] = bh_adjust(omnibus["permutation_p"])
    cells["fdr_q_across_all_cells_and_metrics"] = bh_adjust(cells["permutation_p"])
    return omnibus, cells


def tie_aware_components(frame: pd.DataFrame, score: str, k: int) -> tuple[float, float]:
    values = frame[score].to_numpy(float)
    actual = frame.true_value.to_numpy(float)
    k = min(k, len(frame))
    cutoff = np.sort(values)[-k]
    above = values > cutoff
    tied = values == cutoff
    remaining = k - int(above.sum())
    captured = float(actual[above].sum())
    if remaining > 0:
        captured += float(remaining / int(tied.sum()) * actual[tied].sum())
    return captured, float(np.sort(actual)[-k:].sum())


def stratified_metrics(
    frame: pd.DataFrame,
    tract_labels: pd.DataFrame,
    label_column: str,
    audit_name: str,
) -> pd.DataFrame:
    work = frame.merge(
        tract_labels[["GEOID", label_column]], on="GEOID", validate="many_to_one"
    )
    rows = []
    total_tracts = tract_labels.GEOID.nunique()
    for label, group in work.groupby(label_column, sort=False):
        n_tracts = group.GEOID.nunique()
        proportional_k = max(1, int(round(K * n_tracts / total_tracts)))
        care_captured = care_oracle = persistence_captured = persistence_oracle = 0.0
        for _, month in group.groupby("month", sort=True):
            got, possible = tie_aware_components(month, "care_prediction", proportional_k)
            care_captured += got
            care_oracle += possible
            got, possible = tie_aware_components(
                month, "persistence_prediction", proportional_k
            )
            persistence_captured += got
            persistence_oracle += possible
        realized_mass = float(group.actual_top10.sum())
        care_coverage = (
            float((group.actual_top10 * group.care_top10).sum()) / realized_mass
            if realized_mass
            else np.nan
        )
        persistence_coverage = (
            float((group.actual_top10 * group.persistence_top10).sum()) / realized_mass
            if realized_mass
            else np.nan
        )
        rows.append(
            {
                "audit": audit_name,
                "stratum": str(label),
                "n_tracts": n_tracts,
                "n_tract_months": len(group),
                "proportional_monthly_capacity": proportional_k,
                "care_mae": float(group.care_abs_error.mean()),
                "persistence_mae": float(group.persistence_abs_error.mean()),
                "delta_mae": float(group.delta_abs_error.mean()),
                "care_signed_error": float(group.care_signed_error.mean()),
                "care_top10_selection_rate": float(group.care_top10.mean()),
                "realized_top10_rate": float(group.actual_top10.mean()),
                "selection_gap": float(group.selection_gap.mean()),
                "care_realized_top10_coverage": care_coverage,
                "persistence_realized_top10_coverage": persistence_coverage,
                "coverage_gain": care_coverage - persistence_coverage,
                "care_within_stratum_bpr": care_captured / care_oracle,
                "persistence_within_stratum_bpr": persistence_captured
                / persistence_oracle,
            }
        )
    return pd.DataFrame(rows)


def make_tertiles(context: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    labels = context[["GEOID"]].copy()
    ranges = []
    ordered_labels = ["Low", "Middle", "High"]
    for display, column in ACS_DIMENSIONS.items():
        label_column = f"tertile__{column}"
        labels[label_column] = pd.qcut(
            context[column], q=3, labels=ordered_labels, duplicates="raise"
        ).astype(str)
        for label in ordered_labels:
            values = context.loc[labels[label_column].eq(label).to_numpy(), column]
            ranges.append(
                {
                    "dimension": display,
                    "source_column": column,
                    "stratum": label,
                    "n_tracts": len(values),
                    "minimum": float(values.min()),
                    "maximum": float(values.max()),
                    "median": float(values.median()),
                }
            )
    return labels, pd.DataFrame(ranges)


def acs_audit(
    frame: pd.DataFrame,
    tracts: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    typology = stratified_metrics(frame, tracts, "acs_typology", "ACS typology")
    tertile_labels, ranges = make_tertiles(tracts)
    tables = []
    tract_for_tests = tracts[["GEOID", "care_mae", "delta_mae", "selection_gap"]].merge(
        tertile_labels, on="GEOID", validate="one_to_one"
    )
    test_rows = []
    rng = np.random.default_rng(SEED + 1)
    for display, column in ACS_DIMENSIONS.items():
        label_column = f"tertile__{column}"
        table = stratified_metrics(frame, tertile_labels, label_column, display)
        table = table.merge(
            ranges.loc[ranges.dimension.eq(display), ["stratum", "minimum", "maximum", "median"]],
            on="stratum",
            validate="one_to_one",
        )
        tables.append(table)
        labels = tract_for_tests[label_column].to_numpy()
        for metric in ("care_mae", "delta_mae", "selection_gap"):
            statistic, eta_squared, p_value = omnibus_permutation(
                tract_for_tests[metric].to_numpy(float), labels, rng
            )
            test_rows.append(
                {
                    "dimension": display,
                    "metric": metric,
                    "between_tertile_ss": statistic,
                    "eta_squared": eta_squared,
                    "permutation_p": p_value,
                }
            )
    tests = pd.DataFrame(test_rows)
    tests["fdr_q_within_metric"] = tests.groupby("metric")["permutation_p"].transform(
        bh_adjust
    )

    typology_tests = []
    labels = tracts.acs_typology.to_numpy()
    for metric in ("care_mae", "delta_mae", "selection_gap"):
        statistic, eta_squared, p_value = omnibus_permutation(
            tracts[metric].to_numpy(float), labels, rng
        )
        typology_tests.append(
            {
                "dimension": "ACS typology",
                "metric": metric,
                "between_group_ss": statistic,
                "eta_squared": eta_squared,
                "permutation_p": p_value,
            }
        )
    typology_tests = pd.DataFrame(typology_tests)
    typology_tests["fdr_q_across_metrics"] = bh_adjust(
        typology_tests["permutation_p"]
    )
    tests["fdr_q_across_all_dimensions_and_metrics"] = bh_adjust(
        tests["permutation_p"]
    )
    return typology, pd.concat(tables, ignore_index=True), tests, typology_tests


def write_summary(
    discordance_omnibus: pd.DataFrame,
    discordance_cells: pd.DataFrame,
    acs_typology: pd.DataFrame,
    acs_tertiles: pd.DataFrame,
    acs_tests: pd.DataFrame,
    typology_tests: pd.DataFrame,
) -> None:
    text = "# Contextual and ACS-stratified audit\n\n"
    text += (
        "All inferential tests use the tract as the unit: each tract's six held-out "
        "months are averaged before labels are permuted. Results are descriptive "
        "area-level audits and do not identify individual-level disparate impact.\n\n"
    )
    text += (
        "`delta_mae` is CARE-EBM MAE minus three-month-persistence MAE, so negative "
        "values favor CARE-EBM. `selection_gap` is tie-aware CARE-EBM top-10 "
        "selection frequency minus realized top-10 frequency. The smallest attainable "
        "Monte Carlo p-value is 1 / 20,001. Demographic dimensions use tertiles of "
        "the same compact 2022 PDB (2016--2020 ACS) values used to derive "
        "the socioeconomic typology (see docs/DATA_PROVENANCE.md).\n\n"
    )
    text += "## Discordance-cell omnibus tests\n\n"
    text += discordance_omnibus.round(5).to_markdown(index=False) + "\n\n"
    text += "## FDR-significant discordance cells\n\n"
    significant = discordance_cells.loc[discordance_cells.fdr_q_within_metric.lt(0.05)]
    text += (
        significant.round(5).to_markdown(index=False)
        if len(significant)
        else "No cell-level test remained significant at FDR q < 0.05."
    )
    text += "\n\n## ACS typology metrics\n\n"
    text += acs_typology.round(4).to_markdown(index=False) + "\n\n"
    text += "## ACS typology omnibus tests\n\n"
    text += typology_tests.round(5).to_markdown(index=False) + "\n\n"
    text += "## ACS dimension omnibus tests\n\n"
    text += acs_tests.round(5).to_markdown(index=False) + "\n\n"
    text += "## ACS tertile metrics\n\n"
    text += acs_tertiles.round(4).to_markdown(index=False) + "\n"
    (OUT / "SUMMARY.md").write_text(text)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    predictions, context = load_data()
    predictions = add_audit_quantities(predictions)
    tracts = tract_summary(predictions, context)

    discordance_omnibus, discordance_cells = discordance_tests(tracts)
    acs_typology, acs_tertiles, acs_tests, typology_tests = acs_audit(
        predictions, tracts
    )

    discordance_omnibus.to_csv(OUT / "discordance_omnibus_tests.csv", index=False)
    discordance_cells.to_csv(OUT / "discordance_cell_tests.csv", index=False)
    acs_typology.to_csv(OUT / "acs_typology_stratification.csv", index=False)
    acs_tertiles.to_csv(OUT / "acs_dimension_tertile_stratification.csv", index=False)
    acs_tests.to_csv(OUT / "acs_dimension_omnibus_tests.csv", index=False)
    typology_tests.to_csv(OUT / "acs_typology_omnibus_tests.csv", index=False)
    tracts.to_csv(OUT / "tract_level_audit_data.csv", index=False)
    (OUT / "metadata.json").write_text(
        json.dumps(
            {
                "unit_of_inference": "tract; six held-out months averaged within tract",
                "permutations": N_PERMUTATIONS,
                "bootstrap_draws": N_BOOTSTRAP,
                "seed": SEED,
                "top_k": K,
                "acs_source": str(ACS_SOURCE.relative_to(ROOT)),
                "acs_dimensions": ACS_DIMENSIONS,
            },
            indent=2,
        )
        + "\n"
    )
    write_summary(
        discordance_omnibus,
        discordance_cells,
        acs_typology,
        acs_tertiles,
        acs_tests,
        typology_tests,
    )
    print("Discordance omnibus tests")
    print(discordance_omnibus.to_string(index=False, float_format=lambda x: f"{x:.5f}"))
    print("\nACS typology stratification")
    print(acs_typology.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print("\nACS dimension tests")
    print(acs_tests.to_string(index=False, float_format=lambda x: f"{x:.5f}"))


if __name__ == "__main__":
    main()
