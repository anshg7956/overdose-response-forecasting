"""Rebuild 12 candidate predictors on the corrected 259-tract cohort.

The SPD files are the same dated public snapshots used by the original master
dataset. Event coordinates are reassigned to 2025 Census tracts, so the added
tracts receive observed police counts rather than fabricated zeros.
"""

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from libpysal.weights import Queen

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "results/reproduced/selection"
FIRE = ROOT / "data/derived/fire_tract_month.csv"
GEOMETRY = ROOT / "data/geometry/tl_2025_53_tract.shp"
START = pd.Timestamp("2022-06-01")
KEY = ["GEOID", "year", "month"]


def assign_events(path: Path, date_col: str, category_col: str, tracts: gpd.GeoDataFrame, end: pd.Timestamp) -> pd.DataFrame:
    events = pd.read_csv(path, usecols=[date_col, category_col, "Latitude", "Longitude"], low_memory=False)
    date = pd.to_datetime(events[date_col], format="%Y %b %d %I:%M:%S %p", errors="coerce")
    lat = pd.to_numeric(events.Latitude, errors="coerce")
    lon = pd.to_numeric(events.Longitude, errors="coerce")
    valid = date.between(START, end) & lat.between(47, 48) & lon.between(-122.6, -121.8)
    selected = events.loc[valid, [category_col]].copy()
    selected["date"] = date.loc[valid]
    points = gpd.GeoDataFrame(selected, geometry=gpd.points_from_xy(lon.loc[valid], lat.loc[valid]), crs=4326)
    joined = gpd.sjoin(points, tracts, how="inner", predicate="within")
    joined = joined.loc[~joined.index.duplicated(keep="first")].copy()
    joined["GEOID"] = joined.GEOID.astype(str).str.zfill(11)
    joined["year"] = joined.date.dt.year
    joined["month"] = joined.date.dt.month
    print(f"{path.name}: {len(events):,} raw, {len(selected):,} valid-period points, {len(joined):,} assigned")
    return joined[KEY + [category_col]]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrests", type=Path, required=True, help="Dated SPD Arrest Data CSV")
    parser.add_argument("--crime", type=Path, required=True, help="Dated SPD Crime Data CSV")
    parser.add_argument("--master", type=Path, help="Optional historical sparse master for overlap checks")
    parser.add_argument("--through-2026", action="store_true", help="Include January-June 2026 for a separate forecast evaluation panel")
    parser.add_argument("--verify-committed", action="store_true", help="Compare all columns to the committed derived candidate panel")
    args = parser.parse_args()
    end = pd.Timestamp("2026-06-30 23:59:59") if args.through_2026 else pd.Timestamp("2025-12-31 23:59:59")
    fire = pd.read_csv(FIRE, dtype={"GEOID": str})
    fire = fire.loc[fire.year.le(2026 if args.through_2026 else 2025)].copy()
    ids = sorted(fire.GEOID.unique())
    assert len(ids) == 259 and len(fire) == 259 * (49 if args.through_2026 else 43)
    shape = gpd.read_file(GEOMETRY)
    shape = shape.loc[shape.GEOID.isin(ids), ["GEOID", "geometry"]].to_crs(4326).sort_values("GEOID")
    assert shape.GEOID.nunique() == 259

    arrest = assign_events(args.arrests, "Arrest Occurred Date/Time", "NIBRS Description", shape, end)
    arrest_cat = arrest["NIBRS Description"].astype(str)
    arrest["Narcotics_Arrests"] = arrest_cat.isin(["Drug Equipment Violations", "Drug/Narcotic Violations"]).astype(int)
    arrest["Arrests"] = (~arrest_cat.isin(["Drug Equipment Violations", "Drug/Narcotic Violations", "", "-"])).astype(int)
    arrest_counts = arrest.groupby(KEY, as_index=False)[["Narcotics_Arrests", "Arrests"]].sum()

    crime = assign_events(args.crime, "Report DateTime", "Offense Sub Category", shape, end)
    crime["crime_narcotic_violations_includes_drug_equip"] = (
        crime["Offense Sub Category"].eq("NARCOTIC VIOLATIONS (INCLUDES DRUG EQUIP.)").astype(int)
    )
    crime_counts = crime.groupby(KEY, as_index=False)[["crime_narcotic_violations_includes_drug_equip"]].sum()

    panel = fire.merge(arrest_counts, on=KEY, how="left").merge(crime_counts, on=KEY, how="left")
    raw_cols = ["fire_overdose_calls", "Narcotics_Arrests", "Arrests", "crime_narcotic_violations_includes_drug_equip"]
    panel[raw_cols] = panel[raw_cols].fillna(0).astype(int)
    panel["date"] = pd.to_datetime(dict(year=panel.year, month=panel.month, day=1))
    panel = panel.sort_values(["GEOID", "date"]).reset_index(drop=True)

    local_od = ["fire_overdose_calls_mean_3mo", "fire_overdose_calls_lag1", "fire_overdose_calls_momentum_3mo"]
    crime_feat = "crime_narcotic_violations_includes_drug_equip_mean3"
    narc_feat = "Narcotics_Arrests_lag1"
    arrest_feat = "Arrests_mad3"
    local = local_od + [crime_feat, narc_feat, arrest_feat]
    grouped = panel.groupby("GEOID", sort=False)
    od = grouped.fire_overdose_calls
    panel[local_od[0]] = od.transform(lambda s: s.shift(1).rolling(3, min_periods=1).mean())
    panel[local_od[1]] = od.shift(1)
    panel[local_od[2]] = panel[local_od[0]] - od.transform(lambda s: s.shift(4).rolling(3, min_periods=1).mean())
    panel[crime_feat] = grouped["crime_narcotic_violations_includes_drug_equip"].transform(
        lambda s: (np.log1p(s).shift(1) + np.log1p(s).shift(2) + np.log1p(s).shift(3)) / 3
    )
    panel[narc_feat] = grouped.Narcotics_Arrests.transform(lambda s: np.log1p(s).shift(1))
    panel[arrest_feat] = grouped.Arrests.transform(
        lambda s: np.log1p(s).shift(1).rolling(3).apply(lambda x: np.mean(np.abs(x - np.mean(x))), raw=True)
    )
    panel[local] = panel[local].fillna(0)

    queen = Queen.from_dataframe(shape, ids=shape.GEOID.tolist(), silence_warnings=True)
    queen.transform = "r"
    id_order = shape.GEOID.tolist()
    spatial = []
    for date, month in panel.groupby("date", sort=True):
        x = month.set_index("GEOID").reindex(id_order)[local].to_numpy()
        wx = queen.sparse.dot(x)
        block = pd.DataFrame(wx, columns=[f"W_{c}" for c in local])
        block["GEOID"] = id_order
        block["date"] = date
        spatial.append(block)
    panel = panel.merge(pd.concat(spatial, ignore_index=True), on=["GEOID", "date"], validate="one_to_one")
    panel = panel.sort_values(["date", "GEOID"]).reset_index(drop=True)

    if args.master:
        # Historical master is sparse and is not the candidate-panel input.
        master = pd.read_csv(args.master, dtype={"GEOID": str}, usecols=KEY + raw_cols)
        check = panel[KEY + raw_cols].merge(master, on=KEY, suffixes=("_new", "_old"), how="inner")
        print(f"Original master overlap: {len(check):,} tract-months")
        for col in raw_cols:
            diff = check[f"{col}_new"] - check[f"{col}_old"].fillna(0)
            print(f"{col}: {int(diff.ne(0).sum()):,} mismatched rows; total difference {diff.sum():,.0f}")

    HERE.mkdir(parents=True, exist_ok=True)
    out = HERE / ("candidate_panel_259_through_2026.csv" if args.through_2026 else "candidate_panel_259.csv")
    panel.to_csv(out, index=False)
    if args.verify_committed:
        committed = ROOT / "data/derived" / ("bpr_candidate_panel_259_through_2026.csv" if args.through_2026 else "candidate_panel_259.csv")
        expected = pd.read_csv(committed, dtype={"GEOID": str})
        actual = pd.read_csv(out, dtype={"GEOID": str})
        pd.testing.assert_frame_equal(actual, expected, check_dtype=False, atol=1e-12, rtol=1e-12)
        print(f"Verified all {len(actual):,} rows against {committed}")
    print(f"Wrote {len(panel):,} rows to {out}")


if __name__ == "__main__":
    main()
