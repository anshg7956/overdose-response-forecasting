"""Replay the surviving 12-feature EBM importance-pruning script on 259 tracts.

This is a corrected-cohort retrospective replay, not proof of the original
selection history. The original script uses 2025 assessment to inspect the
pruning path and fits three pairwise interactions, whereas the final model is
additive. We also run an additive comparison with the same pruning rule.
"""

from pathlib import Path

import numpy as np
import pandas as pd
from interpret.glassbox import ExplainableBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "results/reproduced/selection"
PANEL = ROOT / "data/derived/candidate_panel_259.csv"
TARGET = "fire_overdose_calls"
OD = ["fire_overdose_calls_mean_3mo", "fire_overdose_calls_lag1", "fire_overdose_calls_momentum_3mo"]
CRIME = "crime_narcotic_violations_includes_drug_equip_mean3"
NARC = "Narcotics_Arrests_lag1"
ARREST = "Arrests_mad3"
FEATURES = OD + [f"W_{c}" for c in OD] + [CRIME, f"W_{CRIME}", NARC, f"W_{NARC}", ARREST, f"W_{ARREST}"]
PAPER_FOUR = ["fire_overdose_calls_mean_3mo", "W_fire_overdose_calls_mean_3mo", "fire_overdose_calls_lag1", "fire_overdose_calls_momentum_3mo"]


def bpr(df: pd.DataFrame, predictions: np.ndarray, k: int) -> float:
    scored = df[["date", TARGET]].copy()
    scored["prediction"] = predictions
    captured = oracle = 0.0
    for _, month in scored.groupby("date", sort=True):
        truth = month[TARGET].to_numpy(float)
        pred = month.prediction.to_numpy(float)
        threshold = np.sort(pred)[-k]
        above = pred > threshold
        tied = pred == threshold
        captured += truth[above].sum() + (k - above.sum()) / tied.sum() * truth[tied].sum()
        oracle += np.sort(truth)[-k:].sum()
    return captured / oracle


def run(interactions: int) -> pd.DataFrame:
    HERE.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(PANEL, parse_dates=["date"], dtype={"GEOID": str})
    assert df.GEOID.nunique() == 259 and df.groupby("date").size().eq(259).all()
    train = df[df.year.isin([2023, 2024])]
    test = df[df.year.eq(2025)]
    assert len(train) == 259 * 24 and len(test) == 259 * 12
    current = FEATURES.copy()
    rows = []
    for n in range(12, 0, -1):
        model = ExplainableBoostingRegressor(interactions=interactions, random_state=42, feature_names=current)
        model.fit(train[current].to_numpy(), train[TARGET].to_numpy())
        pred = np.maximum(model.predict(test[current].to_numpy()), 0)
        importances = model.term_importances()[:n]
        drop = current[int(np.argmin(importances))]
        row = {
            "interactions": interactions,
            "n_features": n,
            "features": " | ".join(current),
            "dropped_next": drop,
            "dropped_importance": float(np.min(importances)),
            "mae_2025": mean_absolute_error(test[TARGET], pred),
            "rmse_2025": mean_squared_error(test[TARGET], pred) ** 0.5,
            "r2_2025": r2_score(test[TARGET], pred),
            "bpr5_2025": bpr(test, pred, 5),
            "bpr10_2025": bpr(test, pred, 10),
            "bpr20_2025": bpr(test, pred, 20),
            "paper_four_match": n == 4 and set(current) == set(PAPER_FOUR),
        }
        rows.append(row)
        print(f"interactions={interactions} n={n} dropped={drop} BPR5/10/20={row['bpr5_2025']:.3f}/{row['bpr10_2025']:.3f}/{row['bpr20_2025']:.3f}", flush=True)
        current.remove(drop)
    result = pd.DataFrame(rows)
    result.to_csv(HERE / f"pruning_path_interactions_{interactions}.csv", index=False)
    return result


if __name__ == "__main__":
    for value in (3, 0):
        run(value)
