"""Explore a literal BPR-guided backward greedy selection on the 259 tracts.

The accepted paper does not disclose how the three BPR capacities were combined
or exactly which deletion rule selected each step. This rerun explicitly uses
equal-weight mean pooled BPR@5, @10, @20 over 12 monthly 2024 expanding origins.
It chooses the best one-feature deletion at every step down to four. The 2025
period is reported only after this selection path is fixed. No 2026 outcomes
are read by this program.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from interpret.glassbox import ExplainableBoostingRegressor
from sklearn.metrics import mean_squared_error

from rerun_historical_pruning import FEATURES, HERE, PANEL, PAPER_FOUR, TARGET, bpr


def evaluate_2024(df: pd.DataFrame, features: list[str]) -> dict:
    validations = []
    for origin in pd.date_range("2024-01-01", "2024-12-01", freq="MS"):
        train = df[(df.date < origin) & (df.date >= "2023-01-01")]
        test = df[df.date.eq(origin)].copy()
        assert len(train) >= 259 * 12 and len(test) == 259
        model = ExplainableBoostingRegressor(interactions=0, random_state=42, feature_names=features)
        model.fit(train[features].to_numpy(), train[TARGET].to_numpy())
        test["prediction"] = np.maximum(model.predict(test[features].to_numpy()), 0)
        validations.append(test[["date", "GEOID", TARGET, "prediction"]])
    held = pd.concat(validations, ignore_index=True)
    pred = held.prediction.to_numpy()
    metrics = {f"bpr{k}": bpr(held, pred, k) for k in (5, 10, 20)}
    metrics["score"] = np.mean([metrics[f"bpr{k}"] for k in (5, 10, 20)])
    metrics["rmse"] = mean_squared_error(held[TARGET], pred) ** 0.5
    return metrics


def evaluate_2025(df: pd.DataFrame, features: list[str]) -> dict:
    train = df[df.date.between("2023-01-01", "2024-12-01")]
    test = df[df.year.eq(2025)].copy()
    assert len(train) == 259 * 24 and len(test) == 259 * 12
    model = ExplainableBoostingRegressor(interactions=0, random_state=42, feature_names=features)
    model.fit(train[features].to_numpy(), train[TARGET].to_numpy())
    pred = np.maximum(model.predict(test[features].to_numpy()), 0)
    metrics = {f"bpr{k}": bpr(test, pred, k) for k in (5, 10, 20)}
    metrics["score"] = np.mean([metrics[f"bpr{k}"] for k in (5, 10, 20)])
    metrics["rmse"] = mean_squared_error(test[TARGET], pred) ** 0.5
    return metrics


def main() -> None:
    HERE.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(PANEL, parse_dates=["date"], dtype={"GEOID": str})
    df = df[df.year.le(2025)]
    assert df.GEOID.nunique() == 259 and df.groupby("date").size().eq(259).all()
    trials_path = HERE / "bpr_greedy_2024_trials.csv"
    path_path = HERE / "bpr_greedy_2024_path.csv"
    current = FEATURES.copy()
    trials, path = [], []

    baseline = evaluate_2024(df, current)
    path.append({"n_features": len(current), "features": " | ".join(current), "removed": "", **baseline})
    print(f"2024 baseline 12 features: score={baseline['score']:.4f}", flush=True)
    for n in range(12, 4, -1):
        step = []
        for removed in current:
            proposed = [f for f in current if f != removed]
            metrics = evaluate_2024(df, proposed)
            row = {"from_n": n, "removed": removed, "features": " | ".join(proposed), **metrics}
            trials.append(row)
            step.append(row)
            pd.DataFrame(trials).to_csv(trials_path, index=False)
            print(f"{n}->{n-1}: remove {removed}: score={metrics['score']:.4f}", flush=True)
        best = sorted(step, key=lambda row: (-row["score"], row["rmse"], row["removed"]))[0]
        current.remove(best["removed"])
        path.append({"n_features": len(current), "features": " | ".join(current), "removed": best["removed"], **{k: best[k] for k in ("bpr5", "bpr10", "bpr20", "score", "rmse")}})
        pd.DataFrame(path).to_csv(path_path, index=False)
        print(f"SELECTED remove {best['removed']}; {len(current)} remain; score={best['score']:.4f}", flush=True)

    paper_2024 = evaluate_2024(df, PAPER_FOUR)
    selected_2025 = evaluate_2025(df, current)
    paper_2025 = evaluate_2025(df, PAPER_FOUR)
    summary = {
        "selection_rule": "At each step remove the feature maximizing equal-weight mean pooled 2024 BPR@5, @10, @20 across 12 expanding monthly origins; tie-break by lower RMSE and then feature name.",
        "selected_four": current,
        "paper_four": PAPER_FOUR,
        "matches_paper_four": set(current) == set(PAPER_FOUR),
        "selected_2024": path[-1],
        "paper_2024": paper_2024,
        "selected_2025": selected_2025,
        "paper_2025": paper_2025,
    }
    (HERE / "bpr_greedy_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
