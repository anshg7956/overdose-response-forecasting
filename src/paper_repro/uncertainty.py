"""Month-specific BPR and paired whole-origin uncertainty (Tables 6 and 7)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .forecast import ROOT, topk_components

PREDICTIONS = ROOT / "results/reproduced/model_predictions.csv"
OUT = ROOT / "results/reproduced"
SEED = 20260830
N_DRAWS = 10_000
CAPACITIES = (5, 10, 20)


def components(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for month, group in predictions.groupby("month", sort=True):
        row = {
            "month": int(month), "n": len(group),
            "care_sse": float(np.square(group.true_value - group.care_ebm_additive).sum()),
            "persistence_sse": float(np.square(group.true_value - group.three_month_persistence).sum()),
        }
        for k in CAPACITIES:
            row[f"care_captured_{k}"], row[f"oracle_{k}"] = topk_components(group, "care_ebm_additive", k)
            row[f"persistence_captured_{k}"], _ = topk_components(group, "three_month_persistence", k)
        rows.append(row)
    return pd.DataFrame(rows).set_index("month")


def score(parts: pd.DataFrame) -> dict[str, tuple[float, float, float]]:
    persistence = float(np.sqrt(parts.persistence_sse.sum() / parts.n.sum()))
    care = float(np.sqrt(parts.care_sse.sum() / parts.n.sum()))
    out = {"RMSE": (persistence, care, care - persistence)}
    for k in CAPACITIES:
        denominator = parts[f"oracle_{k}"].sum()
        persistence = float(parts[f"persistence_captured_{k}"].sum() / denominator)
        care = float(parts[f"care_captured_{k}"].sum() / denominator)
        out[f"BPR@{k}"] = (persistence, care, care - persistence)
    return out


def main() -> None:
    predictions = pd.read_csv(PREDICTIONS, dtype={"GEOID": str})
    parts = components(predictions)
    monthly = []
    for month, row in parts.iterrows():
        for k in CAPACITIES:
            monthly.append({
                "month": month, "capacity": k,
                "persistence": row[f"persistence_captured_{k}"] / row[f"oracle_{k}"],
                "care_ebm": row[f"care_captured_{k}"] / row[f"oracle_{k}"],
            })
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(monthly).to_csv(OUT / "monthly_bpr.csv", index=False)

    point = score(parts)
    names = list(point)
    rng = np.random.default_rng(SEED)
    sampled = rng.integers(0, len(parts), size=(N_DRAWS, len(parts)))
    boot = np.empty((N_DRAWS, len(names)))
    for i, draw in enumerate(sampled):
        result = score(parts.iloc[draw])
        boot[i] = [result[name][2] for name in names]
    loo = [score(parts.drop(index=month)) for month in parts.index]
    rows = []
    for i, name in enumerate(names):
        persistence, care, delta = point[name]
        differences = [result[name][2] for result in loo]
        rows.append({
            "metric": name, "persistence": persistence, "care_ebm": care,
            "care_minus_persistence": delta,
            "origin_bootstrap_95_low": float(np.quantile(boot[:, i], .025)),
            "origin_bootstrap_95_high": float(np.quantile(boot[:, i], .975)),
            "leave_one_origin_out_min": min(differences),
            "leave_one_origin_out_max": max(differences),
        })
    pd.DataFrame(rows).to_csv(OUT / "origin_uncertainty.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
