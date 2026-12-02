# Data provenance and reconstruction

## Recorded overdose-response outcome

The outcome is monthly Seattle Fire dispatches in the three overdose response categories used by `scripts/prepare_fire_counts.py`, mapped by event location to 2025 TIGER/Line census tracts. The committed `data/derived/fire_tract_month.csv` contains 235 tracts × 49 months (June 2022–June 2026), or 11,515 tract-month rows. It was extracted from the final local analysis panel. Of these rows, 9,289 had a row in that merged source; 2,226 were absent and were set to zero in the complete panel. `observed_in_merged_source` records this distinction.

The matching raw public snapshot on the researcher's machine was `Seattle_Real_Time_Fire_911_Calls_20260724.csv` (SHA-256 `dc6a98206b0fa26987ef6feb86ececb77d93dd5e256a32dae4c2d15402044112`). Rebuilding with `scripts/prepare_fire_counts.py` produced 6,488 included dispatches and exactly the same 11,515 monthly counts, including all completed months in the study period. This verifies the aggregate counts for that snapshot. The raw event-level file is not committed. A current download from the [Seattle Fire public dataset](https://data.seattle.gov/d/kzjm-xkqj) may differ as the feed is updated.

To check a local copy of that snapshot:

```bash
PYTHONPATH=src python scripts/prepare_fire_counts.py /path/to/Seattle_Real_Time_Fire_911_Calls_20260724.csv
```

`data/geometry/` holds the five core files from the [2025 Washington census tract TIGER/Line release](https://www2.census.gov/geo/tiger/TIGER2025/TRACT/tl_2025_53_tract.zip). The shapefile's SHA-256 is `4b820e9bb21b5567460729cbb8974bf0fda8aca9ff88339fc0b526dbf5f01ea4`. The analyses use only the 235-tract operational footprint.

The 261-tract Fire-service universe and historical exclusions are recorded in `data/derived/study_area_tracts.csv`. [STUDY_AREA.md](STUDY_AREA.md) explains why the original “zero population” label for 24 excluded tracts does not agree with the official Census data. `scripts/build_study_area_ledger.py` can rebuild this ledger from the dated Fire snapshot and official 2022 PDB.

## Socioeconomic context

The seven socioeconomic indicators came from the **2022 Census Planning Database**, which contains **2016–2020 ACS five-year estimates**, as stated in the camera-ready paper and confirmed by the author. The [official 2022 Planning Database page](https://www.census.gov/topics/research/guidance/planning-databases/2022.html) documents that release.

The committed `data/derived/acs_context_tract.csv` is a compact extract of the final-workflow values for the 235 study tracts: seven clustering indicators plus non-Hispanic Black share for the audit. These values regenerate the paper's assignments and audit results. See [the derived-data dictionary](../data/derived/README.md) for columns and units.

The full [official 2022 tract CSV](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) has SHA-256 `9ac193bb9194a40ac703df4df02229973014b10a519f5cffade8b857b6f4da70` and 85,395 data rows. `scripts/prepare_acs_context.py` reads the eight `_ACS_16_20` fields, converts median household income from dollars to thousands, filters the 235 study tracts, and verifies every value against the committed extract. All eight fields matched exactly for all 235 tracts. The full source file is not committed because the study-specific extract and this reconstruction script are sufficient for the paper analysis.

```bash
curl --fail --location --output pdb2022tr.csv \
  https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv
python scripts/prepare_acs_context.py pdb2022tr.csv
```

The committed compact context file's SHA-256 is `b651263ec9f092b17d49de7d6b4b4efff529093b1e256809d9b4e1cb1a691e2c`.

## Reproducibility boundary

The committed derived panel is enough to reproduce the paper's final model comparison, typologies, their candidate cluster-count comparisons, uncertainty analysis, and contextual audit. It does not recreate every upstream data-quality decision from a fresh live feed. The 2025 Poisson tuning is rerun from the included panel. The earlier decision process that selected CARE-EBM's four features is described in the paper but is not independently rerun by this release; see [REPRODUCIBILITY_LIMITS.md](REPRODUCIBILITY_LIMITS.md).
