"""Shared inputs and tie-aware BPR calculation for feature selection."""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "results/reproduced/selection"
PANEL = ROOT / "data/derived/candidate_panel_259.csv"
TARGET = "fire_overdose_calls"
FIRE = ["fire_overdose_calls_mean_3mo", "fire_overdose_calls_lag1", "fire_overdose_calls_momentum_3mo"]
CRIME = "crime_narcotic_violations_includes_drug_equip_mean3"
NARCOTICS_ARREST = "Narcotics_Arrests_lag1"
OTHER_ARREST = "Arrests_mad3"
FEATURES = (
    FIRE + [f"W_{name}" for name in FIRE]
    + [CRIME, f"W_{CRIME}", NARCOTICS_ARREST, f"W_{NARCOTICS_ARREST}", OTHER_ARREST, f"W_{OTHER_ARREST}"]
)


def bpr(frame: pd.DataFrame, predictions: np.ndarray, capacity: int) -> float:
    scored = frame[["date", TARGET]].copy()
    scored["prediction"] = predictions
    captured = oracle = 0.0
    for _, month in scored.groupby("date", sort=True):
        truth = month[TARGET].to_numpy(float)
        pred = month.prediction.to_numpy(float)
        threshold = np.sort(pred)[-capacity]
        above = pred > threshold
        tied = pred == threshold
        captured += truth[above].sum() + (capacity - above.sum()) / tied.sum() * truth[tied].sum()
        oracle += np.sort(truth)[-capacity:].sum()
    return captured / oracle
