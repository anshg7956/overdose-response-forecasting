#!/usr/bin/env python3
"""Formal robustness audit for the final seven-feature quarterly demand K=5 solution.

The audit uses the 235 Fire-service tracts and Q3 2022--Q4 2025 only. It
assesses cluster stability, tract-level membership uncertainty, co-clustering,
temporal perturbations, preprocessing sensitivity, and raw trajectories/medoids.
Recorded Fire overdose-response calls are an operational-demand measure, not a
measure of overdose risk, causal effect, or community need.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score, silhouette_samples, silhouette_score
from sklearn.preprocessing import RobustScaler, StandardScaler

from .demand_features import PANEL, PERIODS, SEED, signatures


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/demand_typology"
FIGURES = OUT / "figures"
K = 5
BOOTSTRAPS = 1_000
FEATURES = [
    "log1p_total_fire_overdose_calls",
    "mean_log1p_calls_when_active",
    "active_period_share",
    "mad_log1p_period_calls",
    "recent_vs_early_log_call_change",
    "top_two_period_call_share",
    "log1p_median_quarterly_calls",
]
LABELS = {
    1: "No observed demand",
    2: "Sparse / intermittent demand",
    3: "Recurrent lower / declining demand",
    4: "Recurrent moderate / increasing demand",
    5: "High-volume persistent demand",
}
COLORS = {1: "#6b7280", 2: "#60a5fa", 3: "#f59e0b", 4: "#ef4444", 5: "#7c3aed"}


def period_for(year: pd.Series, month: pd.Series) -> pd.Series:
    return year.astype(str) + "Q" + (((month - 1) // 3) + 1).astype(str)


def aggregate_quarters(panel: pd.DataFrame, retained_periods: list[str], omitted_months: set[tuple[int, int]] | None = None) -> pd.DataFrame:
    """Aggregate monthly data into a complete GEOID × retained-quarter panel."""
    data = panel.copy()
    data["period"] = period_for(data["year"], data["month"])
    data = data.loc[data["period"].isin(retained_periods)].copy()
    if omitted_months:
        keep = ~pd.MultiIndex.from_frame(data[["year", "month"]]).isin(list(omitted_months))
        data = data.loc[keep].copy()
    geoids = panel["GEOID"].drop_duplicates().sort_values().tolist()
    sums = data.groupby(["GEOID", "period"], as_index=False)["fire_overdose_calls"].sum()
    index = pd.MultiIndex.from_product([geoids, retained_periods], names=["GEOID", "period"])
    complete = sums.set_index(["GEOID", "period"]).reindex(index, fill_value=0).reset_index()
    complete["period"] = pd.Categorical(complete["period"], categories=retained_periods, ordered=True)
    return complete.sort_values(["GEOID", "period"]).reset_index(drop=True)


def feature_data(totals: pd.DataFrame, periods: list[str]) -> pd.DataFrame:
    data = signatures(totals, periods).sort_values("GEOID").reset_index(drop=True)
    wide = totals.pivot(index="GEOID", columns="period", values="fire_overdose_calls").loc[:, periods]
    median = wide.median(axis=1).rename("median_quarterly_calls")
    data = data.merge(median, left_on="GEOID", right_index=True, validate="one_to_one")
    data["log1p_median_quarterly_calls"] = np.log1p(data["median_quarterly_calls"])
    return data


def equal_pairwise_matrix(data: pd.DataFrame) -> np.ndarray:
    """Retain the selected feature representation's equal distance contribution."""
    target = 1 / len(FEATURES)
    blocks = []
    for feature in FEATURES:
        values = data[[feature]].to_numpy(float)
        delta = values[:, None, :] - values[None, :, :]
        mean_distance = float(np.sum(delta**2, axis=2)[np.triu_indices(len(values), k=1)].mean())
        blocks.append(values * np.sqrt(target / mean_distance))
    return np.column_stack(blocks)


def preprocessing_matrices(data: pd.DataFrame) -> dict[str, np.ndarray]:
    raw = data[FEATURES].to_numpy(float)
    lower, upper = np.quantile(raw, [.01, .99], axis=0)
    winsorized = np.clip(raw, lower, upper)
    return {
        "selected_equal_pairwise_distance": equal_pairwise_matrix(data),
        "z_score_standardization": StandardScaler().fit_transform(raw),
        "robust_iqr_standardization": RobustScaler(quantile_range=(25, 75)).fit_transform(raw),
        "winsorized_1st_99th_then_z_score": StandardScaler().fit_transform(winsorized),
    }


def relabel_by_volume(raw_labels: np.ndarray, data: pd.DataFrame) -> np.ndarray:
    order = (pd.DataFrame({"raw": raw_labels, "volume": data["total_fire_overdose_calls"]})
             .groupby("raw")["volume"].mean().sort_values().index.tolist())
    mapping = {old: new for new, old in enumerate(order, start=1)}
    return np.asarray([mapping[label] for label in raw_labels], dtype=int)


def fit_labels(matrix: np.ndarray, data: pd.DataFrame, random_state: int = SEED, n_init: int = 100) -> np.ndarray:
    raw = KMeans(n_clusters=K, n_init=n_init, random_state=random_state).fit_predict(matrix)
    return relabel_by_volume(raw, data)


def jaccard(reference_membership: np.ndarray, candidate_membership: np.ndarray) -> float:
    union = np.logical_or(reference_membership, candidate_membership).sum()
    return float(np.logical_and(reference_membership, candidate_membership).sum() / union) if union else 0.0


def align_to_reference(reference: np.ndarray, candidate: np.ndarray) -> tuple[np.ndarray, dict[int, int], np.ndarray]:
    """One-to-one Jaccard alignment of arbitrary candidate labels to reference labels."""
    score = np.array([[jaccard(reference == ref, candidate == cand) for cand in range(K)] for ref in range(K)])
    reference_index, candidate_index = linear_sum_assignment(-score)
    mapping = {int(candidate_label): int(reference_label) for reference_label, candidate_label in zip(reference_index, candidate_index)}
    aligned = np.asarray([mapping[int(label)] for label in candidate], dtype=int)
    return aligned, mapping, score


def best_match_jaccards(reference: np.ndarray, candidate: np.ndarray) -> dict[int, float]:
    return {cluster: max(jaccard(reference == cluster, candidate == other) for other in range(K))
            for cluster in range(K)}


def run_bootstrap(matrix: np.ndarray, reference: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    """Return 1,000 bootstrap summaries, tract membership probabilities, co-clustering."""
    rng = np.random.default_rng(SEED + 91_001)
    assignment_counts = np.zeros((len(reference), K), dtype=np.int32)
    co_cluster = np.zeros((len(reference), len(reference)), dtype=np.int32)
    rows = []
    for draw in range(1, BOOTSTRAPS + 1):
        index = rng.choice(len(matrix), size=len(matrix), replace=True)
        model = KMeans(n_clusters=K, n_init=10, random_state=int(rng.integers(0, 2**31 - 1))).fit(matrix[index])
        candidate = model.predict(matrix)
        aligned, _, _ = align_to_reference(reference - 1, candidate)
        aligned = aligned + 1
        assignment_counts[np.arange(len(reference)), aligned - 1] += 1
        co_cluster += (candidate[:, None] == candidate[None, :])
        best = best_match_jaccards(reference - 1, candidate)
        row = {"bootstrap_draw": draw}
        row.update({f"cluster_{cluster + 1}_best_match_jaccard": best[cluster] for cluster in range(K)})
        row["partition_ari_vs_reference"] = adjusted_rand_score(reference, aligned)
        rows.append(row)
    probabilities = assignment_counts / BOOTSTRAPS
    tract = pd.DataFrame(probabilities, columns=[f"probability_cluster_{cluster}" for cluster in range(1, K + 1)])
    tract["reference_cluster"] = reference
    tract["modal_bootstrap_cluster"] = probabilities.argmax(axis=1) + 1
    tract["reference_cluster_assignment_probability"] = probabilities[np.arange(len(reference)), reference - 1]
    tract["maximum_assignment_probability"] = probabilities.max(axis=1)
    entropy_terms = np.zeros_like(probabilities)
    positive = probabilities > 0
    entropy_terms[positive] = probabilities[positive] * np.log(probabilities[positive])
    tract["assignment_entropy"] = -np.sum(entropy_terms, axis=1)
    return pd.DataFrame(rows), tract, co_cluster / BOOTSTRAPS


def temporal_perturbations(panel: pd.DataFrame, reference_data: pd.DataFrame, reference_labels: np.ndarray) -> pd.DataFrame:
    """Refit after one month or one complete calendar quarter is removed."""
    rows = []
    monthly_periods = panel.loc[panel["year"].between(2022, 2025), ["year", "month"]].drop_duplicates()
    monthly_periods = monthly_periods.loc[
        (monthly_periods["year"] > 2022) | (monthly_periods["month"] >= 7)
    ].sort_values(["year", "month"])
    for _, item in monthly_periods.iterrows():
        year, month = int(item.year), int(item.month)
        totals = aggregate_quarters(panel, PERIODS, {(year, month)})
        data = feature_data(totals, PERIODS).set_index("GEOID").loc[reference_data["GEOID"]].reset_index()
        labels = fit_labels(equal_pairwise_matrix(data), data)
        aligned, _, _ = align_to_reference(reference_labels - 1, labels - 1)
        row = {"perturbation_type": "leave_one_month_out", "omitted_block": f"{year}-{month:02d}",
               "adjusted_rand_index": adjusted_rand_score(reference_labels - 1, labels - 1),
               "normalized_mutual_information": normalized_mutual_info_score(reference_labels - 1, labels - 1)}
        row.update({f"cluster_{cluster}_jaccard": jaccard(reference_labels == cluster, aligned + 1 == cluster)
                    for cluster in range(1, K + 1)})
        rows.append(row)
    for period in PERIODS:
        retained = [value for value in PERIODS if value != period]
        totals = aggregate_quarters(panel, retained)
        data = feature_data(totals, retained).set_index("GEOID").loc[reference_data["GEOID"]].reset_index()
        labels = fit_labels(equal_pairwise_matrix(data), data)
        aligned, _, _ = align_to_reference(reference_labels - 1, labels - 1)
        row = {"perturbation_type": "leave_one_3_month_quarter_out", "omitted_block": period,
               "adjusted_rand_index": adjusted_rand_score(reference_labels - 1, labels - 1),
               "normalized_mutual_information": normalized_mutual_info_score(reference_labels - 1, labels - 1)}
        row.update({f"cluster_{cluster}_jaccard": jaccard(reference_labels == cluster, aligned + 1 == cluster)
                    for cluster in range(1, K + 1)})
        rows.append(row)
    return pd.DataFrame(rows)


def preprocessing_sensitivity(data: pd.DataFrame, reference_labels: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, assignments = [], []
    for name, matrix in preprocessing_matrices(data).items():
        labels = fit_labels(matrix, data)
        aligned, _, _ = align_to_reference(reference_labels - 1, labels - 1)
        row = {
            "preprocessing": name,
            "mean_silhouette": silhouette_score(matrix, labels),
            "negative_silhouette_share": float((silhouette_samples(matrix, labels) < 0).mean()),
            "adjusted_rand_index_vs_reference": adjusted_rand_score(reference_labels - 1, labels - 1),
            "normalized_mutual_information_vs_reference": normalized_mutual_info_score(reference_labels - 1, labels - 1),
        }
        row.update({f"cluster_{cluster}_jaccard_vs_reference": jaccard(reference_labels == cluster, aligned + 1 == cluster)
                    for cluster in range(1, K + 1)})
        rows.append(row)
        assignments.append(pd.DataFrame({"GEOID": data["GEOID"], "preprocessing": name, "cluster": labels}))
    return pd.DataFrame(rows), pd.concat(assignments, ignore_index=True)


def medoids_and_trajectories(data: pd.DataFrame, labels: np.ndarray, totals: pd.DataFrame, matrix: np.ndarray) -> tuple[pd.DataFrame, pd.DataFrame]:
    wide = totals.pivot(index="GEOID", columns="period", values="fire_overdose_calls").loc[data["GEOID"], PERIODS]
    medoid_rows, trajectory_rows = [], []
    for cluster in range(1, K + 1):
        indices = np.flatnonzero(labels == cluster)
        points = matrix[indices]
        distance = np.sqrt(((points[:, None, :] - points[None, :, :])**2).sum(axis=2)).sum(axis=1)
        medoid_index = indices[int(np.argmin(distance))]
        medoid_geoid = data.iloc[medoid_index]["GEOID"]
        medoid_rows.append({"cluster": cluster, "cluster_label": LABELS[cluster], "tract_count": len(indices),
                            "medoid_GEOID": medoid_geoid,
                            "medoid_total_calls": int(data.iloc[medoid_index]["total_fire_overdose_calls"]),
                            "medoid_median_quarterly_calls": float(data.iloc[medoid_index]["median_quarterly_calls"])})
        subset = wide.iloc[indices]
        for period in PERIODS:
            trajectory_rows.append({"cluster": cluster, "cluster_label": LABELS[cluster], "period": period,
                                    "mean_calls": float(subset[period].mean()), "median_calls": float(subset[period].median()),
                                    "medoid_calls": float(wide.loc[medoid_geoid, period])})
    return pd.DataFrame(medoid_rows), pd.DataFrame(trajectory_rows)


def make_figures(data: pd.DataFrame, labels: np.ndarray, totals: pd.DataFrame, matrix: np.ndarray,
                 medoids: pd.DataFrame, co_cluster: np.ndarray, tract_probabilities: pd.DataFrame) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    wide = totals.pivot(index="GEOID", columns="period", values="fire_overdose_calls").loc[data["GEOID"], PERIODS]
    fig, axes = plt.subplots(1, K, figsize=(22, 4.6), sharey=False)
    x = np.arange(len(PERIODS))
    for cluster, axis in enumerate(axes, start=1):
        indices = np.flatnonzero(labels == cluster)
        color = COLORS[cluster]
        for index in indices:
            axis.plot(x, wide.iloc[index].to_numpy(float), color=color, alpha=.16, linewidth=.8)
        axis.plot(x, wide.iloc[indices].median(axis=0).to_numpy(float), color=color, linewidth=2.4, label="Cluster median")
        medoid = medoids.loc[medoids["cluster"].eq(cluster), "medoid_GEOID"].iloc[0]
        axis.plot(x, wide.loc[medoid].to_numpy(float), color="#111827", linewidth=1.6, linestyle="--", label="Medoid")
        axis.set_title(f"C{cluster}: {LABELS[cluster]}\n(n={len(indices)})", fontsize=10, fontweight="bold")
        axis.set_xticks([0, 4, 8, 12], [PERIODS[index] for index in [0, 4, 8, 12]], rotation=45, ha="right", fontsize=8)
        axis.grid(alpha=.2)
        axis.set_xlabel("Quarter")
    for axis in axes:
        axis.set_ylabel("Recorded Fire overdose-response calls")
    axes[-1].legend(loc="upper left", fontsize=8, frameon=False)
    fig.suptitle("Final seven-feature K=5: raw quarterly trajectories, medoids, and cluster medians", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0, 0, 1, .91))
    fig.savefig(FIGURES / "cluster_trajectory_medoids.png", dpi=240, bbox_inches="tight")
    plt.close(fig)

    order = np.lexsort((-tract_probabilities["maximum_assignment_probability"].to_numpy(), labels))
    sorted_matrix = co_cluster[np.ix_(order, order)]
    fig, axis = plt.subplots(figsize=(7.5, 6.5))
    image = axis.imshow(sorted_matrix, cmap="viridis", vmin=0, vmax=1, interpolation="nearest")
    positions = np.cumsum([np.sum(labels == cluster) for cluster in range(1, K + 1)])
    for boundary in positions[:-1]:
        axis.axhline(boundary - .5, color="white", linewidth=.8)
        axis.axvline(boundary - .5, color="white", linewidth=.8)
    axis.set_title("Bootstrap co-clustering probability\n(tracts ordered by reference cluster)", fontweight="bold")
    axis.set_xlabel("Tracts")
    axis.set_ylabel("Tracts")
    fig.colorbar(image, ax=axis, label="Probability of sharing a bootstrap cluster")
    fig.tight_layout()
    fig.savefig(FIGURES / "bootstrap_coclustering_matrix.png", dpi=240, bbox_inches="tight")
    plt.close(fig)


def format_cluster_table(rows: pd.DataFrame) -> pd.DataFrame:
    return rows.loc[:, ["cluster", "cluster_label", "tract_count", "mean_silhouette", "negative_silhouette_tracts",
                         "negative_silhouette_pct_all_tracts", "bootstrap_jaccard_mean", "bootstrap_jaccard_lower_95",
                         "bootstrap_jaccard_upper_95"]]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(PANEL, dtype={"GEOID": str})
    panel = panel.loc[((panel["year"] > 2022) | ((panel["year"] == 2022) & (panel["month"] >= 7))) &
                      ((panel["year"] < 2026))].copy()
    totals = aggregate_quarters(panel, PERIODS)
    data = feature_data(totals, PERIODS)
    matrix = equal_pairwise_matrix(data)
    labels = fit_labels(matrix, data)
    silhouette = silhouette_samples(matrix, labels)

    bootstrap_draws, tract_probabilities, co_cluster = run_bootstrap(matrix, labels)
    tract_probabilities.insert(0, "GEOID", data["GEOID"])
    tract_probabilities["reference_cluster_label"] = tract_probabilities["reference_cluster"].map(LABELS)
    cluster_rows = []
    for cluster in range(1, K + 1):
        jaccard_values = bootstrap_draws[f"cluster_{cluster}_best_match_jaccard"]
        members = labels == cluster
        cluster_rows.append({
            "cluster": cluster, "cluster_label": LABELS[cluster], "tract_count": int(members.sum()),
            "mean_silhouette": float(silhouette[members].mean()),
            "negative_silhouette_tracts": int((silhouette[members] < 0).sum()),
            "negative_silhouette_pct_all_tracts": float(100 * ((silhouette[members] < 0).sum()) / len(labels)),
            "bootstrap_jaccard_mean": float(jaccard_values.mean()),
            "bootstrap_jaccard_lower_95": float(jaccard_values.quantile(.025)),
            "bootstrap_jaccard_upper_95": float(jaccard_values.quantile(.975)),
        })
    cluster_summary = pd.DataFrame(cluster_rows)
    temporal = temporal_perturbations(panel, data, labels)
    temporal_summary = temporal.groupby("perturbation_type").agg(
        n_perturbations=("omitted_block", "size"),
        mean_ari=("adjusted_rand_index", "mean"), min_ari=("adjusted_rand_index", "min"),
        mean_nmi=("normalized_mutual_information", "mean"), min_nmi=("normalized_mutual_information", "min"),
        **{f"mean_cluster_{cluster}_jaccard": (f"cluster_{cluster}_jaccard", "mean") for cluster in range(1, K + 1)},
        **{f"min_cluster_{cluster}_jaccard": (f"cluster_{cluster}_jaccard", "min") for cluster in range(1, K + 1)},
    ).reset_index()
    preprocess, preprocessing_assignments = preprocessing_sensitivity(data, labels)
    medoids, trajectories = medoids_and_trajectories(data, labels, totals, matrix)
    make_figures(data, labels, totals, matrix, medoids, co_cluster, tract_probabilities)

    pd.DataFrame({"GEOID": data["GEOID"], "cluster": labels, "cluster_label": pd.Series(labels).map(LABELS),
                  "silhouette": silhouette}).to_csv(OUT / "reference_cluster_assignments.csv", index=False)
    cluster_summary.to_csv(OUT / "bootstrap_cluster_summary.csv", index=False)
    bootstrap_draws.to_csv(OUT / "bootstrap_draw_diagnostics.csv", index=False)
    tract_probabilities.to_csv(OUT / "tract_assignment_probabilities.csv", index=False)
    pd.DataFrame(co_cluster, index=data["GEOID"], columns=data["GEOID"]).to_csv(OUT / "bootstrap_coclustering_matrix.csv")
    temporal.to_csv(OUT / "temporal_perturbation_diagnostics.csv", index=False)
    temporal_summary.to_csv(OUT / "temporal_perturbation_summary.csv", index=False)
    preprocess.to_csv(OUT / "preprocessing_sensitivity_summary.csv", index=False)
    preprocessing_assignments.to_csv(OUT / "preprocessing_sensitivity_assignments.csv", index=False)
    medoids.to_csv(OUT / "cluster_medoids.csv", index=False)
    trajectories.to_csv(OUT / "cluster_trajectory_profiles.csv", index=False)

    report = [
        "# Final seven-feature demand K=5 robustness audit\n",
        "This audit uses 235 Fire-service tracts and 14 quarters from Q3 2022 through Q4 2025. Its outcome is recorded Fire overdose-response demand, not overdose risk, causal effect, or community need. The selected representation gives equal average pairwise squared-distance weight to seven engineered quarterly-demand features: cumulative volume, conditional active-quarter intensity, persistence, robust variability, recent-versus-early change, burstiness, and median quarterly calls.\n",
        "## 1,000-bootstrap cluster stability\n", format_cluster_table(cluster_summary).to_markdown(index=False, floatfmt=".3f"),
        "\n## Temporal perturbations\n", temporal_summary.to_markdown(index=False, floatfmt=".3f"),
        "\n## Preprocessing sensitivity\n", preprocess.to_markdown(index=False, floatfmt=".3f"),
        "\n## Cluster medoids\n", medoids.to_markdown(index=False, floatfmt=".3f"),
        "\n## Interpretation guardrails\n",
        "Bootstrap assignment probabilities and co-clustering probabilities quantify recurrence under resampling; they do not provide causal, clinical, or population-risk probabilities. Leave-one-month-out perturbs one month while retaining the 14-quarter frame; leave-one-3-month-quarter-out drops a full calendar quarter and recomputes the summary features over the remaining 13 periods. Preprocessing sensitivity refits K=5 under standard, robust-IQR, and winsorized z-score alternatives.\n",
    ]
    (OUT / "RESULTS.md").write_text("\n".join(report) + "\n")
    (OUT / "metadata.json").write_text(json.dumps({
        "tract_universe": len(data), "training_period": "2022-07 through 2025-12", "k": K,
        "bootstrap_repetitions": BOOTSTRAPS, "features": FEATURES,
        "temporal_perturbations": {"leave_one_month_out": 42, "leave_one_3_month_quarter_out": 14},
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
