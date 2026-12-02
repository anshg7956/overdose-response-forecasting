# Analysis-ready data included in this repository

`acs_context_tract.csv` is the study-specific socioeconomic extract, with one row per operational tract (235 rows). It includes only the fields needed for the paper's context typology and audit; it is not a copy of the full Census Planning Database. All eight fields were verified against the official 2022 Planning Database's 2016–2020 ACS five-year estimates for all 235 tracts. `../../scripts/prepare_acs_context.py` can repeat that check using the full public Census CSV; see `../../docs/DATA_PROVENANCE.md`.

| Column | Meaning and unit | Use |
| --- | --- | --- |
| `GIDTR` | 11-digit census tract GEOID | Join key |
| `pct_Prs_Blw_Pov_Lev_ACS__` | People below poverty level, percent | Typology and audit |
| `Med_HHD_Inc_Thousands_ACS__` | Median household income, thousands of dollars | Typology and audit |
| `pct_Not_HS_Grad_ACS__` | People without a high-school diploma, percent | Typology |
| `pct_Civ_unemp_16p_ACS__` | Civilian unemployment, percent | Typology |
| `Pct_No_Health_Ins_CALCULATED_ACS__` | Uninsured, percent | Typology and audit |
| `pct_Renter_Occp_HU_ACS__` | Renter-occupied housing units, percent | Typology and audit |
| `pct_Pop_25_44_ACS__` | Population aged 25–44, percent | Typology and audit |
| `pct_NH_Blk_alone_ACS__` | Non-Hispanic Black population, percent | Audit only |

`fire_tract_month.csv` has 11,515 rows: the same 235 tracts for each month from June 2022 through June 2026. `fire_overdose_calls` is the monthly recorded Seattle Fire overdose-response dispatch count. `observed_in_merged_source` indicates whether the original merged file had an explicit row; absent rows were filled with zero for the complete panel. See `../../docs/DATA_PROVENANCE.md` for the exact raw snapshot, aggregation check, and source limitations.

Neither ACS indicators nor typology labels are inputs to the forecast models.

`study_area_tracts.csv` is a 261-row provenance ledger for the observed Fire-service tract universe. It records whether each tract is among the paper's 235, the step used by the historical project code to exclude it, official 2020 Census and 2016–2020 ACS population, completeness of the seven ACS typology indicators, and overdose-category Fire dispatch counts during July 2022–June 2026. The value `hardcoded_as_zero_population` is the **historical code label**, not a validated population classification. See [the study-area audit](../../docs/STUDY_AREA.md).
