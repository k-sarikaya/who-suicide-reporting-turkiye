"""Figure 1: screening and analysis flow, drawn to the journal's figure spec.

Greyscale only, so the figure costs nothing to print and loses nothing in
black and white. Every count is read from the analysis outputs rather than
typed, except the pre-screening counts, which come from the search log
supplied by the clinical team and are recorded in the caption.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import pandas as pd

T = Path("/mnt/user-data/outputs/NewArt1_update/tables")
OUT = Path("/mnt/user-data/outputs/ASR_submission/figures")
OUT.mkdir(parents=True, exist_ok=True)

flow = dict(zip(*pd.read_csv(T / "screening_flow.csv").values.T))
final = json.loads((T / "final_summary.json").read_text())
rel = json.loads((T / "reliability_summary.json").read_text())

assigned = int(flow["assigned_to_coder"])
excluded_coding = int(flow["excluded_not_a_suicide_report"])
coded = int(flow["entered_analysis"])
out_window = final["records_dropped_outside_window"]
analysed = final["records_final"]

MAIN = [
    ("URLs retrieved from five outlet archives\n(1 Jan 2023 – 31 Dec 2025)", "428,801"),
    ("Suicide-related candidate articles", "3,344"),
    ("Articles retrieved in full", "3,298"),
    ("Candidates after pre-screening", "2,990"),
    ("Allocated to coders in six pools", f"{assigned:,}"),
    ("Coded as suicide reports", f"{coded:,}"),
    ("Final analytic sample", f"{analysed:,}"),
]
SIDE = {
    1: "Not suicide-related: 425,457",
    2: "Not retrievable: 46",
    3: "Duplicates 265 · metaphorical use 34 ·\nopinion pieces 9",
    4: "Excluded at pre-screening: 1,727\n(unresolved homicide, metaphorical use,\nno explicit suicide reference)",
    5: f"Excluded by coders as not a suicide\nreport: {excluded_coding} ({100 * excluded_coding / assigned:.1f}%)",
    6: f"Outside protocol window: {out_window}",
}

fig, ax = plt.subplots(figsize=(7.0, 9.2), dpi=300)
ax.set_xlim(0, 10); ax.set_ylim(0, len(MAIN) * 1.55); ax.axis("off")

bw, bh, bx = 4.9, 0.92, 0.35
ys = [len(MAIN) * 1.55 - 0.85 - i * 1.5 for i in range(len(MAIN))]

for i, ((label, n), y) in enumerate(zip(MAIN, ys)):
    ax.add_patch(FancyBboxPatch(
        (bx, y - bh / 2), bw, bh, boxstyle="round,pad=0.06,rounding_size=0.06",
        linewidth=1.1, edgecolor="black",
        facecolor="#e8e8e8" if i in (0, len(MAIN) - 1) else "white"))
    ax.text(bx + bw / 2, y + 0.16, label, ha="center", va="center", fontsize=8.2)
    ax.text(bx + bw / 2, y - 0.26, f"n = {n}", ha="center", va="center",
            fontsize=8.6, fontweight="bold")
    if i:
        ax.add_patch(FancyArrowPatch(
            (bx + bw / 2, ys[i - 1] - bh / 2), (bx + bw / 2, y + bh / 2),
            arrowstyle="-|>", mutation_scale=11, linewidth=1.0, color="black"))

for i, text in SIDE.items():
    y = (ys[i - 1] + ys[i]) / 2
    ax.add_patch(FancyArrowPatch(
        (bx + bw / 2, y), (bx + bw + 0.35, y),
        arrowstyle="-|>", mutation_scale=9, linewidth=0.9, color="#444444"))
    ax.add_patch(FancyBboxPatch(
        (bx + bw + 0.4, y - 0.42), 4.15, 0.84,
        boxstyle="round,pad=0.05,rounding_size=0.05",
        linewidth=0.8, edgecolor="#777777", facecolor="#f7f7f7"))
    ax.text(bx + bw + 0.5, y, text, ha="left", va="center", fontsize=7.1,
            color="#222222")

ax.text(bx + bw / 2, ys[-1] - 1.0,
        f"Validation subsample: {rel['sample_drawn']} articles blind-coded by an "
        f"independent psychiatrist;\n{rel['excluded_by_independent_coder']} judged not codable, "
        f"{final['validation_subsample_in_window']} within the analysis window",
        ha="center", va="center", fontsize=7.4, style="italic")

fig.tight_layout()
for ext, kw in (("tif", {"pil_kwargs": {"compression": "tiff_lzw"}}),
                ("png", {}), ("pdf", {})):
    fig.savefig(OUT / f"Figure1_screening_flow.{ext}", dpi=300,
                bbox_inches="tight", facecolor="white", **kw)
print("written:", sorted(p.name for p in OUT.iterdir()))
