#!/usr/bin/env python3
"""Regenerate all manuscript figures that depend on CARE-EBM predictions."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from interpret.glassbox import ExplainableBoostingRegressor


ROOT = Path(__file__).resolve().parents[2]
ANALYSIS_ROOT = ROOT / "results/reproduced"
RESULTS = ANALYSIS_ROOT
FIGURES = RESULTS / "figures"



def render_shape_functions(output: Path) -> None:
    from . import forecast as source

    frame = source.build_panel()
    train = frame.loc[frame.year.isin([2023, 2024, 2025])].copy()
    model = ExplainableBoostingRegressor(
        random_state=42,
        interactions=0,
        feature_names=source.LABELS,
    )
    model.fit(train[list(source.FOUR)].to_numpy(), train[source.TARGET].to_numpy())
    if model.interactions != 0 or len(model.term_names_) != 4:
        raise AssertionError("The paper shape figure must contain four additive terms only.")
    explanation = model.explain_global()

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    for index, axis in enumerate(axes.flat):
        data = explanation.data(index)
        names = np.asarray(data["names"])
        scores = np.asarray(data["scores"])
        continuous = len(names) == len(scores) + 1
        x_values = names[:-1] if continuous else names
        density = data.get("density", {})
        density_x = np.asarray(density.get("names", []))
        density_y = np.asarray(density.get("scores", []))

        secondary = axis.twinx()
        secondary.set_yscale("log", nonpositive="clip")
        if len(density_y):
            if continuous:
                widths = np.diff(density_x)
                secondary.bar(
                    density_x[:-1] + widths / 2,
                    density_y + 1,
                    width=widths,
                    color="#7f8c8d",
                    alpha=0.30,
                    align="center",
                )
            else:
                secondary.bar(density_x, density_y + 1, color="#7f8c8d", alpha=0.30)
            secondary.set_ylim(1, 10 ** (np.log10(density_y.max() + 1) * 4))
        secondary.set_yticks([])

        axis.plot(
            x_values,
            scores,
            color="#17395C",
            linewidth=2.25,
            drawstyle="steps-post",
            zorder=3,
        )
        if "lower_bounds" in data and "upper_bounds" in data:
            axis.fill_between(
                x_values,
                data["lower_bounds"],
                data["upper_bounds"],
                color="#4C9ED9",
                alpha=0.30,
                step="post",
                zorder=2,
            )
        axis.axhline(0, color="#B2182B", linestyle="--", linewidth=1)
        axis.set_title(source.LABELS[index], fontweight="bold")
        axis.set_xlabel("Feature value")
        axis.set_ylabel("Contribution to predicted monthly calls")
        axis.grid(alpha=0.25, linestyle="--")
        axis.set_zorder(secondary.get_zorder() + 1)
        axis.patch.set_visible(False)

    fig.suptitle(
        "Four-feature additive CARE-EBM shape functions (2023–2025 development fit)",
        fontsize=16,
        fontweight="bold",
        color="#17395C",
    )
    fig.text(
        0.5,
        0.015,
        "Gray bars: log-scaled feature density (+1); blue bands: bagging-based uncertainty bands (±1 SD).",
        ha="center",
        fontsize=10,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Wrote {output}")


def render_audit_panels(output_directory: Path) -> None:
    from . import audit_figures as panels

    panels.INPUT = RESULTS / "contextual_cells.csv"
    panels.OUT = output_directory
    output_directory.mkdir(parents=True, exist_ok=True)
    data = panels.build_data()
    panels.panel_a(data)
    panels.panel_c(data)
    panels.panel_b(data)


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    render_shape_functions(FIGURES / "figure2_additive_main_effects.png")
    render_audit_panels(FIGURES)


if __name__ == "__main__":
    main()
