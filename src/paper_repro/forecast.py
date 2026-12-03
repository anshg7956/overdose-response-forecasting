"""Chronological 2026 forecasts for the five models reported in Table 1.

All outcome-derived features use completed prior months. ACS values and
typology labels are deliberately absent from the forecasting data frame.
"""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import libpysal
import numpy as np
import pandas as pd
import xgboost as xgb
from interpret.glassbox import ExplainableBoostingRegressor
from sklearn.metrics import average_precision_score, mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[2]
COUNTS = ROOT / "data/derived/fire_tract_month.csv"
SELECTED_PANEL = ROOT / "data/derived/bpr_candidate_panel_259_through_2026.csv"
GEOMETRY = ROOT / "data/geometry/tl_2025_53_tract.shp"
OUT = ROOT / "results/reproduced"
TARGET = "fire_overdose_calls"
FOUR = (
    "fire_overdose_calls_mean_3mo",
    "fire_overdose_calls_lag1",
    "fire_overdose_calls_momentum_3mo",
    "W_crime_narcotic_violations_includes_drug_equip_mean3",
)
LABELS = (
    "Recent 3-month mean",
    "Prior-month calls",
    "3-month momentum",
    "Neighbor narcotics-crime mean",
)
EXPANDED = (
    "prior_month_calls", "lag2", "lag3", "lag6", "lag12",
    "recent_3mo_mean", "mean_6mo", "momentum_3mo", "active_months_6mo",
    "W_prior_month_calls", "neighbor_3mo_mean", "W_mean_6mo",
    "W_momentum_3mo", "month_sin", "month_cos",
    "centroid_easting", "centroid_northing",
)


def build_panel() -> pd.DataFrame:
    frame = pd.read_csv(COUNTS, dtype={"GEOID": str})
    frame["GEOID"] = frame.GEOID.str.zfill(11)
    frame["date"] = pd.to_datetime(dict(year=frame.year, month=frame.month, day=1))
    dates = pd.date_range("2022-06-01", "2026-06-01", freq="MS")
    geoids = sorted(frame.GEOID.unique())
    assert len(geoids) == 259
    expected = pd.MultiIndex.from_product([geoids, dates], names=["GEOID", "date"])
    assert len(frame) == len(expected) and not frame.duplicated(["GEOID", "date"]).any()
    frame = frame.set_index(["GEOID", "date"]).reindex(expected).reset_index()
    assert frame[TARGET].notna().all()
    frame = frame.sort_values(["GEOID", "date"]).reset_index(drop=True)
    groups = frame.groupby("GEOID", sort=False)[TARGET]
    frame["prior_month_calls"] = groups.shift(1).fillna(0.0)
    frame["recent_3mo_mean"] = groups.transform(
        lambda values: values.shift(1).rolling(3, min_periods=1).mean()
    ).fillna(0.0)
    preceding = groups.transform(
        lambda values: values.shift(4).rolling(3, min_periods=1).mean()
    ).fillna(0.0)
    frame["momentum_3mo"] = frame["recent_3mo_mean"] - preceding
    for lag in (2, 3, 6, 12):
        frame[f"lag{lag}"] = groups.shift(lag).fillna(0.0)
    frame["mean_6mo"] = groups.transform(
        lambda values: values.shift(1).rolling(6, min_periods=1).mean()
    ).fillna(0.0)
    frame["active_months_6mo"] = groups.transform(
        lambda values: values.shift(1).gt(0).rolling(6, min_periods=1).sum()
    ).fillna(0.0)
    frame["year"] = frame.date.dt.year
    frame["month"] = frame.date.dt.month
    frame["month_sin"] = np.sin(2 * np.pi * frame.month / 12)
    frame["month_cos"] = np.cos(2 * np.pi * frame.month / 12)

    geometry = gpd.read_file(GEOMETRY)[["GEOID", "geometry"]]
    geometry["GEOID"] = geometry.GEOID.astype(str).str.zfill(11)
    geometry = geometry.loc[geometry.GEOID.isin(geoids)].sort_values("GEOID").reset_index(drop=True)
    assert len(geometry) == 259
    weights = libpysal.weights.Queen.from_dataframe(
        geometry, ids=geometry.GEOID.tolist(), silence_warnings=True
    )
    weights.transform = "r"
    projected = geometry.to_crs(26910).geometry.centroid
    coords = pd.DataFrame({
        "GEOID": geometry.GEOID,
        "centroid_easting": projected.x,
        "centroid_northing": projected.y,
    })
    frame = frame.merge(coords, on="GEOID", validate="many_to_one")
    local = ["prior_month_calls", "recent_3mo_mean", "mean_6mo", "momentum_3mo"]
    spatial = []
    for date, group in frame.groupby("date", sort=True):
        ordered = group.set_index("GEOID").reindex(geometry.GEOID)
        values = weights.sparse.dot(ordered[local].to_numpy(float))
        part = pd.DataFrame(values, columns=["W_" + name for name in local])
        part["GEOID"] = geometry.GEOID.to_numpy()
        part["date"] = date
        spatial.append(part)
    frame = frame.merge(pd.concat(spatial, ignore_index=True), on=["GEOID", "date"], validate="one_to_one")
    frame = frame.rename(columns={"W_recent_3mo_mean": "neighbor_3mo_mean"})
    selected = pd.read_csv(SELECTED_PANEL, dtype={"GEOID": str})
    selected["date"] = pd.to_datetime(selected["date"])
    assert len(selected) == len(frame) == 259 * 49
    check = frame.merge(selected[["GEOID", "date", TARGET, *FOUR]], on=["GEOID", "date"],
                        validate="one_to_one", suffixes=("", "_candidate"))
    assert np.array_equal(check[TARGET].to_numpy(), check[f"{TARGET}_candidate"].to_numpy())
    for generated, candidate in (("recent_3mo_mean", FOUR[0]),
                                 ("prior_month_calls", FOUR[1])):
        assert np.allclose(check[generated].to_numpy(), check[candidate].to_numpy(), atol=1e-12)
    frame = check.drop(columns=[f"{TARGET}_candidate"])
    assert not frame[list(FOUR) + list(EXPANDED)].isna().any().any()
    return frame


def topk_components(frame: pd.DataFrame, column: str, k: int) -> tuple[float, float]:
    scores = frame[column].to_numpy(float)
    actual = frame.true_value.to_numpy(float)
    cutoff = np.sort(scores)[-k]
    above, tied = scores > cutoff, scores == cutoff
    remaining = k - int(above.sum())
    captured = actual[above].sum() + remaining / int(tied.sum()) * actual[tied].sum()
    return float(captured), float(np.sort(actual)[-k:].sum())


def metrics(frame: pd.DataFrame, column: str) -> dict[str, float]:
    y = frame.true_value.to_numpy(float)
    pred = frame[column].to_numpy(float)
    out = {
        "n": len(frame), "mae": mean_absolute_error(y, pred),
        "rmse": mean_squared_error(y, pred) ** 0.5,
        "r2": r2_score(y, pred),
        "any_call_pr_auc": average_precision_score(y > 0, pred),
    }
    for k in (5, 10, 20):
        parts = [topk_components(month, column, k) for _, month in frame.groupby("month")]
        out[f"bpr_{k}"] = sum(a for a, _ in parts) / sum(b for _, b in parts)
    return out


def fit_forecasts(panel: pd.DataFrame) -> pd.DataFrame:
    pieces = []
    for month in range(1, 7):
        origin = pd.Timestamp(2026, month, 1)
        train = panel.loc[panel.date < origin]
        test = panel.loc[panel.date == origin]
        assert len(test) == 259 and train.date.max() < origin
        record = test[["GEOID", "year", "month", "date", TARGET]].rename(columns={TARGET: "true_value"}).copy()
        record["one_month_persistence"] = test.prior_month_calls.to_numpy(float)
        record["three_month_persistence"] = test.recent_3mo_mean.to_numpy(float)

        # Match the completed 2024 BPR-guided selection's held-out EBM fit order.
        ebm_train = train.sort_values(["date", "GEOID"])
        ebm_test = test.sort_values(["date", "GEOID"])
        ebm = ExplainableBoostingRegressor(
            interactions=0, random_state=42, feature_names=list(FOUR)
        )
        ebm.fit(ebm_train.loc[:, FOUR].to_numpy(), ebm_train[TARGET].to_numpy())
        assert len(ebm.term_names_) == 4
        raw = ebm.predict(ebm_test.loc[:, FOUR].to_numpy())
        terms = ebm.eval_terms(ebm_test.loc[:, FOUR].to_numpy())
        assert np.allclose(raw, float(np.asarray(ebm.intercept_).reshape(-1)[0]) + terms.sum(axis=1))
        record["care_ebm_additive"] = pd.Series(np.maximum(raw, 0.0), index=ebm_test.GEOID).loc[test.GEOID].to_numpy()

        square = xgb.XGBRegressor(
            n_estimators=500, max_depth=3, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8,
            random_state=42, objective="reg:squarederror", n_jobs=1,
        )
        square.fit(ebm_train.loc[:, FOUR], ebm_train[TARGET])
        square_pred = np.maximum(square.predict(ebm_test.loc[:, FOUR]), 0.0)
        record["xgboost_four_input"] = pd.Series(square_pred, index=ebm_test.GEOID).loc[test.GEOID].to_numpy()

        poisson = xgb.XGBRegressor(
            objective="count:poisson", n_estimators=500, max_depth=3,
            learning_rate=0.03, min_child_weight=8,
            subsample=0.85, colsample_bytree=0.85, reg_lambda=1.0,
            random_state=42, n_jobs=1,
        )
        poisson.fit(train.loc[:, EXPANDED], train[TARGET])
        record["xgb_poisson_expanded"] = np.maximum(poisson.predict(test.loc[:, EXPANDED]), 1e-8) * 0.80
        pieces.append(record)
        print(f"Fitted {origin:%Y-%m}: {len(train)} train rows, {len(test)} forecasts", flush=True)
    return pd.concat(pieces, ignore_index=True).sort_values(["month", "GEOID"])


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    predictions = fit_forecasts(build_panel())
    predictions.to_csv(OUT / "model_predictions.csv", index=False)
    rows = [{"model": column, **metrics(predictions, column)} for column in (
        "one_month_persistence", "three_month_persistence",
        "xgb_poisson_expanded", "xgboost_four_input", "care_ebm_additive",
    )]
    pd.DataFrame(rows).to_csv(OUT / "model_metrics.csv", index=False)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
