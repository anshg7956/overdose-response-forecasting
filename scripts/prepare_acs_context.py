"""Rebuild and verify the study-specific ACS extract from the 2022 PDB tract CSV."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "data/derived/fire_tract_month.csv"
REFERENCE = ROOT / "data/derived/acs_context_tract.csv"
DEFAULT_OUTPUT = ROOT / "results/reproduced/acs_context_from_pdb2022.csv"

# Full-release field name -> study-specific field name. The income field is
# divided by 1,000 below; all others already have the study's percent units.
FIELDS = {
    "pct_Prs_Blw_Pov_Lev_ACS_16_20": "pct_Prs_Blw_Pov_Lev_ACS__",
    "Med_HHD_Inc_ACS_16_20": "Med_HHD_Inc_Thousands_ACS__",
    "pct_Not_HS_Grad_ACS_16_20": "pct_Not_HS_Grad_ACS__",
    "pct_Civ_unemp_16p_ACS_16_20": "pct_Civ_unemp_16p_ACS__",
    "pct_No_Health_Ins_ACS_16_20": "Pct_No_Health_Ins_CALCULATED_ACS__",
    "pct_Renter_Occp_HU_ACS_16_20": "pct_Renter_Occp_HU_ACS__",
    "pct_Pop_25_44_ACS_16_20": "pct_Pop_25_44_ACS__",
    "pct_NH_Blk_alone_ACS_16_20": "pct_NH_Blk_alone_ACS__",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdb_csv", type=Path, help="Official 2022 PDB tract file, pdb2022tr.csv")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    tracts = sorted(pd.read_csv(PANEL, dtype={"GEOID": str}, usecols=["GEOID"]).GEOID.unique())
    if len(tracts) != 235:
        raise ValueError(f"Expected 235 operational tracts; found {len(tracts)}")
    source = pd.read_csv(args.pdb_csv, dtype={"GIDTR": str}, usecols=["GIDTR", *FIELDS])
    source = source.loc[source.GIDTR.isin(tracts)].copy()
    if len(source) != 235 or source.GIDTR.duplicated().any():
        raise ValueError("The PDB file does not have exactly one row for each study tract")
    source = source.sort_values("GIDTR").reset_index(drop=True)
    source["Med_HHD_Inc_ACS_16_20"] = (
        source["Med_HHD_Inc_ACS_16_20"].astype(str).str.replace(r"[$,]", "", regex=True)
    )
    output = source.rename(columns=FIELDS)[["GIDTR", *FIELDS.values()]].copy()
    for column in FIELDS.values():
        output[column] = pd.to_numeric(output[column], errors="raise")
    output["Med_HHD_Inc_Thousands_ACS__"] /= 1000.0

    reference = pd.read_csv(REFERENCE, dtype={"GIDTR": str}).sort_values("GIDTR").reset_index(drop=True)
    if output.GIDTR.tolist() != reference.GIDTR.tolist():
        raise AssertionError("Study tract identifiers differ from the committed extract")
    for column in FIELDS.values():
        if not np.allclose(output[column], reference[column], rtol=0, atol=1e-9):
            raise AssertionError(f"The 2022 PDB values differ from the committed extract: {column}")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    output.to_csv(args.output, index=False)
    print(f"Verified all {len(tracts)} tracts and {len(FIELDS)} ACS fields against the 2022 PDB")
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
