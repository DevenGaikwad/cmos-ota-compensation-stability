"""Render the README label layout from the original architecture drawing."""
import argparse
from pathlib import Path
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure

from scripts.diagrams import draw_architecture


LABEL_POSITIONS = {
    "Sensor command": (0.35, 3.08),
    "X": (4.70, 2.58),
    "OUT": (9.22, 3.02),
}


def draw_readme_architecture(out):
    savefig = Figure.savefig

    def save_with_readme_labels(figure, *args, **kwargs):
        labels = {
            text.get_text(): text
            for axes in figure.axes
            for text in axes.texts
            if text.get_text() in LABEL_POSITIONS
        }
        if labels.keys() != LABEL_POSITIONS.keys():
            raise ValueError("The architecture diagram labels changed.")
        for label, position in LABEL_POSITIONS.items():
            labels[label].set_position(position)
        return savefig(figure, *args, **kwargs)

    with plt.rc_context({"font.size": 9, "axes.titlesize": 10.5, "font.family": "DejaVu Sans"}):
        with patch.object(Figure, "savefig", save_with_readme_labels):
            draw_architecture(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("evidence/figures/architecture.png"))
    args = parser.parse_args()
    draw_readme_architecture(args.out)


if __name__ == "__main__":
    main()
