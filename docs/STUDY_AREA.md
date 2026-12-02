# Study-area construction and historical missing-data rule

The camera-ready paper reports 261 observed Seattle Fire-service tracts, 24 exclusions described as zero-population tracts, two exclusions without a socioeconomic typology match, and a final 235-tract study area. The released analysis preserves that exact 235-tract universe so its reported forecasts and audits remain reproducible. The **zero-population explanation for the 24-ID exclusion is not supported by the source Census data**.

## What the original workspace shows

1. The Fire aggregation contained 261 distinct tract GEOIDs. The historical `scripts/dataset_creation/remove_unpopulated_tracts.py` contained a hardcoded set of 24 GEOIDs and removed them from the master data. The later `analysis/data_audit/scripts/build_balanced_master_panels.py` reused the same set, then dropped two tracts without an assignment in the legacy ACS typology.
2. That typology read `data/acs_merged_data/lagged_2022census_2023overdose.csv`, a prejoined ACS-and-overdose-rate file with 463 King County tract rows. The official 2022 Planning Database contains 495 King County tract rows. All 26 Fire-service tracts excluded from the paper are **absent from the prejoined 463-tract file**.
3. The original `scripts/dataset_creation/final_merger.py` filled unmatched ACS fields with zero. In `data/master_dataset_dumped/master_monthly.csv`, all 24 hardcoded tracts consequently show `Tot_Population_ACS__ = 0` in 2022–2024. Those are merge placeholders, not observed Census population zeros. This matches the recollection that population looked blank or zero at an intermediate step. The available files do not establish why the 463-tract prejoined source omitted those 32 King County tracts.

The two historical inputs used in this check have SHA-256 hashes `d35fde3976e7efa65ff82c8414f5f28cc254e2cb1942224ae26dffdc1406a05e` (prejoined ACS file) and `13eb7927e26ccb8037d9d7d34d438b7ed34a494f762dffb1128eee590b04cd55` (dumped monthly master). They are not required to rerun the final paper analysis and are not committed here.

## Direct source check

The [official 2022 PDB tract CSV](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) has SHA-256 `9ac193bb9194a40ac703df4df02229973014b10a519f5cffade8b857b6f4da70`. Its `Tot_Population_CEN_2020` field reports **positive 2020 Census population for all 24 historically labeled zero-population tracts**: 1,457–6,801 residents each, totaling 108,785. Its 2016–2020 ACS population field is also positive for all 24. Twenty-three have all seven ACS typology indicators; one (`53033005303`) lacks median household income.

The two other excluded tracts are `53033027702` (2020 population 5,171; all seven ACS indicators available) and `53033990100` (2020 population zero; ACS indicators unavailable). The dated 2026-07-24 public Fire snapshot, mapped to the same 2025 TIGER/Line geometry, contains 6,743 overdose-category dispatches from July 2022 through June 2026 across the 261 Fire tracts: 6,488 in the paper's 235 tracts, 255 in the 24 hardcoded exclusions, and zero in the remaining two. Twenty-one of the 24 hardcoded tracts had at least one such dispatch.

The 261-row [`study_area_tracts.csv`](../data/derived/study_area_tracts.csv) records the included set, the **historical code's exclusion step** (not a validated exclusion reason), official population values, ACS completeness, and Fire outcome counts. `scripts/build_study_area_ledger.py` rebuilds it from the two dated public source files:

```bash
python scripts/build_study_area_ledger.py \
  /path/to/Seattle_Real_Time_Fire_911_Calls_20260724.csv \
  /path/to/pdb2022tr.csv
```

The Fire snapshot is a changing public feed and is not committed. Its source, download date, and hash are in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). A later download may not reproduce the dated snapshot.

## Interpretation

The final 235-tract results remain reproducible for the paper's specified population. This audit establishes how the original code arrived at those IDs and shows that its historical “zero population” label was inaccurate. It does not establish that the excluded 24 tracts were unsuitable for analysis, nor estimate how the paper's results would change if the study area were expanded. That would be a separate sensitivity analysis.
