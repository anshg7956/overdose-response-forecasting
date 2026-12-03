# Data provenance and reconstruction

The repository commits compact tract-level extracts and frozen analysis results. It does not contain event-level Fire or SPD records or the full Census Planning Database. Source feeds may change after the dated July 24, 2026 snapshots used here. The hashes below identify the exact local public files used to construct the extracts.

| Source | Public link | Local snapshot SHA-256 |
| --- | --- | --- |
| Seattle Real Time Fire 911 Calls | [City of Seattle Fire](https://data.seattle.gov/Public-Safety/Seattle-Real-Time-Fire-911-Calls/kzjm-xkqj) | dc6a98206b0fa26987ef6feb86ececb77d93dd5e256a32dae4c2d15402044112 |
| SPD Arrest Data | [City of Seattle arrests](https://data.seattle.gov/Public-Safety/SPD-Arrest-Data/9bjs-7a7w) | 59793f6f1200d33125aa33c971ced902601f1acaa8e38ccd94e0708351824905 |
| SPD Crime Data: 2008–Present | [City of Seattle crime](https://data.seattle.gov/Public-Safety/SPD-Crime-Data-2008-Present/tazs-3rd5) | 144a2096b484671bc1aeb630a12a31fd5b6ef8d4b25f52746bbcd3abbe3185db |
| 2022 Census Planning Database, tract CSV | [Official Census file](https://www2.census.gov/adrm/PDB/2022/pdb2022tr.csv) | 9ac193bb9194a40ac703df4df02229973014b10a519f5cffade8b857b6f4da70 |
| 2025 TIGER/Line Washington tract shapefile | [Official Census ZIP](https://www2.census.gov/geo/tiger/TIGER2025/TRACT/tl_2025_53_tract.zip) | Committed .shp: 4b820e9bb21b5567460729cbb8974bf0fda8aca9ff88339fc0b526dbf5f01ea4 |

## Fire outcome

The outcome combines three Seattle Fire dispatch categories: Medic Response- Overdose, BC Med Response Overdose, and Medic Response- Overdose 14. Events in the dated snapshot were screened for valid date and coordinates, assigned by point-in-polygon to 2025 Census tracts, and aggregated by tract and month. The committed [fire_tract_month.csv](../data/derived/fire_tract_month.csv) contains **259 tracts × 49 months** (June 2022–June 2026), or 12,691 rows. Rebuilding from the dated Fire snapshot with [prepare_fire_counts.py](../scripts/prepare_fire_counts.py) reproduced every count exactly: **6,734** included dispatches during July 2022–June 2026. The file's SHA-256 is 5d7c6faf43380f1f516959bdb28f6a18b269dc2274a19b6f6f17854d7ea23966.

    python scripts/prepare_fire_counts.py /path/to/Seattle_Real_Time_Fire_911_Calls_20260724.csv

The observed_in_merged_source column records whether an earlier sparse merged file had a row. Its absence is **not** evidence of zero population or a true zero in Fire events. The dated raw Fire snapshot, not that sparse merge, verified the committed monthly Fire counts.

## SPD crime and arrest candidates

The two SPD event files were assigned to the same 259 tract geometry. The committed [2024 selection panel](../data/derived/candidate_panel_259.csv) contains 259 × 43 months through December 2025; the [extended panel](../data/derived/bpr_candidate_panel_259_through_2026.csv) contains 259 × 49 months through June 2026. All pre-2026 extended rows match the strict selection panel. Their SHA-256 values are 1ef621e01f76f7989c4cd99dc351df4af378a8292c02c8f0fdfb85e2f423c026 and f62d2233ef7cd7be7ef3944adece9330793171b5b940922b6d65319ba61343f5, respectively.

The selected spatial feature is constructed as follows: count reported SPD narcotics violations, including drug equipment, by tract and month; apply log(1 + count) to each of the previous **three completed months**; average those transformed values within each tract; then take the row-standardized Queen-neighbor average on the 259-tract graph. It is not an overdose-response spatial lag. The three selected Fire features are likewise based on prior completed months. [build_candidate_panel.py](../scripts/feature_selection/build_candidate_panel.py) can rebuild both panels from matching dated SPD snapshots and the committed Fire aggregate. Both 11,137-row and 12,691-row outputs were checked against the committed panels.

    python scripts/feature_selection/build_candidate_panel.py --arrests /path/to/SPD_Arrest_Data_20260724.csv --crime /path/to/SPD_Crime_Data__2008-Present_20260724.csv --verify-committed
    python scripts/feature_selection/build_candidate_panel.py --arrests /path/to/SPD_Arrest_Data_20260724.csv --crime /path/to/SPD_Crime_Data__2008-Present_20260724.csv --through-2026 --verify-committed

SPD crime counts measure **reported administrative activity**. Reporting, approval, classification, and policing practices can affect them. These files are dated snapshots, not historical month-end archives; the retrospective feature construction uses record dates, but cannot establish that every record had the same form at each historical forecast origin. A prospective use would require timestamped feed snapshots and latency monitoring.

## Census context and geography

The official **2022 PDB** supplies selected **2016–2020 ACS five-year estimates**, as stated in the paper. The committed [acs_context_tract.csv](../data/derived/acs_context_tract.csv) has eight fields for each of the 259 study tracts: seven typology indicators and non-Hispanic Black share for direct auditing. Every value was checked against the official tract CSV, including conversion of median household income to thousands of dollars. The derived file's SHA-256 is aa3f09b27ddf818ede575047de0ae520bdba11577c51bfec7e1a5f7707dd3e19. The full roughly 174 MB PDB source file is linked above, not copied into the repository.

    python scripts/prepare_acs_context.py /path/to/pdb2022tr.csv

The included 2025 TIGER/Line shape provides tract polygons and Queen adjacency. The ACS indicators and typology assignments are **not** predictors in the forecast model.

## Boundary of reproduction

The committed aggregate and candidate panels are sufficient to rerun the selected 2024 feature search, all 2026 model comparisons, typologies, audits, and figures without re-downloading event-level records. A fresh public download may not be hash-identical to the dated snapshots. The revised feature choice is retrospective after the original 2026 paper results were seen; see [feature selection](FEATURE_SELECTION.md) and [reproducibility limits](REPRODUCIBILITY_LIMITS.md).
