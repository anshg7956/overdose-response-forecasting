"""Rebuild the corrected 259-of-261 study-area ledger from dated public files.

The historical 24-ID exclusion is recorded separately from the current reason.
Twenty-three of those tracts are in the corrected study cohort.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
GEOMETRY = ROOT / "data/geometry/tl_2025_53_tract.shp"
INCLUDED = ROOT / "data/derived/acs_context_tract.csv"
DEFAULT_OUTPUT = ROOT / "results/reproduced/study_area_tracts.csv"
OVERDOSE_TYPES = {
    "Medic Response- Overdose",
    "BC Med Response Overdose",
    "Medic Response- Overdose 14",
}
# Copied from the historical scripts/dataset_creation/remove_unpopulated_tracts.py.
# The name of that script is not evidence that these tracts lack residents.
HISTORICALLY_LABELED_ZERO_POPULATION = {
    "53033000601", "53033001201", "53033001202", "53033005303",
    "53033007800", "53033008700", "53033008800", "53033009600",
    "53033009701", "53033009702", "53033010101", "53033010301",
    "53033010302", "53033010401", "53033010402", "53033010501",
    "53033010502", "53033010602", "53033010900", "53033011002",
    "53033012000", "53033012100", "53033026700", "53033031603",
}
ACS_FEATURES = (
    "pct_Prs_Blw_Pov_Lev_ACS_16_20",
    "Med_HHD_Inc_ACS_16_20",
    "pct_Not_HS_Grad_ACS_16_20",
    "pct_Civ_unemp_16p_ACS_16_20",
    "pct_No_Health_Ins_ACS_16_20",
    "pct_Renter_Occp_HU_ACS_16_20",
    "pct_Pop_25_44_ACS_16_20",
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fire_csv", type=Path, help="Seattle Fire snapshot dated 2026-07-24")
    parser.add_argument("pdb_csv", type=Path, help="Official 2022 PDB tract CSV")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    events = pd.read_csv(args.fire_csv, usecols=["Type", "Datetime", "Latitude", "Longitude"])
    dates = pd.to_datetime(events.Datetime, format="%Y %b %d %I:%M:%S %p", errors="coerce")
    lat = pd.to_numeric(events.Latitude, errors="coerce")
    lon = pd.to_numeric(events.Longitude, errors="coerce")
    valid = (
        dates.notna() & lat.between(47.0, 48.0) & lon.between(-122.6, -121.8)
        & lat.ne(0) & lon.ne(0)
        & dates.between("2022-06-01", "2026-07-24 23:59:59")
    )
    points = gpd.GeoDataFrame(
        {"date": dates.loc[valid], "Type": events.loc[valid, "Type"]},
        geometry=gpd.points_from_xy(lon.loc[valid], lat.loc[valid]), crs=4326,
    )
    tracts = gpd.read_file(GEOMETRY)
    tracts = tracts.loc[tracts.COUNTYFP.eq("033"), ["GEOID", "geometry"]].to_crs(4326)
    joined = gpd.sjoin(points, tracts, how="inner", predicate="within")
    joined = joined.loc[~joined.index.duplicated(keep="first")].copy()
    fire_geoids = sorted(joined.GEOID.unique())
    if len(fire_geoids) != 261:
        raise ValueError(f"Expected 261 Fire-service tracts, found {len(fire_geoids)}")

    included = set(pd.read_csv(INCLUDED, dtype={"GIDTR": str}, usecols=["GIDTR"]).GIDTR)
    if len(included) != 259 or not included.issubset(fire_geoids):
        raise ValueError("The released 259 tracts are not a subset of the Fire universe")
    excluded = set(fire_geoids) - included
    if excluded != {"53033005303", "53033990100"}:
        raise ValueError(f"Unexpected corrected-cohort exclusions: {sorted(excluded)}")

    outcome = joined.loc[
        joined.Type.isin(OVERDOSE_TYPES)
        & joined.date.between("2022-07-01", "2026-06-30 23:59:59")
    ].groupby("GEOID").size()
    ledger = pd.DataFrame({"GEOID": fire_geoids})
    ledger["included_in_paper"] = ledger.GEOID.isin(included)
    ledger["historical_exclusion_step"] = "included"
    ledger.loc[ledger.GEOID.isin(HISTORICALLY_LABELED_ZERO_POPULATION),
               "historical_exclusion_step"] = "hardcoded_as_zero_population"
    ledger.loc[~ledger.GEOID.isin(HISTORICALLY_LABELED_ZERO_POPULATION)
               & ledger.GEOID.isin({"53033027702", "53033990100"}),
               "historical_exclusion_step"] = "no_legacy_typology_match"
    ledger["current_exclusion_reason"] = "included"
    ledger.loc[ledger.GEOID.eq("53033005303"), "current_exclusion_reason"] = "missing_acs_median_income"
    ledger.loc[ledger.GEOID.eq("53033990100"), "current_exclusion_reason"] = "zero_2020_population"
    ledger["overdose_calls_2022_07_to_2026_06"] = ledger.GEOID.map(outcome).fillna(0).astype(int)

    census = pd.read_csv(
        args.pdb_csv, dtype={"GIDTR": str},
        usecols=["GIDTR", "Tot_Population_CEN_2020", "Tot_Population_ACS_16_20", *ACS_FEATURES],
    )
    census = census.loc[census.GIDTR.isin(fire_geoids)].copy()
    if len(census) != 261 or census.GIDTR.duplicated().any():
        raise ValueError("Expected exactly one official PDB row per Fire-service tract")
    census["seven_acs_indicators_complete"] = True
    for column in ACS_FEATURES:
        numeric = pd.to_numeric(census[column].astype(str).str.replace(r"[$,]", "", regex=True), errors="coerce")
        census["seven_acs_indicators_complete"] &= numeric.notna()
    census = census.rename(columns={
        "GIDTR": "GEOID", "Tot_Population_CEN_2020": "population_cen_2020",
        "Tot_Population_ACS_16_20": "population_acs_2016_2020",
    })
    ledger = ledger.merge(
        census[["GEOID", "population_cen_2020", "population_acs_2016_2020",
                "seven_acs_indicators_complete"]], on="GEOID", validate="one_to_one",
    )
    population = pd.to_numeric(ledger.population_cen_2020, errors="raise")
    expected_inclusion = population.gt(0) & ledger.seven_acs_indicators_complete
    if not ledger.included_in_paper.equals(expected_inclusion):
        raise ValueError("Committed cohort does not equal positive-population, ACS-complete tracts")
    ledger = ledger[[
        "GEOID", "included_in_paper", "current_exclusion_reason", "historical_exclusion_step",
        "population_cen_2020", "population_acs_2016_2020",
        "seven_acs_indicators_complete", "overdose_calls_2022_07_to_2026_06",
    ]]
    if ledger.overdose_calls_2022_07_to_2026_06.sum() != 6743:
        raise ValueError("The Fire snapshot does not reproduce the original 6,743 calls")
    if ledger.loc[ledger.included_in_paper, "overdose_calls_2022_07_to_2026_06"].sum() != 6734:
        raise ValueError("The Fire snapshot does not reproduce the corrected cohort's 6,734 included calls")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ledger.to_csv(args.output, index=False)
    print(f"Wrote {len(ledger)} Fire-service tracts to {args.output}")
    print(ledger.groupby("current_exclusion_reason").agg(
        tracts=("GEOID", "size"), population_2020=("population_cen_2020", "sum"),
        calls=("overdose_calls_2022_07_to_2026_06", "sum"),
    ).to_string())


if __name__ == "__main__":
    main()
