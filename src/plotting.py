"""A small, consistent chart style so every figure in the report matches.

Matplotlib's defaults are fine for exploration but look busy in a report, so
this module sets a lighter style once and gives every module the same colours
and the same save routine.
"""

from __future__ import annotations

import matplotlib

# Use a non-interactive backend: the scripts only ever save PNGs, they never
# open a window, and this keeps them runnable on a server or in CI.
matplotlib.use("Agg")

import matplotlib.pyplot as plt

from src import config

# A calm, colour-blind friendly palette. Named entries are used where a colour
# carries meaning (for example the two trial groups); SEQUENCE is for general use.
PALETTE = {
    "primary": "#2f5d8a",
    "accent": "#e0794f",
    "positive": "#3f8f6b",
    "negative": "#b5495b",
    "neutral": "#8a8d91",
    "muted": "#c9d3df",
}
SEQUENCE = ["#2f5d8a", "#e0794f", "#3f8f6b", "#9c6cae", "#c7a14a", "#b5495b"]


def set_style() -> None:
    """Apply the project chart style. Call once before plotting."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "savefig.dpi": 130,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 11,
            "axes.edgecolor": "#4a4a4a",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "axes.axisbelow": True,
            "grid.color": "#e6e6e6",
            "grid.linewidth": 0.8,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "legend.frameon": False,
            "xtick.color": "#4a4a4a",
            "ytick.color": "#4a4a4a",
        }
    )


def save(fig, filename: str) -> None:
    """Tidy the layout, write the figure into reports/figures, then close it."""
    config.ensure_dirs()
    fig.tight_layout()
    fig.savefig(config.FIGURES_DIR / filename, bbox_inches="tight")
    plt.close(fig)
