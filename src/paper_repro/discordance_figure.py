#!/usr/bin/env python3
"""Plot a tract-level overlap matrix for ACS K=3 and demand-signature K=5 labels."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results/reproduced/figures"
ACS = ROOT / "results/reproduced/acs_typology/acs_7var_k3_bootstrap_membership_probabilities.csv"
DEMAND = ROOT / "results/reproduced/demand_typology/reference_cluster_assignments.csv"

ACS_ORDER = [
    "Wealthy homeowners",
    "Young urban core",
    "Deep structural disadvantage",
]
DEMAND_ORDER = [
    "No observed demand",
    "Sparse / intermittent demand",
    "Recurrent lower / declining demand",
    "Recurrent moderate / increasing demand",
    "High-volume persistent demand",
]
ACS_COLORS = {
    "Wealthy homeowners": "#2E7D32",
    "Young urban core": "#F0E442",
    "Deep structural disadvantage": "#C62828",
}
DEMAND_COLORS = {
    "No observed demand": "#2E7D32",
    "Sparse / intermittent demand": "#0072B2",
    "Recurrent lower / declining demand": "#F0E442",
    "Recurrent moderate / increasing demand": "#E69F00",
    "High-volume persistent demand": "#C62828",
}
DISPLAY_ACS = {
    "Wealthy homeowners": "Wealthy\nhomeowners",
    "Young urban core": "Young urban\ncore",
    "Deep structural disadvantage": "Deep structural\ndisadvantage",
}
DISPLAY_DEMAND = {
    "No observed demand": "No observed demand",
    "Sparse / intermittent demand": "Sparse / intermittent",
    "Recurrent lower / declining demand": "Recurrent lower / declining",
    "Recurrent moderate / increasing demand": "Recurrent moderate / recent-higher",
    "High-volume persistent demand": "High-volume persistent",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    acs = pd.read_csv(ACS, dtype={"GEOID": str})[["GEOID", "reference_cluster_label"]]
    demand = pd.read_csv(DEMAND, dtype={"GEOID": str})[["GEOID", "cluster_label"]]
    merged = demand.merge(acs, on="GEOID", how="inner", validate="one_to_one")
    if len(acs) != 259 or len(demand) != 259 or len(merged) != 259:
        raise ValueError("Expected exactly 259 one-to-one matched operational tracts.")
    if set(merged["reference_cluster_label"]) != set(ACS_ORDER):
        raise ValueError("Unexpected ACS labels.")
    if set(merged["cluster_label"]) != set(DEMAND_ORDER):
        raise ValueError("Unexpected demand labels.")

    counts = pd.crosstab(merged["cluster_label"], merged["reference_cluster_label"])
    counts = counts.reindex(index=DEMAND_ORDER, columns=ACS_ORDER, fill_value=0)
    row_percent = counts.div(counts.sum(axis=1), axis=0) * 100
    column_percent = counts.div(counts.sum(axis=0), axis=1) * 100
    expected = np.outer(counts.sum(axis=1), counts.sum(axis=0)) / counts.to_numpy().sum()
    enrichment = counts / expected
    counts.to_csv(OUT / "acs_k3_by_demand_k5_overlap_counts.csv")
    row_percent.to_csv(OUT / "acs_k3_by_demand_k5_overlap_row_percent.csv")
    column_percent.to_csv(OUT / "acs_k3_by_demand_k5_overlap_column_percent.csv")
    enrichment.to_csv(OUT / "acs_k3_by_demand_k5_overlap_enrichment.csv")

    cmap = LinearSegmentedColormap.from_list(
        "enrichment", ["#0B3C70", "#1F78B4", "#9CC5E3", "#F7F7F7", "#E7A3A3", "#B2182B"]
    )
    norm = TwoSlopeNorm(vmin=0, vcenter=1, vmax=max(2.5, float(enrichment.to_numpy().max())))
    fig, ax = plt.subplots(figsize=(10.8, 7.3))
    image = ax.imshow(enrichment.to_numpy(), cmap=cmap, norm=norm, aspect="auto")

    for row in range(counts.shape[0]):
        for column in range(counts.shape[1]):
            ratio = enrichment.iloc[row, column]
            n = int(counts.iloc[row, column])
            expected_n = expected[row, column]
            red, green, blue, _ = cmap(norm(ratio))
            text_color = "white" if (0.2126 * red + 0.7152 * green + 0.0722 * blue) < .52 else "#102A43"
            ax.text(column, row - .20, f"{ratio:.2f}×", ha="center", va="center", fontsize=15, fontweight="bold", color=text_color)
            ax.text(column, row + .02, "Observed / expected overlap", ha="center", va="center", fontsize=7.4, color=text_color)
            ax.text(column, row + .22, f"Observed overlapping tracts: {n}", ha="center", va="center", fontsize=8.0, fontweight="bold", color=text_color)
            ax.text(column, row + .38, f"Expected overlapping tracts: {expected_n:.1f}", ha="center", va="center", fontsize=7.3, color=text_color)

    ax.set_xticks(np.arange(len(ACS_ORDER)), [f"{DISPLAY_ACS[label]}\n(n={counts[label].sum()})" for label in ACS_ORDER], fontsize=10.5)
    ax.set_yticks(np.arange(len(DEMAND_ORDER)), [f"{DISPLAY_DEMAND[label]}\n(n={counts.loc[label].sum()})" for label in DEMAND_ORDER], fontsize=10.5)
    ax.tick_params(top=True, bottom=False, labeltop=True, labelbottom=False, length=0, pad=14)
    ax.set_xlabel("ACS socioeconomic typology", labelpad=9, fontsize=11.5, fontweight="bold")
    ax.xaxis.set_label_position("top")
    ax.set_ylabel("Recorded Fire demand signature", fontsize=11.5, fontweight="bold", labelpad=24)

    ax.set_xticks(np.arange(-.5, len(ACS_ORDER), 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(DEMAND_ORDER), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=2.3)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)

    for column, label in enumerate(ACS_ORDER):
        ax.add_patch(Rectangle((column - .5, -0.57), 1, .07, transform=ax.transData,
                               facecolor=ACS_COLORS[label], edgecolor="none", clip_on=False))
    for row, label in enumerate(DEMAND_ORDER):
        ax.add_patch(Rectangle((-.58, row - .5), .07, 1, transform=ax.transData,
                               facecolor=DEMAND_COLORS[label], edgecolor="none", clip_on=False))

    colorbar = fig.colorbar(image, ax=ax, orientation="horizontal", fraction=.055, pad=.12, aspect=35)
    colorbar.set_label("Observed / expected overlap (1× = overlap expected from cluster sizes)", fontsize=10)
    colorbar.set_ticks([0, .5, 1, 1.5, 2, 2.5])
    colorbar.set_ticklabels(["0×", "0.5×", "1×", "1.5×", "2×", "2.5×"])
    # Omit the figure title/subtitle so this version can sit beneath a
    # manuscript caption; retain the dimension headers for readability.
    fig.subplots_adjust(left=.31, right=.96, top=.86, bottom=.15)
    png = OUT / "acs_k3_by_demand_k5_discordance_matrix.png"
    pdf = OUT / "acs_k3_by_demand_k5_discordance_matrix.pdf"
    fig.savefig(png, dpi=400, bbox_inches="tight", facecolor="white", pad_inches=.10)
    fig.savefig(pdf, bbox_inches="tight", facecolor="white", pad_inches=.10)
    plt.close(fig)
    print(counts.to_string())
    print(png)


if __name__ == "__main__":
    main()
