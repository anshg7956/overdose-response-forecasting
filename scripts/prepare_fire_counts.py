"""Rebuild the aggregate outcome from a versioned Seattle Fire public CSV.

The raw snapshot is an input supplied by the researcher; this script writes
tract-month counts only and never exports event coordinates or identifiers.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SHAPEFILE = ROOT / "data/geometry/tl_2025_53_tract.shp"
TRACTS = ROOT / "data/derived/acs_context_tract.csv"
CATEGORIES = {
    "Medic Response- Overdose",
    "BC Med Response Overdose",
    "Medic Response- Overdose 14",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("fire_csv", type=Path, help="Versioned Seattle Real Time Fire 911 Calls CSV")
    parser.add_argument("--output", type=Path, default=ROOT / "results/reproduced/rebuilt_fire_counts.csv")
    args = parser.parse_args()
    events = pd.read_csv(args.fire_csv, usecols=["Type", "Datetime", "Latitude", "Longitude"])
    dates = pd.to_datetime(events.Datetime, format="%Y %b %d %I:%M:%S %p", errors="coerce")
    lat = pd.to_numeric(events.Latitude, errors="coerce")
    lon = pd.to_numeric(events.Longitude, errors="coerce")
    good = (
        dates.notna() & lat.between(47.0, 48.0) & lon.between(-122.6, -121.8)
        & lat.ne(0) & lon.ne(0) & events.Type.isin(CATEGORIES)
        & dates.between("2022-06-01", "2026-06-30 23:59:59")
    )
    events = events.loc[good].copy()
    events["date"] = dates.loc[good]
    geometry = gpd.read_file(SHAPEFILE)
    geometry = geometry.loc[geometry.COUNTYFP.eq("033"), ["GEOID", "geometry"]].to_crs(4326)
    points = gpd.GeoDataFrame(
        events[["date"]].copy(),
        geometry=gpd.points_from_xy(events.Longitude, events.Latitude), crs=4326,
    )
    joined = gpd.sjoin(points, geometry, how="inner", predicate="within")
    joined = joined.loc[~joined.index.duplicated(keep="first")]
    joined["GEOID"] = joined.GEOID.astype(str).str.zfill(11)
    valid = sorted(pd.read_csv(TRACTS, dtype={"GIDTR": str}).GIDTR.str.zfill(11).unique())
    joined = joined.loc[joined.GEOID.isin(valid)].copy()
    joined["year"] = joined.date.dt.year
    joined["month"] = joined.date.dt.month
    counts = joined.groupby(["GEOID", "year", "month"]).size().rename("fire_overdose_calls")
    months = pd.date_range("2022-06-01", "2026-06-01", freq="MS")
    index = pd.MultiIndex.from_product([valid, months], names=["GEOID", "date"])
    output = index.to_frame(index=False)
    output["year"] = output.date.dt.year
    output["month"] = output.date.dt.month
    output = output.join(counts, on=["GEOID", "year", "month"])
    output["fire_overdose_calls"] = output.fire_overdose_calls.fillna(0).astype(int)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    output[["GEOID", "year", "month", "fire_overdose_calls"]].to_csv(args.output, index=False)
    print(f"Wrote {len(output)} tract-months; {len(joined)} included dispatches")


if __name__ == "__main__":
    main()
