"""Tie-aware descriptive audit for the 15 typology cells (Figures 4 and 6)."""
from __future__ import annotations
from pathlib import Path
import numpy as np
import pandas as pd
from .forecast import ROOT
ACS = ROOT / "results/reproduced/acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv"
DEMAND = ROOT / "results/reproduced/demand_typology/reference_cluster_assignments.csv"
PREDICTIONS = ROOT / "results/reproduced/model_predictions.csv"
OUT = ROOT / "results/reproduced/contextual_cells.csv"
ACS_ORDER = ["Wealthy homeowners", "Young urban core", "Deep structural disadvantage"]
DEMAND_ORDER = ["No observed demand", "Sparse / intermittent demand", "Recurrent lower / declining demand", "Recurrent moderate / increasing demand", "High-volume persistent demand"]

def monthly_membership(frame: pd.DataFrame, score: str, output: str, k: int = 10) -> pd.DataFrame:
    pieces = []
    for month, group in frame.groupby("month", sort=True):
        values = group[score]
        cutoff = values.nlargest(k).iloc[-1]
        above = values.gt(cutoff)
        tied = values.eq(cutoff)
        remaining = k - int(above.sum())
        membership = pd.Series(0.0, index=group.index)
        membership.loc[above] = 1.0
        membership.loc[tied] = remaining / int(tied.sum())
        pieces.append(group[["GEOID", "month"]].assign(**{output: membership.to_numpy()}))
    return pd.concat(pieces, ignore_index=True)


def audit_cells(frame: pd.DataFrame, prediction: str, prefix: str) -> pd.DataFrame:
    acs = pd.read_csv(ACS, dtype={"GEOID": str})[
        ["GEOID", "reference_cluster_label"]
    ].rename(columns={"reference_cluster_label": "acs_cluster"})
    demand = pd.read_csv(DEMAND, dtype={"GEOID": str})[
        ["GEOID", "cluster_label"]
    ].rename(columns={"cluster_label": "demand_cluster"})
    work = frame.merge(acs, on="GEOID", validate="many_to_one").merge(
        demand, on="GEOID", validate="many_to_one"
    )
    for score, output in [
        (prediction, "ebm_top10_selected"),
        ("persistence_3mo", "persistence_top10_selected"),
        ("true_value", "actual_top10"),
    ]:
        work = work.merge(
            monthly_membership(work, score, output),
            on=["GEOID", "month"],
            validate="one_to_one",
        )
    work["ebm_absolute_error"] = (work.true_value - work[prediction]).abs()
    work["persistence_absolute_error"] = (
        work.true_value - work.persistence_3mo
    ).abs()
    work["ebm_signed_error"] = work.true_value - work[prediction]
    work["ebm_actual_top10_miss"] = work.actual_top10 * (1 - work.ebm_top10_selected)
    work["persistence_actual_top10_miss"] = work.actual_top10 * (
        1 - work.persistence_top10_selected
    )
    tract_counts = (
        work[["GEOID", "demand_cluster", "acs_cluster"]]
        .drop_duplicates()
        .groupby(["demand_cluster", "acs_cluster"], observed=True)
        .size()
        .rename("n_tracts")
    )
    summary = (
        work.groupby(["demand_cluster", "acs_cluster"], observed=True)
        .agg(
            n_tract_months=("true_value", "size"),
            EBM_MAE=("ebm_absolute_error", "mean"),
            persistence_MAE=("persistence_absolute_error", "mean"),
            EBM_mean_signed_error=("ebm_signed_error", "mean"),
            EBM_top10_selection_count=("ebm_top10_selected", "sum"),
            EBM_top10_selection_rate=("ebm_top10_selected", "mean"),
            actual_top10_appearances=("actual_top10", "sum"),
            EBM_actual_top10_misses=("ebm_actual_top10_miss", "sum"),
            persistence_actual_top10_misses=("persistence_actual_top10_miss", "sum"),
        )
        .join(tract_counts)
        .reset_index()
    )
    summary["delta_MAE"] = summary.EBM_MAE - summary.persistence_MAE
    summary["EBM_actual_top10_miss_rate"] = np.where(
        summary.actual_top10_appearances.gt(0),
        summary.EBM_actual_top10_misses / summary.actual_top10_appearances,
        np.nan,
    )
    summary["persistence_actual_top10_miss_rate"] = np.where(
        summary.actual_top10_appearances.gt(0),
        summary.persistence_actual_top10_misses / summary.actual_top10_appearances,
        np.nan,
    )
    summary["selection_gap"] = summary.EBM_top10_selection_rate - (
        summary.actual_top10_appearances / summary.n_tract_months
    )
    summary["recall_gain"] = (
        1 - summary.EBM_actual_top10_miss_rate
    ) - (1 - summary.persistence_actual_top10_miss_rate)
    complete_index = pd.MultiIndex.from_product(
        [DEMAND_ORDER, ACS_ORDER], names=["demand_cluster", "acs_cluster"]
    )
    summary = summary.set_index(["demand_cluster", "acs_cluster"]).reindex(
        complete_index
    ).reset_index()
    summary.insert(0, "model", prefix)
    return summary



def main() -> None:
    frame = pd.read_csv(PREDICTIONS, dtype={"GEOID": str}).rename(columns={"three_month_persistence": "persistence_3mo"})
    cells = audit_cells(frame, "care_ebm_additive", "interactions=0")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    cells.to_csv(OUT, index=False)
    print(cells[["demand_cluster", "acs_cluster", "delta_MAE", "selection_gap", "recall_gain"]].to_string(index=False))

if __name__ == "__main__":
    main()
