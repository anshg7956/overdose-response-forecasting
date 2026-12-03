#!/usr/bin/env python3
"""Render the three EBM contextual-audit matrices as separate paper figures."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "results/reproduced/contextual_cells.csv"
OUT = ROOT / "results/reproduced/figures"
ACS_ORDER = ["Wealthy homeowners", "Young urban core", "Deep structural disadvantage"]
DEMAND_ORDER = ["No observed demand", "Sparse / intermittent demand", "Recurrent lower / declining demand", "Recurrent moderate / increasing demand", "High-volume persistent demand"]
ACS_COLORS = ["#2E7D32", "#F0E442", "#C62828"]
DEMAND_COLORS = ["#2E7D32", "#0072B2", "#F0E442", "#E69F00", "#C62828"]
LOW_SUPPORT = 5.0


def text_color(rgba):
    red, green, blue, _ = rgba
    return "white" if 0.2126 * red + 0.7152 * green + 0.0722 * blue < 0.50 else "#102E4A"


def build_data():
    data = pd.read_csv(INPUT).set_index(["demand_cluster", "acs_cluster"]).reindex(
        pd.MultiIndex.from_product([DEMAND_ORDER, ACS_ORDER], names=["demand_cluster", "acs_cluster"])
    ).reset_index()
    data["realized_top10_rate"] = data.actual_top10_appearances / data.n_tract_months
    data["selection_gap"] = data.EBM_top10_selection_rate - data.realized_top10_rate
    data["ebm_hits"] = data.actual_top10_appearances - data.EBM_actual_top10_misses
    data["persistence_hits"] = data.actual_top10_appearances - data.persistence_actual_top10_misses
    data["ebm_recall"] = 1 - data.EBM_actual_top10_miss_rate
    data["persistence_recall"] = 1 - data.persistence_actual_top10_miss_rate
    data["recall_gain"] = data.ebm_recall - data.persistence_recall
    return data


def get_cell(data, demand, acs):
    return data.loc[(data.demand_cluster == demand) & (data.acs_cluster == acs)].iloc[0]


def setup(title):
    fig, ax = plt.subplots(figsize=(6.25, 7.7))
    fig.subplots_adjust(left=0.34, right=0.97, top=0.86, bottom=0.16)
    ax.set_xlim(-0.08, 3)
    ax.set_ylim(5, -0.08)
    ax.axis("off")
    for col, (label, color) in enumerate(zip(ACS_ORDER, ACS_COLORS)):
        ax.add_patch(Rectangle((col, -0.08), 1, 0.08, facecolor=color, edgecolor="none", clip_on=False))
        display = {
            "Wealthy homeowners": "Wealthy" + chr(10) + "homeowners",
            "Young urban core": "Young urban" + chr(10) + "core",
            "Deep structural disadvantage": "Deep structural" + chr(10) + "disadvantage",
        }[label]
        ax.text(col + 0.5, -0.24, display, ha="center", va="bottom", fontsize=7.8, linespacing=1.0)
    ax.text(1.5, -0.54, "ACS socioeconomic typology", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
    rows = ["No observed demand", "Sparse / intermittent", "Recurrent lower / declining", "Recurrent moderate / increasing", "High-volume persistent"]
    for row, (label, color) in enumerate(zip(rows, DEMAND_COLORS)):
        ax.add_patch(Rectangle((-0.08, row), 0.08, 1, facecolor=color, edgecolor="none", clip_on=False))
        ax.text(-0.16, row + 0.5, label, ha="right", va="center", fontsize=8.2)
    fig.suptitle(title, y=0.955, fontsize=12.5, fontweight="bold", color="#17395C")
    return fig, ax


def finish(fig, ax, cmap, norm, ticks, ticklabels, label, output):
    scalar = plt.cm.ScalarMappable(norm=norm, cmap=cmap)
    scalar.set_array([])
    cbar = fig.colorbar(scalar, ax=ax, orientation="horizontal", fraction=0.055, pad=0.15, aspect=32)
    cbar.set_ticks(ticks)
    cbar.set_ticklabels(ticklabels)
    cbar.ax.tick_params(labelsize=7.2)
    cbar.set_label(label, fontsize=7.8, labelpad=5)
    fig.savefig(output, dpi=450, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Wrote {output}")


def panel_a(data):
    cmap = LinearSegmentedColormap.from_list("delta", ["#2166AC", "#F7F7F7", "#B2182B"], N=256)
    norm = TwoSlopeNorm(vmin=-0.20, vcenter=0, vmax=0.20)
    fig, ax = setup("A. Added point-forecast value")
    for row, demand in enumerate(DEMAND_ORDER):
        for col, acs in enumerate(ACS_ORDER):
            v = get_cell(data, demand, acs)
            rgba = (0.94, 0.94, 0.94, 1) if v.n_tracts == 0 else cmap(norm(v.delta_MAE))
            color = text_color(rgba)
            ax.add_patch(Rectangle((col, row), 1, 1, facecolor=rgba, edgecolor="white", linewidth=2.5))
            if v.n_tracts == 0:
                ax.text(col + 0.5, row + 0.5, "No tracts", ha="center", va="center", fontsize=8.5, color="#566774")
            else:
                ax.text(col + 0.5, row + 0.36, f"ΔMAE: {v.delta_MAE:+.2f}", ha="center", va="center", fontsize=9.3, fontweight="bold", color=color)
                ax.text(col + 0.5, row + 0.59, f"EBM: {v.EBM_MAE:.2f}", ha="center", va="center", fontsize=7.2, color=color)
                ax.text(col + 0.5, row + 0.80, f"Persistence: {v.persistence_MAE:.2f}", ha="center", va="center", fontsize=7.2, color=color)
    finish(fig, ax, cmap, norm, [-0.20, 0, 0.20], ["−0.20", "0", "+0.20"], "ΔMAE: EBM − Persistence (negative = EBM lower error)", OUT / "ebm_2026_panel_a_added_value.png")


def panel_b(data):
    cmap = LinearSegmentedColormap.from_list("gap", ["#E68613", "#F7F7F7", "#7B3294"], N=256)
    norm = TwoSlopeNorm(vmin=-0.15, vcenter=0, vmax=0.15)
    fig, ax = setup("C. Predicted versus realized top-10 frequency")
    for row, demand in enumerate(DEMAND_ORDER):
        for col, acs in enumerate(ACS_ORDER):
            v = get_cell(data, demand, acs)
            rgba = (0.94, 0.94, 0.94, 1) if v.n_tracts == 0 else cmap(norm(v.selection_gap))
            color = text_color(rgba)
            ax.add_patch(Rectangle((col, row), 1, 1, facecolor=rgba, edgecolor="white", linewidth=2.5))
            if v.n_tracts == 0:
                ax.text(col + 0.5, row + 0.5, "No tracts", ha="center", va="center", fontsize=8.5, color="#566774")
            else:
                ax.text(col + 0.5, row + 0.36, f"EBM: {v.EBM_top10_selection_rate * 100:.2f}%", ha="center", va="center", fontsize=8.9, fontweight="bold", color=color)
                ax.text(col + 0.5, row + 0.59, f"Realized: {v.realized_top10_rate * 100:.2f}%", ha="center", va="center", fontsize=7.3, color=color)
                ax.text(col + 0.5, row + 0.80, f"Gap: {v.selection_gap * 100:+.2f} pp", ha="center", va="center", fontsize=7.0, color=color)
    finish(fig, ax, cmap, norm, [-0.15, 0, 0.15], ["−15 pp", "0", "+15 pp"], "Selection gap: EBM top-10 rate − realized top-10 rate", OUT / "ebm_2026_panel_c_top10_frequency.png")


def panel_c(data):
    cmap = LinearSegmentedColormap.from_list("recall", ["#B2182B", "#F7F7F7", "#2166AC"], N=256)
    norm = TwoSlopeNorm(vmin=-0.50, vcenter=0, vmax=0.50)
    fig, ax = setup("B. Coverage of realized top-10 tract-months")
    for row, demand in enumerate(DEMAND_ORDER):
        for col, acs in enumerate(ACS_ORDER):
            v = get_cell(data, demand, acs)
            if v.n_tracts == 0 or v.actual_top10_appearances < LOW_SUPPORT:
                rgba = (0.91, 0.91, 0.91, 1)
            else:
                rgba = cmap(norm(v.recall_gain))
            color = text_color(rgba)
            ax.add_patch(Rectangle((col, row), 1, 1, facecolor=rgba, edgecolor="white", linewidth=2.5))
            if v.n_tracts == 0:
                ax.text(col + 0.5, row + 0.5, "No tracts", ha="center", va="center", fontsize=8.5, color="#566774")
            elif v.actual_top10_appearances == 0:
                ax.text(col + 0.5, row + 0.45, "No realized top-10", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#566774")
                ax.text(col + 0.5, row + 0.63, "appearances", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#566774")
            elif v.actual_top10_appearances < LOW_SUPPORT:
                ax.text(col + 0.5, row + 0.41, "Low support", ha="center", va="center", fontsize=8.6, fontweight="bold", color="#566774")
                ax.text(col + 0.5, row + 0.65, f"Realized top-10: {v.actual_top10_appearances:.1f}", ha="center", va="center", fontsize=7.1, color="#566774")
            else:
                ax.text(col + 0.5, row + 0.17, f"Gain: {v.recall_gain * 100:+.0f} pp", ha="center", va="center", fontsize=9.4, fontweight="bold", color=color)
                ax.text(col + 0.5, row + 0.37, f"EBM: {v.ebm_recall * 100:.0f}% ({v.ebm_hits:.1f}/{v.actual_top10_appearances:.1f})", ha="center", va="center", fontsize=6.8, color=color)
                ax.text(col + 0.5, row + 0.68, f"Persistence: {v.persistence_recall * 100:.0f}% ({v.persistence_hits:.1f}/{v.actual_top10_appearances:.1f})", ha="center", va="center", fontsize=5.0, color=color)
    finish(fig, ax, cmap, norm, [-0.50, 0, 0.50], ["−50 pp", "0", "+50 pp"], "Recall gain: EBM − Persistence coverage; gray = <5 realized top-10 appearances", OUT / "ebm_2026_panel_b_top10_coverage.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    audit = build_data()
    panel_a(audit)
    panel_c(audit)
    panel_b(audit)
