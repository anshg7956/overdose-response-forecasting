"""Reproduce K=2..8 diagnostics for the paper's two final typologies.

These are candidate-count comparisons for fixed, paper-specified feature
representations. They do not rerun earlier feature-set exploration.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from .demand_features import PERIODS, SEED as DEMAND_SEED
from .demand_typology import (
    FEATURES as DEMAND_FEATURES,
    aggregate_quarters,
    equal_pairwise_matrix,
    feature_data,
)


ROOT = Path(__file__).resolve().parents[2]
ACS = ROOT / "data/derived/acs_context_tract.csv"
FIRE = ROOT / "data/derived/fire_tract_month.csv"
OUT = ROOT / "results/reproduced/typology_selection"
ACS_FEATURES = (
    "pct_Prs_Blw_Pov_Lev_ACS__",
    "Med_HHD_Inc_Thousands_ACS__",
    "pct_Not_HS_Grad_ACS__",
    "pct_Civ_unemp_16p_ACS__",
    "Pct_No_Health_Ins_CALCULATED_ACS__",
    "pct_Renter_Occp_HU_ACS__",
    "pct_Pop_25_44_ACS__",
)


def acs_candidates() -> pd.DataFrame:
    """Match the original seven-variable, 100-draw K comparison."""
    data = pd.read_csv(ACS, dtype={"GIDTR": str}).sort_values("GIDTR")
    assert len(data) == 259 and data.GIDTR.is_unique
    matrix = StandardScaler().fit_transform(data.loc[:, ACS_FEATURES])
    rows = []
    for k in range(2, 9):
        model = KMeans(n_clusters=k, random_state=42, n_init=10).fit(matrix)
        aris = []
        for draw in range(100):
            index = np.random.RandomState(draw).choice(len(matrix), int(len(matrix) * 0.8), replace=True)
            refit = KMeans(n_clusters=k, random_state=draw, n_init=10).fit_predict(matrix[index])
            aris.append(adjusted_rand_score(model.labels_[index], refit))
        rows.append({
            "k": k, "silhouette": silhouette_score(matrix, model.labels_),
            "inertia": model.inertia_, "bootstrap_ari_mean": float(np.mean(aris)),
            "bootstrap_ari_lower_95": float(np.percentile(aris, 2.5)),
            "bootstrap_ari_upper_95": float(np.percentile(aris, 97.5)),
            "minimum_cluster_size": int(np.bincount(model.labels_).min()),
        })
        print(f"ACS candidate K={k}", flush=True)
    return pd.DataFrame(rows)


def demand_candidates() -> pd.DataFrame:
    """Match the original final seven-feature, 1,000-draw K comparison."""
    panel = pd.read_csv(FIRE, dtype={"GEOID": str})
    panel = panel.loc[
        ((panel.year > 2022) | ((panel.year == 2022) & (panel.month >= 7)))
        & (panel.year < 2026)
    ].copy()
    features = feature_data(aggregate_quarters(panel, PERIODS), PERIODS)
    matrix = equal_pairwise_matrix(features)
    rows = []
    for k in range(2, 9):
        full = KMeans(n_clusters=k, n_init=100, random_state=DEMAND_SEED).fit(matrix)
        rng = np.random.default_rng(DEMAND_SEED + 10_000 * k)
        aris = []
        for _ in range(1_000):
            index = rng.choice(len(matrix), size=len(matrix), replace=True)
            refit = KMeans(
                n_clusters=k, n_init=10,
                random_state=int(rng.integers(0, 2**31 - 1)),
            ).fit(matrix[index])
            aris.append(adjusted_rand_score(full.labels_, refit.predict(matrix)))
        rows.append({
            "k": k, "within_cluster_sum_squares": float(full.inertia_),
            "mean_silhouette": float(silhouette_score(matrix, full.labels_)),
            "bootstrap_ari_mean": float(np.mean(aris)),
            "bootstrap_ari_lower_95": float(np.quantile(aris, .025)),
            "bootstrap_ari_upper_95": float(np.quantile(aris, .975)),
            "bootstrap_repetitions": 1_000,
            "features": " | ".join(DEMAND_FEATURES),
            "minimum_cluster_size": int(np.bincount(full.labels_).min()),
        })
        print(f"Demand candidate K={k}", flush=True)
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    acs_candidates().to_csv(OUT / "acs_k2_k8_candidate_metrics.csv", index=False)
    demand_candidates().to_csv(OUT / "demand_k2_k8_candidate_diagnostics.csv", index=False)


if __name__ == "__main__":
    main()
