# Corrected study area and historical exclusion

The dated Seattle Fire source identifies **261** Seattle service tracts. The revised study uses **259**: tracts with positive 2020 Census population and all seven socioeconomic typology indicators in the official 2022 Census Planning Database. The two exclusions are:

| GEOID | Reason | 2020 Census population | Held-window Fire overdose calls |
| --- | --- | ---: | ---: |
| 53033990100 | Zero 2020 population | 0 | 0 |
| 53033005303 | Missing ACS median household income estimate | 5,310 | 9 |

The included 259 tracts have **6,734** July 2022–June 2026 recorded Fire overdose-response calls. Six monthly 2026 origins therefore produce **1,554** held-out tract-month predictions. Spatial Queen weights are constructed on these same 259 tracts. The [261-row ledger](../data/derived/study_area_tracts.csv) records current inclusion and reasons, 2020 Census population, seven-field completeness, and Fire call totals. The [ledger builder](../scripts/build_study_area_ledger.py) rebuilds it from dated Fire and PDB source files.

## Why the accepted PDF reported 235

Earlier code removed 24 tracts under a “zero population” label, then two additional tracts without a legacy typology match. The official 2022 PDB shows **positive population in all 24** historically hardcoded tracts. A prejoined ACS file omitted them; a subsequent merge filled missing ACS values with zero. The “zero population” values were merge placeholders. Twenty-three of those 24 tracts are included in the corrected 259-tract cohort; the remaining one is GEOID 53033005303, which lacks the median income estimate. Of the two other legacy exclusions, GEOID 53033027702 is now included and GEOID 53033990100 is the truly zero-population tract.

The ledger keeps historical_exclusion_step only as provenance. It is **not** the current exclusion rule. The current_exclusion_reason column and included_in_paper flag describe the revised study. The accepted 235-tract PDF remains in Git history, but its exclusion explanation and numerical results must not be cited as the current analysis.

## Rebuild

With local copies of the dated public Fire snapshot and the official PDB tract CSV:

    python scripts/build_study_area_ledger.py /path/to/Seattle_Real_Time_Fire_911_Calls_20260724.csv /path/to/pdb2022tr.csv

The script checks the 261 Fire tracts, 259 included tracts, exact two excluded IDs, 6,734 included calls, positive population and ACS completeness, and writes the result under results/reproduced. [Data provenance](DATA_PROVENANCE.md) records public links and source hashes.
