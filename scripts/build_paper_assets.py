#!/usr/bin/env python3
"""Build copy-ready paper assets for the 259-tract BPR-guided model."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "results/reproduced"
FROZEN = ROOT / "results/frozen"
TABLES = SOURCE / "tables"
FIGURES = SOURCE / "manuscript_figures"
EOL = " " + chr(92) * 2


def df(path: str) -> pd.DataFrame:
    return pd.read_csv(SOURCE / path)


def fmt_q(value: float) -> str:
    return "$<0.001$" if value < 0.001 else f"{value:.3f}"


def fmt_p4(value: float) -> str:
    return "$<0.0001$" if value < 0.0001 else f"{value:.3f}"


def signed(value: float, digits: int = 3) -> str:
    return f"${value:+.{digits}f}$"


def fmt_delta(value: float) -> str:
    return f"${value:.3f}$" if value < 0 else f"{value:.3f}"


def save(name: str, body: str) -> None:
    (TABLES / name).write_text(body.strip() + "\n")


def table1() -> None:
    data = df("model_metrics.csv").set_index("model")
    order = [
        ("one_month_persistence", "One-month persistence"),
        ("three_month_persistence", "Three-month persistence"),
        ("xgb_poisson_expanded", "Count-aware spatiotemporal XGBoost"),
        ("xgboost_four_input", "XGBoost regression (four inputs)"),
        ("care_ebm_additive", "Four-feature CARE-EBM"),
    ]
    columns = ["mae", "rmse", "r2", "bpr_5", "bpr_10", "bpr_20"]
    best = {c: (data[c].max() if c in {"r2", "bpr_5", "bpr_10", "bpr_20"} else data[c].min()) for c in columns}
    rows = []
    for key, label in order:
        values = []
        for col in columns:
            v = data.loc[key, col]
            text = f"{v:.3f}"
            if abs(v - best[col]) < 1e-12:
                text = "\\textbf{" + text + "}"
            values.append(text)
        rows.append(label + " & " + " & ".join(values) + EOL)
    body = r"""
\begin{table}[htbp]
\caption{Pooled rolling-origin performance across all 1,554 tract-month forecasts in the January--June 2026 holdout. The count-aware spatiotemporal XGBoost had the lowest MAE and RMSE and highest $R^2$; four-input XGBoost had the highest BPR@5; and the BPR-guided CARE-EBM had the highest BPR@10 and BPR@20. Both four-input models use the newly selected Fire and neighboring narcotics-crime features.}
\label{tab:forecast}
\centering
\small
\begin{tabular}{lrrrrrr}
\toprule
Model & MAE & RMSE & $R^2$ & BPR@5 & BPR@10 & BPR@20 \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    save("table1_forecast.tex", body)


def table3() -> None:
    data = df("contextual_audit/discordance_omnibus_tests.csv").set_index("metric")
    labels = [("care_mae", "CARE-EBM MAE"), ("delta_mae", "CARE-EBM $-$ persistence $\\Delta$MAE"), ("selection_gap", "Top-10 selection gap")]
    rows = []
    for key, label in labels:
        v = data.loc[key]
        rows.append(f"{label} & {v.eta_squared:.3f} & {fmt_p4(v.permutation_p)} & {fmt_p4(v.fdr_q_across_metrics)}" + EOL)
    body = r"""
\begin{table}[htbp]
\caption{Tract-level permutation tests across the 14 observed socioeconomic $\times$ demand cells. $\Delta$MAE is CARE-EBM minus three-month-persistence absolute error, so negative values favor CARE-EBM. The selection gap is CARE-EBM top-10 frequency minus realized top-10 frequency. FDR is controlled across the three omnibus outcomes.}
\label{tab:discordance-tests}
\centering
\small
\begin{tabular}{lrrr}
\toprule
Outcome & $\eta^2$ & Permutation $p$ & FDR $q$ \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    save("table3_discordance_tests.tex", body)


def table4() -> None:
    data = df("contextual_audit/acs_dimension_tertile_stratification.csv")
    dimensions = ["Poverty share", "Non-Hispanic Black share", "Uninsured share", "Renter share", "Median household income", "Age 25--44 share"]
    out = []
    for dimension in dimensions:
        subset = data.loc[data.audit.eq(dimension)].set_index("stratum")
        for index, stratum in enumerate(["Low", "Middle", "High"]):
            v = subset.loc[stratum]
            prefix = dimension if index == 0 else ""
            gap = f"${v.selection_gap * 100:+.2f}$ pp"
            out.append(f"{prefix} & {stratum} & {v.care_mae:.3f} & {v.persistence_mae:.3f} & {fmt_delta(v.delta_mae)} & {gap} & {v.care_within_stratum_bpr:.3f}" + EOL)
        if dimension != dimensions[-1]:
            out.append("\\addlinespace")
    body = r"""
\begin{table}[htbp]
\caption{Held-out performance by direct ACS tertile. $\Delta$MAE is CARE-EBM minus persistence; negative values favor CARE-EBM. Selection gap is the CARE-EBM top-10 rate minus the realized top-10 rate, in percentage points. BPR is computed within each tertile at a monthly capacity of three tracts.}
\label{tab:acs-strata}
\centering
\scriptsize
\setlength{\tabcolsep}{3.5pt}
\begin{tabular}{llrrrrr}
\toprule
ACS dimension & Tertile & CARE MAE & Persistence MAE & $\Delta$MAE & Selection gap & CARE BPR \\
\midrule
""" + "\n".join(out) + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    save("table4_acs_tertiles.tex", body)


def table5() -> None:
    data = df("contextual_audit/acs_dimension_omnibus_tests.csv")
    pivot = data.pivot(index="dimension", columns="metric", values="fdr_q_across_all_dimensions_and_metrics")
    dimensions = ["Poverty share", "Non-Hispanic Black share", "Uninsured share", "Renter share", "Median household income", "Age 25--44 share"]
    rows = [f"{name} & {fmt_q(pivot.loc[name, 'care_mae'])} & {fmt_q(pivot.loc[name, 'delta_mae'])} & {fmt_q(pivot.loc[name, 'selection_gap'])}" + EOL for name in dimensions]
    body = r"""
\begin{table}[htbp]
\caption{FDR-adjusted $q$-values for between-tertile permutation tests. Correction is applied jointly across the 18 dimension--outcome tests.}
\label{tab:acs-tests}
\centering
\small
\begin{tabular}{lrrr}
\toprule
ACS dimension & CARE MAE & $\Delta$MAE & Top-10 selection gap \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    save("table5_acs_tests.tex", body)


def table6() -> None:
    data = df("monthly_bpr.csv")
    rows = []
    for month in range(1, 7):
        month_data = data.loc[data.month.eq(month)].set_index("capacity")
        vals = [f"{month_data.loc[k, model]:.3f}" for k in (5, 10, 20) for model in ("persistence", "care_ebm")]
        rows.append(["Jan", "Feb", "Mar", "Apr", "May", "Jun"][month - 1] + " & " + " & ".join(vals) + EOL)
    means = [f"\\textbf{{{data.loc[data.capacity.eq(k), model].mean():.3f}}}" for k in (5, 10, 20) for model in ("persistence", "care_ebm")]
    rows += ["\\midrule", "\\textbf{Mean} & " + " & ".join(means) + EOL]
    body = r"""
\begin{table}[htbp]
\caption{Month-specific Best-Possible Reach (BPR) for three-month persistence and the CARE-EBM on the 2026 rolling-origin holdout. CARE-EBM provides little advantage at a capacity of five tracts, but improves reach at $k=10$ in five months and at $k=20$ in all six months.}
\centering
\small
\begin{tabular}{lrrrrrr}
\toprule
& \multicolumn{2}{c}{BPR@5}
& \multicolumn{2}{c}{BPR@10}
& \multicolumn{2}{c}{BPR@20} \\
\cmidrule(lr){2-3}
\cmidrule(lr){4-5}
\cmidrule(lr){6-7}
Month & Persistence & CARE-EBM & Persistence & CARE-EBM & Persistence & CARE-EBM \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\label{tab:monthly_bpr}
\end{table}
"""
    save("table6_monthly_bpr.tex", body)


def table7() -> None:
    data = df("origin_uncertainty.csv").set_index("metric")
    rows = []
    for metric in ("RMSE", "BPR@5", "BPR@10", "BPR@20"):
        v = data.loc[metric]
        scale = 1 if metric == "RMSE" else 100
        digits = 3 if metric == "RMSE" else 1
        suffix = "" if metric == "RMSE" else " pp"
        point = signed(v.care_minus_persistence * scale, digits) + suffix
        ci = f"[{signed(v.origin_bootstrap_95_low * scale, digits)}, {signed(v.origin_bootstrap_95_high * scale, digits)}]" + suffix
        loo = f"[{signed(v.leave_one_origin_out_min * scale, digits)}, {signed(v.leave_one_origin_out_max * scale, digits)}]" + suffix
        rows.append(f"{metric} & {point} & {ci} & {loo}" + EOL)
    body = r"""
\begin{table}[htbp]
\caption{Paired forecast-origin uncertainty analysis comparing the CARE-EBM with three-month persistence on the January--June 2026 rolling-origin holdout. Differences are CARE-EBM minus persistence; negative RMSE differences and positive BPR differences favor CARE-EBM. The 95\% origin-resampling intervals and leave-one-origin-out ranges summarize stability across the six held-out months.}
\label{tab:robustness}
\centering
\small
\begin{tabular}{lrrr}
\toprule
Metric & CARE-EBM $-$ 3mo avg & 95\% origin-resampling interval & Leave-one-origin-out range \\
\midrule
""" + "\n".join(rows) + r"""
\bottomrule
\end{tabular}
\end{table}
"""
    save("table7_uncertainty.tex", body)


def copy_figures_and_static() -> None:
    paths = {
        "extracted_images/fig-005-additive.png": SOURCE / "figures/figure2_additive_main_effects.png",
        "acs-demand_crossover-tract.png": SOURCE / "figures/acs_k3_by_demand_k5_discordance_matrix.png",
        "panels/ebm_2026_panel_a_added_value.png": SOURCE / "figures/ebm_2026_panel_a_added_value.png",
        "panels/ebm_2026_panel_b_top10_coverage.png": SOURCE / "figures/ebm_2026_panel_b_top10_coverage.png",
        "traj.png": SOURCE / "demand_typology/figures/median_demand_cluster_trajectories.png",
        "panels/ebm_2026_panel_c_top10_frequency.png": SOURCE / "figures/ebm_2026_panel_c_top10_frequency.png",
    }
    manifest = {}
    for relative, source in paths.items():
        destination = FIGURES / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        manifest[relative] = hashlib.sha256(destination.read_bytes()).hexdigest()
    shutil.copy2(FROZEN / "figures/figure1_architecture_updated.tex",
                 FIGURES / "figure1_architecture_updated.tex")
    shutil.copy2(FROZEN / "tables/table2_sources_updated.tex",
                 TABLES / "table2_sources_updated.tex")
    (SOURCE / "paper_asset_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main() -> None:
    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    for fn in (table1, table3, table4, table5, table6, table7):
        fn()
    copy_figures_and_static()
    print(f"Built paper assets under {SOURCE}")


if __name__ == "__main__":
    main()
