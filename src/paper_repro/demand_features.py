#!/usr/bin/env python3
"""Test whether explicit cumulative demand separates high-volume tracts.

This is an outcome-only, all-tract sensitivity analysis.  It retains the five
quarterly demand-signature dimensions and adds log cumulative calls as a sixth,
equally weighted dimension.  No ACS, population, or post-2025 data is used.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, silhouette_samples, silhouette_score


ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "data/derived/fire_tract_month.csv"
OUT = ROOT / "results/reproduced/demand_feature_diagnostics"
PERIODS = ["2022Q3", "2022Q4"] + [f"{year}Q{quarter}" for year in range(2023, 2026) for quarter in range(1, 5)]
FEATURES = [
    "log1p_total_fire_overdose_calls",
    "mean_log1p_calls_when_active",
    "active_period_share",
    "mad_log1p_period_calls",
    "recent_vs_early_log_call_change",
    "top_two_period_call_share",
]
K_VALUES = [3, 4, 5]
SEED = 20260815
BOOTSTRAPS = 500
SUBSAMPLE_FRACTION = 0.80


def quarterly_totals(panel: pd.DataFrame) -> pd.DataFrame:
    data = panel.copy()
    data["date"] = pd.to_datetime(dict(year=data["year"], month=data["month"], day=1))
    data = data.loc[data["date"].between("2022-07-01", "2025-12-01")].copy()
    data["period"] = data["year"].astype(str) + "Q" + (((data["month"] - 1) // 3) + 1).astype(str)
    totals = data.groupby(["GEOID", "period"], as_index=False)["fire_overdose_calls"].sum()
    if totals["GEOID"].nunique() != 235:
        raise ValueError("Expected 235 Fire-service tracts.")
    observed = totals.groupby("GEOID")["period"].agg(set)
    if not all(values == set(PERIODS) for values in observed):
        raise ValueError("Quarterly panel is incomplete for one or more tracts.")
    totals["period"] = pd.Categorical(totals["period"], PERIODS, ordered=True)
    return totals.sort_values(["GEOID", "period"])


def signatures(totals: pd.DataFrame, periods: list[str] = PERIODS) -> pd.DataFrame:
    edge = int(np.ceil(len(periods) / 3))
    rows = []
    for geoid, tract in totals.groupby("GEOID", sort=True):
        calls = tract.set_index("period").loc[periods, "fire_overdose_calls"].to_numpy(dtype=float)
        logs = np.log1p(calls)
        active = calls > 0
        total = calls.sum()
        median = np.median(logs)
        rows.append({
            "GEOID": geoid,
            "total_fire_overdose_calls": int(total),
            "active_period_count": int(active.sum()),
            "log1p_total_fire_overdose_calls": float(np.log1p(total)),
            "mean_log1p_calls_when_active": float(logs[active].mean()) if active.any() else 0.0,
            "active_period_share": float(active.mean()),
            "mad_log1p_period_calls": float(np.median(np.abs(logs - median))),
            "recent_vs_early_log_call_change": float(logs[-edge:].mean() - logs[:edge].mean()),
            "top_two_period_call_share": float(np.sort(calls)[-2:].sum() / total) if total else 0.0,
        })
    return pd.DataFrame(rows)


def average_pairwise_squared_distance(values: np.ndarray) -> float:
    delta = values[:, None, :] - values[None, :, :]
    distances = np.sum(delta**2, axis=2)
    return float(distances[np.triu_indices(len(values), k=1)].mean())


def build_inputs(features: pd.DataFrame) -> tuple[np.ndarray, pd.DataFrame]:
    target = 1 / len(FEATURES)
    blocks, audit = [], []
    for name in FEATURES:
        block = features[[name]].to_numpy(dtype=float)
        before = average_pairwise_squared_distance(block)
        scale = np.sqrt(target / before)
        blocks.append(block * scale)
        audit.append({"feature": name, "target_distance_share": target, "before_scaling": before,
                      "scale": scale, "after_scaling": scale**2 * before})
    return np.column_stack(blocks), pd.DataFrame(audit)


def relabel_by_volume(labels: np.ndarray, features: pd.DataFrame) -> np.ndarray:
    order = (pd.DataFrame({"cluster": labels, "volume": features["total_fire_overdose_calls"]})
             .groupby("cluster")["volume"].mean().sort_values().index.tolist())
    mapping = {old: new for new, old in enumerate(order, start=1)}
    return np.asarray([mapping[label] for label in labels], dtype=int)


def kmeans_labels(x: np.ndarray, features: pd.DataFrame, k: int, n_init: int = 100) -> np.ndarray:
    return relabel_by_volume(KMeans(n_clusters=k, n_init=n_init, random_state=SEED).fit_predict(x), features)


def ward_labels(x: np.ndarray, features: pd.DataFrame, k: int) -> np.ndarray:
    return relabel_by_volume(fcluster(linkage(x, method="ward"), t=k, criterion="maxclust"), features)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(PANEL, dtype={"GEOID": str})
    totals = quarterly_totals(panel)
    features = signatures(totals)
    x, audit = build_inputs(features)
    candidate_rows, stability_rows, profile_rows, assignment_rows = [], [], [], []
    for k in K_VALUES:
        labels = kmeans_labels(x, features, k)
        ward = ward_labels(x, features, k)
        silhouettes = silhouette_samples(x, labels)
        candidate_rows.append({
            "k": k, "mean_silhouette": silhouette_score(x, labels),
            "calinski_harabasz": calinski_harabasz_score(x, labels),
            "minimum_cluster_size": int(pd.Series(labels).value_counts().min()),
            "negative_silhouette_share": float((silhouettes < 0).mean()),
            "kmeans_ward_adjusted_rand_index": adjusted_rand_score(labels, ward),
        })
        assignment_rows.append(pd.DataFrame({"GEOID": features["GEOID"], "k": k,
                                              "demand_signature_cluster": labels, "silhouette": silhouettes,
                                              "ward_cluster": ward}))
        profile = features.copy()
        profile["demand_signature_cluster"] = labels
        cols = ["total_fire_overdose_calls", "active_period_count"] + FEATURES
        summary = profile.groupby("demand_signature_cluster")[cols].agg(["mean", "median", "std", "count"])
        summary.columns = ["_".join(item).rstrip("_") for item in summary.columns]
        summary = summary.reset_index()
        summary.insert(0, "k", k)
        profile_rows.append(summary)
        rng = np.random.default_rng(SEED + k)
        sample_size = int(np.floor(SUBSAMPLE_FRACTION * len(features)))
        for draw in range(BOOTSTRAPS):
            idx = np.sort(rng.choice(len(features), size=sample_size, replace=False))
            sample = kmeans_labels(x[idx], features.iloc[idx].reset_index(drop=True), k, n_init=20)
            stability_rows.append({"k": k, "stability_type": "tract_subsample", "draw": draw + 1,
                                   "adjusted_rand_index_vs_full": adjusted_rand_score(labels[idx], sample)})
        for period in PERIODS:
            retained = [item for item in PERIODS if item != period]
            perturbed = signatures(totals.loc[totals["period"].isin(retained)], retained)
            perturbed = perturbed.set_index("GEOID").loc[features["GEOID"]].reset_index()
            perturbed_x, _ = build_inputs(perturbed)
            perturbed_labels = kmeans_labels(perturbed_x, perturbed, k)
            stability_rows.append({"k": k, "stability_type": "omit_one_period", "draw": period,
                                   "adjusted_rand_index_vs_full": adjusted_rand_score(labels, perturbed_labels)})

    candidates = pd.DataFrame(candidate_rows)
    stability = pd.DataFrame(stability_rows)
    profiles = pd.concat(profile_rows, ignore_index=True)
    assignments = pd.concat(assignment_rows, ignore_index=True)
    stability_summary = stability.groupby(["k", "stability_type"])["adjusted_rand_index_vs_full"].agg(["mean", "median", "min", "max"]).reset_index()
    candidates.to_csv(OUT / "candidate_comparison.csv", index=False)
    stability.to_csv(OUT / "stability_draws.csv", index=False)
    stability_summary.to_csv(OUT / "stability_summary.csv", index=False)
    profiles.to_csv(OUT / "cluster_profiles.csv", index=False)
    assignments.to_csv(OUT / "cluster_assignments.csv", index=False)
    audit.to_csv(OUT / "input_distance_audit.csv", index=False)
    report = [
        "# Quarterly outcome-only demand signatures with explicit cumulative volume\n",
        "All 235 Fire-service tracts and 14 complete quarters (Q3 2022--Q4 2025) are included. The six equally weighted clustering dimensions are log cumulative calls, conditional active-quarter intensity, persistence, robust volatility, recent-versus-early change, and burstiness. Exact-zero histories receive neutral zero signature values. No ACS, population, or 2026 data enters.\n",
        "## Candidate comparison\n", candidates.to_markdown(index=False, floatfmt=".4f"),
        "\n## Stability summaries\n", stability_summary.to_markdown(index=False, floatfmt=".4f"),
        "\n## Interpretation guardrail\n",
        "This is a sensitivity analysis for operational demand segmentation. Its cumulative-volume dimension makes magnitude an explicit part of the objective; it does not establish future risk, causality, or service need beyond recorded Fire overdose-response calls.\n",
    ]
    (OUT / "RESULTS.md").write_text("\n".join(report))
    (OUT / "metadata.json").write_text(json.dumps({"training_cutoff": "2025-12", "heldout_2026_used": False,
        "features": FEATURES, "feature_distance_weights": "equal (1/6 each)", "k_values": K_VALUES,
        "bootstrap_repetitions": BOOTSTRAPS}, indent=2) + "\n")


if __name__ == "__main__":
    main()
