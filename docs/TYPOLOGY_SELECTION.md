# Typology choices

The two descriptive typologies use the common 259-tract cohort, but neither supplies forecast predictors. Socioeconomic context uses seven standardized 2016–2020 ACS indicators from the official 2022 Census Planning Database. Recorded-demand type uses seven equally distance-weighted summaries of 14 Fire-demand quarters, 2022 Q3–2025 Q4.

The final ACS count is **K=3**. In the [ACS K=2–8 comparison](../results/frozen/typology_selection/acs_k2_k8_candidate_metrics.csv), K=2 has the larger silhouette (0.310 versus 0.267), but K=3 has stronger mean bootstrap agreement (0.870 versus 0.796) and three substantial groups (smallest 66). K=4 gives a group of 12. The final choice considers stability, size, and interpretation together.

The final demand count is **K=5**. In the [demand K=2–8 comparison](../results/frozen/typology_selection/demand_k2_k8_candidate_diagnostics.csv), K=5 has mean silhouette **0.610** and mean bootstrap ARI **0.975**, with smallest group 18. K=7 and K=8 have slightly lower silhouettes here (0.604 and 0.605) and lower bootstrap agreement (0.885 and 0.930). Five groups separate no observed demand, sparse demand, two recurrent patterns, and high-volume persistent demand.

Run `PYTHONPATH=src python -m paper_repro.typology_selection` for the candidate comparison, or [reproduce.sh](../scripts/reproduce.sh) for all analyses. [acs_typology.py](../src/paper_repro/acs_typology.py) and [demand_typology.py](../src/paper_repro/demand_typology.py) produce the final K=3 and K=5 assignments and stability outputs. The candidate comparisons support the **cluster-count** choices for the fixed final feature sets; they do not reconstruct every earlier exploratory feature-set decision or establish that clusters are uniquely natural.
