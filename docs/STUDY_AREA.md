# Study area

The dated Seattle Fire source identifies **261** Seattle service tracts. The study uses **259** with positive 2020 Census population and complete values for all seven socioeconomic typology indicators in the official 2022 Census Planning Database. Two tracts do not meet those criteria:

| GEOID | Reason | 2020 Census population | Held-window Fire overdose calls |
| --- | --- | ---: | ---: |
| 53033990100 | Zero 2020 population | 0 | 0 |
| 53033005303 | Missing ACS median household income estimate | 5,310 | 9 |

The 259 study tracts have **6,734** recorded Fire overdose-response calls from July 2022 through June 2026. Six monthly 2026 origins produce **1,554** held-out tract-month predictions. Queen-contiguity weights are constructed on these same 259 tracts. The [261-row ledger](../data/derived/study_area_tracts.csv) records inclusion, 2020 Census population, ACS completeness, and Fire call totals. The [ledger builder](../scripts/build_study_area_ledger.py) reconstructs it from the dated Fire and PDB source files.

## Rebuild

With local copies of the dated public Fire snapshot and the official PDB tract CSV:

    python scripts/build_study_area_ledger.py /path/to/Seattle_Real_Time_Fire_911_Calls_20260724.csv /path/to/pdb2022tr.csv

The script checks the 261 Fire-service tracts, the 259 included tracts, the two excluded IDs, the 6,734 included calls, positive population, and ACS completeness. It writes the ledger under `results/reproduced/`. [Data provenance](DATA_PROVENANCE.md) records source links and hashes.
