# Revised paper-to-repository map

This maps the **259-tract BPR-guided revision** to the source code and copy-ready output. The accepted 235-tract PDF is historical; see [paper status](../paper/README.md). All seven revised LaTeX table environments live in [results/frozen/tables](../results/frozen/tables/), and the six manuscript PNGs plus Figure 1 TikZ source live in [results/frozen/figures](../results/frozen/figures/). [build_paper_assets.py](../scripts/build_paper_assets.py) regenerates table blocks and collects figures under `results/reproduced/`.

| Paper component | Reproduction code | Current output |
| --- | --- | --- |
| Study area and 259-tract inclusion | [study-area ledger](../scripts/build_study_area_ledger.py) | [tract ledger](../data/derived/study_area_tracts.csv) and [study-area explanation](STUDY_AREA.md) |
| 12-to-4 BPR-guided feature path | [2024 greedy search](../scripts/feature_selection/rerun_2024_bpr_greedy.py) | [selection path and trials](../results/frozen/selection/) |
| Figure 1: Fire and SPD forecast path | [asset builder](../scripts/build_paper_assets.py) | [Figure 1 TikZ block](../results/frozen/figures/figure1_architecture_updated.tex) |
| Table 1: five model comparisons | [forecast.py](../src/paper_repro/forecast.py) | [table](../results/frozen/tables/table1_forecast.tex), [metrics](../results/frozen/model_metrics.csv), [predictions](../results/frozen/model_predictions.csv) |
| 2025 Poisson tuning | [select_poisson.py](../src/paper_repro/select_poisson.py) | [selection grid](../results/frozen/poisson_2025_selection.csv) |
| Figure 2: four additive effects | [shape_and_audit_figures.py](../src/paper_repro/shape_and_audit_figures.py) | [Figure 2](../results/frozen/figures/extracted_images/fig-005-additive.png) |
| ACS K=3 and demand K=5 typologies | [acs_typology.py](../src/paper_repro/acs_typology.py), [demand_typology.py](../src/paper_repro/demand_typology.py), [typology_selection.py](../src/paper_repro/typology_selection.py) | [ACS outputs](../results/frozen/acs_typology/), [demand outputs](../results/frozen/demand_typology/), [K evidence](../results/frozen/typology_selection/) |
| Figure 3: ACS × demand overlap | [discordance_figure.py](../src/paper_repro/discordance_figure.py) | [Figure 3](../results/frozen/figures/acs-demand_crossover-tract.png), [counts](../results/frozen/figures/acs_k3_by_demand_k5_overlap_counts.csv) |
| Figure 4: contextual added value and coverage | [cell_metrics.py](../src/paper_repro/cell_metrics.py), [audit_figures.py](../src/paper_repro/audit_figures.py) | [panels A and B](../results/frozen/figures/panels/), [cell values](../results/frozen/contextual_cells.csv) |
| Table 2: source descriptions, including retained SPD crime | [asset builder](../scripts/build_paper_assets.py) | [Table 2](../results/frozen/tables/table2_sources_updated.tex) |
| Figure 5: quarterly demand trajectories | [demand_figure.py](../src/paper_repro/demand_figure.py) | [Figure 5](../results/frozen/figures/traj.png) |
| Tables 3–5: discordance and direct ACS audits | [contextual_audit.py](../src/paper_repro/contextual_audit.py) | [Tables 3](../results/frozen/tables/table3_discordance_tests.tex), [4](../results/frozen/tables/table4_acs_tertiles.tex), [5](../results/frozen/tables/table5_acs_tests.tex), [audit CSVs](../results/frozen/contextual_audit/) |
| Tables 6–7: monthly BPR and origin uncertainty | [uncertainty.py](../src/paper_repro/uncertainty.py) | [Tables 6](../results/frozen/tables/table6_monthly_bpr.tex) and [7](../results/frozen/tables/table7_uncertainty.tex), [monthly BPR](../results/frozen/monthly_bpr.csv), [uncertainty](../results/frozen/origin_uncertainty.csv) |
| Figure 6: top-10 selection frequency | [shape_and_audit_figures.py](../src/paper_repro/shape_and_audit_figures.py) | [panel C](../results/frozen/figures/panels/ebm_2026_panel_c_top10_frequency.png) |
| Temporally blocked internal-validation sensitivity | [temporal_validation.py](../src/paper_repro/temporal_validation.py) | [sensitivity outputs](../results/frozen/temporal_validation/) |

The typology figures and assignments are pre-holdout descriptions. Forecast-linked audits, Tables 3–7, and Figures 2, 4, and 6 were regenerated for the new model. `scripts/verify.py` checks the reproduced numeric values and table blocks against frozen references. The [result-change note](RESULT_CHANGE.md) identifies conclusions that must change in the revised paper text.
