"""Select the count-aware XGBoost settings on 2025 rolling origins only."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from .forecast import EXPANDED, ROOT, TARGET, build_panel, metrics

OUT = ROOT / "results/reproduced"
SCALES = (0.8, 0.9, 1.0)
CONFIGS = (
    {"max_depth": 2, "learning_rate": 0.03, "min_child_weight": 5, "n_estimators": 500},
    {"max_depth": 2, "learning_rate": 0.05, "min_child_weight": 5, "n_estimators": 400},
    {"max_depth": 3, "learning_rate": 0.03, "min_child_weight": 8, "n_estimators": 500},
    {"max_depth": 3, "learning_rate": 0.05, "min_child_weight": 8, "n_estimators": 400},
)


def main() -> None:
    panel = build_panel()
    rows = []
    for candidate, config in enumerate(CONFIGS):
        pieces = []
        for month in range(1, 13):
            origin = pd.Timestamp(2025, month, 1)
            train = panel.loc[panel.date < origin]
            test = panel.loc[panel.date == origin]
            model = xgb.XGBRegressor(
                objective="count:poisson", subsample=0.85,
                colsample_bytree=0.85, reg_lambda=1.0,
                random_state=42, n_jobs=1, **config,
            )
            model.fit(train.loc[:, EXPANDED], train[TARGET])
            part = test[["month", TARGET]].rename(columns={TARGET: "true_value"}).copy()
            part["prediction"] = np.maximum(model.predict(test.loc[:, EXPANDED]), 1e-8)
            pieces.append(part)
        predictions = pd.concat(pieces, ignore_index=True)
        for scale in SCALES:
            scored = predictions.copy()
            scored["prediction"] *= scale
            rows.append({
                "candidate": candidate, "scale": scale, **config,
                **metrics(scored, "prediction"),
            })
        print(f"Finished 2025 candidate {candidate + 1}/{len(CONFIGS)}", flush=True)
    table = pd.DataFrame(rows)
    table = table.sort_values(["rmse", "bpr_10", "mae"], ascending=[True, False, True])
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "poisson_2025_selection.csv", index=False)
    print(table.head(1).to_string(index=False))


if __name__ == "__main__":
    main()
