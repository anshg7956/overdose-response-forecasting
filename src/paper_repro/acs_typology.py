#!/usr/bin/env python3
"""Create the manuscript-ready K=3 seven-variable ACS cluster summary."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_samples
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/acs_typology"
SOURCE = ROOT / "data/derived/acs_context_tract.csv"
PANEL = ROOT / "data/derived/fire_tract_month.csv"
K = 3
B = 1_000

FEATURES = [
    "pct_Prs_Blw_Pov_Lev_ACS__",
    "Med_HHD_Inc_Thousands_ACS__",
    "pct_Not_HS_Grad_ACS__",
    "pct_Civ_unemp_16p_ACS__",
    "Pct_No_Health_Ins_CALCULATED_ACS__",
    "pct_Renter_Occp_HU_ACS__",
    "pct_Pop_25_44_ACS__",
]
DISPLAY = {
    "pct_Prs_Blw_Pov_Lev_ACS__": "Poverty (%)",
    "Med_HHD_Inc_Thousands_ACS__": "Median household income ($000)",
    "pct_Not_HS_Grad_ACS__": "No high-school diploma (%)",
    "pct_Civ_unemp_16p_ACS__": "Unemployment (%)",
    "Pct_No_Health_Ins_CALCULATED_ACS__": "Uninsured (%)",
    "pct_Renter_Occp_HU_ACS__": "Renter occupied (%)",
    "pct_Pop_25_44_ACS__": "Age 25–44 (%)",
}
CLUSTER_NAMES = {
    0: "Wealthy homeowners",
    1: "Deep structural disadvantage",
    2: "Young urban core",
}


def jaccard_matrix(reference: np.ndarray, candidate: np.ndarray) -> np.ndarray:
    scores = np.empty((K, K), dtype=float)
    for left in range(K):
        reference_members = reference == left
        for right in range(K):
            candidate_members = candidate == right
            scores[left, right] = (
                np.logical_and(reference_members, candidate_members).sum()
                / np.logical_or(reference_members, candidate_members).sum()
            )
    return scores


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    footprint = set(pd.read_csv(PANEL, dtype={"GEOID": str}, usecols=["GEOID"])["GEOID"].unique())
    data = pd.read_csv(SOURCE, dtype={"GIDTR": str})
    data = data.loc[data["GIDTR"].isin(footprint)].dropna(subset=FEATURES).copy()
    data = data.sort_values("GIDTR").reset_index(drop=True)

    scaled = StandardScaler().fit_transform(data[FEATURES])
    reference = KMeans(n_clusters=K, random_state=42, n_init=100).fit(scaled)
    labels = reference.labels_
    silhouettes = silhouette_samples(scaled, labels)

    matched_jaccards = np.empty((B, K), dtype=float)
    membership_counts = np.zeros((len(data), K), dtype=int)
    for i in range(B):
        sample = np.random.RandomState(i).choice(len(data), len(data), replace=True)
        bootstrap = KMeans(n_clusters=K, random_state=i, n_init=10).fit(scaled[sample])
        bootstrap_labels = bootstrap.predict(scaled)
        scores = jaccard_matrix(labels, bootstrap_labels)
        reference_clusters, bootstrap_clusters = linear_sum_assignment(-scores)
        mapping = {int(bootstrap_cluster): int(reference_cluster) for reference_cluster, bootstrap_cluster in zip(reference_clusters, bootstrap_clusters)}
        aligned = np.asarray([mapping[int(label)] for label in bootstrap_labels])
        matched_jaccards[i, reference_clusters] = scores[reference_clusters, bootstrap_clusters]
        membership_counts[np.arange(len(data)), aligned] += 1

    membership_probabilities = membership_counts / B
    rows = []
    for cluster in range(K):
        members = labels == cluster
        row = {
            "cluster": cluster + 1,
            "cluster_label": CLUSTER_NAMES[cluster],
            "tracts_n": int(members.sum()),
            "negative_silhouette_pct": float(100 * (silhouettes[members] < 0).mean()),
            "mean_jaccard": float(matched_jaccards[:, cluster].mean()),
            "jaccard_lower_95": float(np.quantile(matched_jaccards[:, cluster], 0.025)),
            "jaccard_upper_95": float(np.quantile(matched_jaccards[:, cluster], 0.975)),
            "mean_bootstrap_membership_probability": float(membership_probabilities[members, cluster].mean()),
        }
        row.update({DISPLAY[feature]: float(data.loc[members, feature].mean()) for feature in FEATURES})
        rows.append(row)

    summary = pd.DataFrame(rows)
    summary.to_csv(OUT / "acs_7var_k3_cluster_profile_stability_summary.csv", index=False)
    assignment = data[["GIDTR"]].rename(columns={"GIDTR": "GEOID"})
    assignment["reference_cluster"] = labels + 1
    assignment["reference_cluster_label"] = [CLUSTER_NAMES[label] for label in labels]
    assignment["bootstrap_membership_probability"] = membership_probabilities[np.arange(len(data)), labels]
    assignment.to_csv(OUT / "acs_7var_k3_bootstrap_membership_probabilities.csv", index=False)
    print(summary.to_markdown(index=False, floatfmt=".3f"))


if __name__ == "__main__":
    main()
