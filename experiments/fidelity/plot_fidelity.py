"""Generate publication figures from aggregate fidelity metrics."""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import polars as pl
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

DATASETS = {
    "eicu-crd": "eICU-CRD",
    "mimic-iv": "MIMIC-IV",
    "hirid": "HiRID",
    "aumc": "AUMC",
}

METRICS = {
    "value_disagreement_pct": "Value disagreement (%)",
    "presence_disagreement_pct": "Presence disagreement (%)",
    "mrd_pct": "Mean relative difference (%)",
}

def plot_heatmap(df, metric, output):
    concepts = sorted(df["concept"].unique().to_list())

    values = np.array(
        [
            [
                df.filter((pl.col("dataset") == dataset) & (pl.col("concept") == concept))[metric].item()
                for dataset in DATASETS
            ]
            for concept in concepts
        ],
        dtype=float,
    )

    colors = [
        "#e8f4ea",
        "#93c9a4",
        "#fee5a2",
        "#f5ae68",
        "#dd6954",
        "#922c40",
    ]

    boundaries = [0, 1e-12, 1, 5, 20, 50, np.inf]

    cmap = ListedColormap(colors)
    cmap.set_bad("#cccccc")
    norm = BoundaryNorm(boundaries, cmap.N)

    fig, ax = plt.subplots(figsize=(6.5, 14))

    ax.imshow(
        np.ma.masked_invalid(values),
        cmap=cmap,
        norm=norm,
        aspect="auto",
        interpolation="nearest",
    )

    ax.set_xticks(
        range(len(DATASETS)),
        list(DATASETS.values()),
    )
    ax.set_yticks(range(len(concepts)), concepts)

    ax.tick_params(
        top=True,
        bottom=False,
        labeltop=True,
        labelbottom=False,
        length=0,
    )

    for i in range(len(concepts)):
        for j in range(len(DATASETS)):
            value = values[i, j]

            if not np.isfinite(value):
                label = "NA"
            elif value == 0:
                label = "0"
            elif value < 0.01:
                label = "<0.01"
            else:
                label = f"{value:.2f}"

            ax.text(
                j,
                i,
                label,
                ha="center",
                va="center",
                fontsize=7,
                color=("white" if np.isfinite(value) and value >= 50 else "#222222"),
            )

    ax.set_title(METRICS[metric], pad=20)

    labels = [
        "Near zero",
        "<1%",
        "1–<5%",
        "5–<20%",
        "20–<50%",
        "≥50%",
        "Undefined",
    ]

    handles = [Patch(facecolor=color, label=label) for color, label in zip(colors + ["#cccccc"], labels)]

    ax.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.02),
        ncol=3,
        frameon=False,
        fontsize=8,
    )

    fig.tight_layout()

    for suffix in ("pdf", "png"):
        fig.savefig(
            output / f"{metric}.{suffix}",
            dpi=300,
            bbox_inches="tight",
        )

    plt.close(fig)


def generate_plots(report, output):
    """Generate heatmaps from an existing concept report."""
    df = pl.read_csv(report)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)

    for metric in METRICS:
        plot_heatmap(df, metric, output)


def main():
    parser = argparse.ArgumentParser(
        description="Visualise aggregate fidelity metrics"
    )
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    generate_plots(args.report, args.output)

    print(f"Figures: {args.output}")


if __name__ == "__main__":
    main()
