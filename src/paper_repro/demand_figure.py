#!/usr/bin/env python3
"""Plot median raw quarterly call trajectories for the final demand K=5 solution."""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .demand_typology import LABELS, PANEL, PERIODS, aggregate_quarters


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/demand_typology"
FIGURES = OUT / "figures"
ASSIGNMENTS = OUT / "reference_cluster_assignments.csv"
COLORS = {
    1: "#2E7D32",
    2: "#0072B2",
    3: "#F0E442",
    4: "#E69F00",
    5: "#C62828",
}
MARKERS = {1: "o", 2: "s", 3: "^", 4: "D", 5: "P"}
PLOT_LABELS = {**LABELS, 4: "Recurrent moderate / recent-higher demand"}


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    panel = pd.read_csv(PANEL, dtype={"GEOID": str})
    panel = panel.loc[((panel["year"] > 2022) | ((panel["year"] == 2022) & (panel["month"] >= 7))) &
                      (panel["year"] < 2026)].copy()
    quarterly = aggregate_quarters(panel, PERIODS)
    assignments = pd.read_csv(ASSIGNMENTS, dtype={"GEOID": str})[["GEOID", "cluster"]]
    data = quarterly.merge(assignments, on="GEOID", how="inner", validate="many_to_one")
    profile = (data.groupby(["cluster", "period"], observed=True)["fire_overdose_calls"].median()
               .rename("median_calls_per_tract").reset_index())
    profile["period"] = pd.Categorical(profile["period"], PERIODS, ordered=True)
    profile = profile.sort_values(["cluster", "period"])
    sizes = assignments["cluster"].value_counts().to_dict()
    profile.to_csv(OUT / "median_cluster_trajectory_profile.csv", index=False)

    fig, axis = plt.subplots(figsize=(12.5, 7.2))
    x = np.arange(len(PERIODS))
    for cluster in range(1, 6):
        values = profile.loc[profile["cluster"].eq(cluster), "median_calls_per_tract"].to_numpy(float)
        label = f"{PLOT_LABELS[cluster]} (n={sizes[cluster]})"
        if cluster in {1, 2}:
            label = f"{PLOT_LABELS[cluster]} — median = 0 throughout (n={sizes[cluster]})"
        axis.plot(x, values, color=COLORS[cluster], marker=MARKERS[cluster], linewidth=2.6,
                  markersize=6.5, label=label)
    axis.set_title("Median quarterly recorded Fire overdose-response calls by demand-signature cluster",
                   fontsize=15, fontweight="bold", pad=14)
    axis.set_xlabel("Quarter", fontsize=12)
    axis.set_ylabel("Median calls per tract", fontsize=12)
    axis.set_xticks(x, PERIODS, rotation=40, ha="right")
    axis.set_xlim(-.25, len(PERIODS) - .75)
    axis.set_ylim(bottom=0)
    axis.grid(axis="y", color="#d9dfe6", linewidth=.8)
    axis.spines[["top", "right"]].set_visible(False)
    legend = axis.legend(title="Demand-signature cluster", frameon=True, facecolor="white", edgecolor="#cbd5e1",
                         loc="upper left", fontsize=9.4, title_fontsize=10.2)
    for handle in legend.legend_handles:
        handle.set_linewidth(2.6)
    fig.text(
        .5, .012,
        "Baseline interpretation: both groups have a quarterly median of zero throughout. "
        "Sparse/intermittent demand remains distinct because calls occur in a minority of tract-quarter observations; "
        "a median trajectory alone cannot show those intermittent calls.",
        ha="center", va="bottom", fontsize=9.6, color="#334155", wrap=True,
    )
    fig.tight_layout(rect=(0, .055, 1, 1))
    fig.savefig(FIGURES / "median_demand_cluster_trajectories.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIGURES / "median_demand_cluster_trajectories.pdf", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
