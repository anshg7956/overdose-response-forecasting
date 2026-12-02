#!/usr/bin/env python3
"""Compare random and temporally blocked EBM internal validation.

The primary January--June 2026 rolling-origin evaluation remains unchanged.
This sensitivity analysis refits the same interaction-free four-feature EBM at
each origin, but supplies explicit EBM bags in which the latest approximately
15% of completed calendar months form one contiguous validation block and all
earlier months form the training block.  The target month and all later months
remain unavailable to both variants.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from interpret.glassbox import ExplainableBoostingRegressor
from libpysal.weights import Queen
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


ROOT = Path(__file__).resolve().parents[2]
ANALYSIS_ROOT = ROOT / "results/reproduced/temporal_validation"
RESULTS = ANALYSIS_ROOT

MASTER = ROOT / "data/derived/fire_tract_month.csv"
OPERATIONAL_TRACTS = (
    ROOT
    / "results/reproduced/acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv"
)
SHAPEFILE = ROOT / "data/geometry/tl_2025_53_tract.shp"
DASHBOARD_SNAPSHOT = ROOT / "results/reproduced/model_predictions.csv"

TARGET = "fire_overdose_calls"
FEATURES = (
    "recent_3mo_mean",
    "neighbor_3mo_mean",
    "prior_month_calls",
    "momentum_3mo",
)
FEATURE_LABELS = (
    "Recent 3-month mean",
    "Neighbor 3-month mean",
    "Prior-month calls",
    "3-month momentum",
)
CAPACITIES = (5, 10, 20)
TARGET_MONTHS = tuple(pd.date_range("2026-01-01", "2026-06-01", freq="MS"))
VALIDATION_FRACTION = 0.15
OUTER_BAGS = 14


def build_panel() -> pd.DataFrame:
    valid = pd.read_csv(OPERATIONAL_TRACTS, dtype={"GEOID": str})["GEOID"]
    valid = valid.astype(str).str.zfill(11).tolist()
    if len(valid) != 235 or len(set(valid)) != 235:
        raise ValueError("Expected exactly 235 operational tracts.")

    raw = pd.read_csv(MASTER, dtype={"GEOID": str})
    raw["GEOID"] = raw["GEOID"].astype(str).str.zfill(11)
    raw = raw.loc[
        raw["GEOID"].isin(valid), ["GEOID", "year", "month", TARGET]
    ].copy()
    raw["date"] = pd.to_datetime(
        raw["year"].astype(str)
        + "-"
        + raw["month"].astype(str).str.zfill(2)
        + "-01"
    )

    dates = pd.date_range("2022-06-01", "2026-06-01", freq="MS")
    panel = pd.MultiIndex.from_product(
        [valid, dates], names=["GEOID", "date"]
    ).to_frame(index=False)
    panel = panel.merge(
        raw[["GEOID", "date", TARGET]],
        on=["GEOID", "date"],
        how="left",
        validate="one_to_one",
    )
    panel[TARGET] = panel[TARGET].fillna(0.0)
    panel = panel.sort_values(["GEOID", "date"]).reset_index(drop=True)

    grouped = panel.groupby("GEOID")[TARGET]
    panel["recent_3mo_mean"] = grouped.transform(
        lambda values: values.shift(1).rolling(3, min_periods=1).mean()
    ).fillna(0.0)
    panel["prior_month_calls"] = grouped.shift(1).fillna(0.0)
    preceding = grouped.transform(
        lambda values: values.shift(4).rolling(3, min_periods=1).mean()
    ).fillna(0.0)
    panel["momentum_3mo"] = panel["recent_3mo_mean"] - preceding

    geography = gpd.read_file(SHAPEFILE)[["GEOID", "geometry"]]
    geography["GEOID"] = geography["GEOID"].astype(str).str.zfill(11)
    geography = (
        geography.loc[geography["GEOID"].isin(valid)]
        .sort_values("GEOID")
        .reset_index(drop=True)
    )
    if len(geography) != 235:
        raise ValueError("The operational tract universe does not match the geometry.")
    weights = Queen.from_dataframe(
        geography, ids=geography["GEOID"].tolist(), silence_warnings=True
    )
    weights.transform = "r"

    spatial = []
    for date, frame in panel.groupby("date", sort=True):
        ordered = frame.set_index("GEOID").reindex(geography["GEOID"])
        spatial.append(
            pd.DataFrame(
                {
                    "GEOID": geography["GEOID"],
                    "date": date,
                    "neighbor_3mo_mean": weights.sparse.dot(
                        ordered["recent_3mo_mean"].to_numpy(float)
                    ),
                }
            )
        )
    return panel.merge(
        pd.concat(spatial, ignore_index=True),
        on=["GEOID", "date"],
        validate="one_to_one",
    )


def new_model() -> ExplainableBoostingRegressor:
    return ExplainableBoostingRegressor(
        interactions=0,
        random_state=42,
        feature_names=list(FEATURE_LABELS),
    )


def temporal_bags(train: pd.DataFrame) -> tuple[np.ndarray, list[pd.Timestamp]]:
    months = sorted(pd.to_datetime(train["date"].unique()))
    validation_month_count = max(1, math.ceil(len(months) * VALIDATION_FRACTION))
    validation_months = months[-validation_month_count:]
    is_validation = train["date"].isin(validation_months).to_numpy()
    bag = np.where(is_validation, -1, 1).astype(np.int8)
    bags = np.tile(bag[:, np.newaxis], (1, OUTER_BAGS))
    if not (bags < 0).any() or not (bags > 0).any():
        raise ValueError("Temporal bags require nonempty training and validation blocks.")
    return bags, validation_months


def rolling_predictions(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    outputs = []
    diagnostics = []
    for target_month in TARGET_MONTHS:
        train = panel.loc[panel["date"].lt(target_month)].copy()
        test = panel.loc[panel["date"].eq(target_month)].copy()
        matrix_train = train.loc[:, FEATURES].to_numpy(float)
        outcome_train = train[TARGET].to_numpy(float)
        matrix_test = test.loc[:, FEATURES].to_numpy(float)

        random_model = new_model()
        random_model.fit(matrix_train, outcome_train)
        random_prediction = np.maximum(random_model.predict(matrix_test), 0.0)

        bags, validation_months = temporal_bags(train)
        temporal_model = new_model()
        temporal_model.fit(matrix_train, outcome_train, bags=bags)
        temporal_prediction = np.maximum(temporal_model.predict(matrix_test), 0.0)

        test["three_month_persistence"] = test["recent_3mo_mean"]
        test["ebm_random_internal_validation"] = random_prediction
        test["ebm_temporal_internal_validation"] = temporal_prediction
        outputs.append(
            test[
                [
                    "GEOID",
                    "date",
                    TARGET,
                    *FEATURES,
                    "three_month_persistence",
                    "ebm_random_internal_validation",
                    "ebm_temporal_internal_validation",
                ]
            ]
        )

        random_iterations = np.asarray(random_model.best_iteration_[0], dtype=int)
        temporal_iterations = np.asarray(temporal_model.best_iteration_[0], dtype=int)
        diagnostics.append(
            {
                "target_month": target_month.strftime("%Y-%m"),
                "training_start": train["date"].min().strftime("%Y-%m"),
                "training_end": train["date"].max().strftime("%Y-%m"),
                "training_rows": int(len(train)),
                "temporal_validation_start": validation_months[0].strftime("%Y-%m"),
                "temporal_validation_end": validation_months[-1].strftime("%Y-%m"),
                "temporal_validation_months": int(len(validation_months)),
                "temporal_training_rows_per_bag": int((bags[:, 0] > 0).sum()),
                "temporal_validation_rows_per_bag": int((bags[:, 0] < 0).sum()),
                "random_best_iteration_min": int(random_iterations.min()),
                "random_best_iteration_median": float(np.median(random_iterations)),
                "random_best_iteration_max": int(random_iterations.max()),
                "temporal_best_iteration_min": int(temporal_iterations.min()),
                "temporal_best_iteration_median": float(np.median(temporal_iterations)),
                "temporal_best_iteration_max": int(temporal_iterations.max()),
            }
        )
    return pd.concat(outputs, ignore_index=True), pd.DataFrame(diagnostics)


def tie_aware_components(
    frame: pd.DataFrame, prediction_column: str, k: int
) -> tuple[float, float]:
    prediction = frame[prediction_column].to_numpy(float)
    actual = frame[TARGET].to_numpy(float)
    cutoff = np.sort(prediction)[-k]
    above = prediction > cutoff
    tied = prediction == cutoff
    remaining = k - int(above.sum())
    captured = float(actual[above].sum())
    if remaining > 0 and tied.any():
        captured += float(remaining / int(tied.sum()) * actual[tied].sum())
    oracle = float(np.sort(actual)[-k:].sum())
    return captured, oracle


def metrics(frame: pd.DataFrame, prediction_column: str, model: str) -> dict:
    actual = frame[TARGET].to_numpy(float)
    prediction = frame[prediction_column].to_numpy(float)
    row = {
        "model": model,
        "prediction_column": prediction_column,
        "n": int(len(frame)),
        "mae": float(mean_absolute_error(actual, prediction)),
        "rmse": float(mean_squared_error(actual, prediction) ** 0.5),
        "r2": float(r2_score(actual, prediction)),
    }
    for k in CAPACITIES:
        captured = 0.0
        oracle = 0.0
        for _, month in frame.groupby("date", sort=True):
            month_captured, month_oracle = tie_aware_components(
                month, prediction_column, k
            )
            captured += month_captured
            oracle += month_oracle
        row[f"bpr_{k}"] = captured / oracle
        row[f"captured_calls_at_{k}"] = captured
        row[f"oracle_calls_at_{k}"] = oracle
    return row


def evaluate(predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    models = {
        "three_month_persistence": "Three-month persistence",
        "ebm_random_internal_validation": "Additive EBM: random internal validation",
        "ebm_temporal_internal_validation": "Additive EBM: temporal-block internal validation",
    }
    overall = [metrics(predictions, column, label) for column, label in models.items()]
    monthly = []
    for month, frame in predictions.groupby("date", sort=True):
        for column, label in models.items():
            row = metrics(frame, column, label)
            row["target_month"] = month.strftime("%Y-%m")
            monthly.append(row)
    return pd.DataFrame(overall), pd.DataFrame(monthly)


def validate_random_predictions(predictions: pd.DataFrame) -> float:
    reference = pd.read_csv(DASHBOARD_SNAPSHOT, dtype={"GEOID": str}).rename(columns={"care_ebm_additive": "predicted_value"})
    reference["GEOID"] = reference["GEOID"].astype(str).str.zfill(11)
    reference["date"] = pd.to_datetime(
        "2026-"
        + reference["month"].astype(int).astype(str).str.zfill(2)
        + "-01"
    )
    comparison = predictions.merge(
        reference[["GEOID", "date", "predicted_value"]],
        on=["GEOID", "date"],
        validate="one_to_one",
    )
    difference = (
        comparison["ebm_random_internal_validation"]
        - comparison["predicted_value"]
    ).abs()
    maximum = float(difference.max())
    if maximum > 1e-10:
        raise AssertionError(
            f"Random-validation EBM does not reproduce the primary forecast; max difference {maximum}."
        )
    return maximum


def write_summary(overall: pd.DataFrame, diagnostics: pd.DataFrame) -> None:
    random_row = overall.loc[
        overall["prediction_column"].eq("ebm_random_internal_validation")
    ].iloc[0]
    temporal_row = overall.loc[
        overall["prediction_column"].eq("ebm_temporal_internal_validation")
    ].iloc[0]
    difference_rows = []
    for metric in ("mae", "rmse", "r2", "bpr_5", "bpr_10", "bpr_20"):
        difference_rows.append(
            {
                "metric": metric,
                "random_internal_validation": float(random_row[metric]),
                "temporal_block_validation": float(temporal_row[metric]),
                "temporal_minus_random": float(
                    temporal_row[metric] - random_row[metric]
                ),
            }
        )
    differences = pd.DataFrame(difference_rows)
    differences.to_csv(RESULTS / "temporal_minus_random_metrics.csv", index=False)

    lines = [
        "# Temporal internal-validation sensitivity",
        "",
        "The primary additive EBM uses InterpretML's random 15% internal",
        "validation sets for early stopping.  The sensitivity variant instead",
        "uses the latest approximately 15% of completed calendar months as one",
        "contiguous temporal validation block at every forecast origin.  All",
        "target-month and later outcomes remain unavailable.",
        "",
        "## Pooled January--June 2026 metrics",
        "",
        overall[["model", "mae", "rmse", "r2", "bpr_5", "bpr_10", "bpr_20"]]
        .round(6)
        .to_markdown(index=False),
        "",
        "## Temporal minus random",
        "",
        differences.round(6).to_markdown(index=False),
        "",
        "## Validation blocks",
        "",
        diagnostics[
            [
                "target_month",
                "temporal_validation_start",
                "temporal_validation_end",
                "temporal_validation_months",
                "temporal_training_rows_per_bag",
                "temporal_validation_rows_per_bag",
            ]
        ].to_markdown(index=False),
        "",
        "The temporal-block variant is deliberately conservative: the most",
        "recent validation block is not used for gradient fitting inside any",
        "outer bag.  The comparison therefore tests whether the primary result",
        "depends on random cross-sectional internal validation, while preserving",
        "the untouched chronological outer evaluation.",
        "",
    ]
    (RESULTS / "SUMMARY.md").write_text("\n".join(lines))


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    panel = build_panel()
    predictions, diagnostics = rolling_predictions(panel)
    maximum_reference_difference = validate_random_predictions(predictions)
    overall, monthly = evaluate(predictions)

    predictions.to_csv(RESULTS / "predictions.csv", index=False)
    diagnostics.to_csv(RESULTS / "fit_diagnostics.csv", index=False)
    overall.to_csv(RESULTS / "metrics_overall.csv", index=False)
    monthly.to_csv(RESULTS / "metrics_by_origin.csv", index=False)
    write_summary(overall, diagnostics)

    provenance = {
        "analysis": "January-June 2026 temporal internal-validation sensitivity",
        "primary_model": {
            "interactions": 0,
            "random_state": 42,
            "outer_bags": OUTER_BAGS,
            "validation_size": VALIDATION_FRACTION,
        },
        "sensitivity": {
            "interactions": 0,
            "random_state": 42,
            "outer_bags": OUTER_BAGS,
            "validation_rule": (
                "Latest ceil(15% of completed calendar months) are validation; "
                "all earlier months are training in every outer bag."
            ),
        },
        "target_months": [month.strftime("%Y-%m") for month in TARGET_MONTHS],
        "features": list(FEATURES),
        "random_model_dashboard_max_abs_difference": maximum_reference_difference,
    }
    (RESULTS / "provenance.json").write_text(json.dumps(provenance, indent=2) + "\n")

    print("\nPooled metrics")
    print(overall.to_string(index=False, float_format=lambda value: f"{value:.6f}"))
    print("\nFit diagnostics")
    print(diagnostics.to_string(index=False))
    print(f"\nDashboard reproduction max difference: {maximum_reference_difference:.3e}")
    print(f"Wrote {RESULTS}")


if __name__ == "__main__":
    main()
