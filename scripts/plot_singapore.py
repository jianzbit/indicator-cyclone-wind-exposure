"""Visualize mapped inventory and the source coverage limitation."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "data/cache/matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
import numpy as np
import pyarrow.parquet as pq
import rasterio
from rasterio.windows import from_bounds
from shapely.geometry import shape
import shapely

def plot():
    result = json.loads((ROOT / "results/singapore_results.json").read_text())
    reference = json.loads((ROOT / "results/wsf_reference_comparison.json").read_text())
    table = pq.read_table(ROOT / "data/derived/singapore_assignments.parquet", columns=["longitude", "latitude"])
    fig, (ax, bars) = plt.subplots(1, 2, figsize=(13, 6), gridspec_kw={"width_ratios": [1.7, 1]})
    fig.patch.set_facecolor("#f7f6f2")
    ax.set_facecolor("#e5edf0")
    boundary = shapely.union_all([shape(f["geometry"]) for f in json.loads(
        (ROOT / "data/raw/sgp_boundary.geojson").read_text())["features"]])
    for polygon in shapely.get_parts(boundary):
        ax.add_patch(Polygon(np.asarray(polygon.exterior.coords), facecolor="#ffffff", edgecolor="#79858b", lw=0.7))
    with rasterio.open(ROOT / "data/raw/STORM_FIXED_RETURN_PERIODS_constant_100_YR_RP.tif") as dataset:
        w = from_bounds(103.59, 1.17, 104.11, 1.49, dataset.transform)
        for col in range(int(w.col_off), int(w.col_off + w.width) + 2):
            x = dataset.transform.c + col * dataset.transform.a
            ax.axvline(x, color="#9ca5a9", lw=0.6, ls="--", alpha=0.8)
        for row in range(int(w.row_off), int(w.row_off + w.height) + 2):
            y = dataset.transform.f + row * dataset.transform.e
            ax.axhline(y, color="#9ca5a9", lw=0.6, ls="--", alpha=0.8)
    ax.scatter(table["longitude"].to_numpy(), table["latitude"].to_numpy(),
               s=0.06, c="#384a55", alpha=0.5, rasterized=True)
    ax.set(xlim=(103.59, 104.11), ylim=(1.17, 1.49), xlabel="Longitude (°E)", ylabel="Latitude (°N)")
    ax.set_aspect("equal")
    ax.set_title("Singapore mapped building points\nDashed lines: global mosaic's 0.1° grid", loc="left", fontsize=12)
    labels = ["10 years", "100 years", "1000 years"]
    shares = [reference["return_periods"][str(rp)]["observed_wsf_reference"]["percent_of_wsf_builtup"] for rp in [10, 100, 1000]]
    bars.barh(labels, shares, color="#adb9c3", edgecolor="#72818c", label="WSF class 0: Very Low")
    bars.set(xlim=(0, 100), xlabel="Share of WSF built-up area (%)")
    bars.invert_yaxis()
    bars.set_title("Observed WSF country classification", loc="left", fontsize=12)
    bars.spines[["top", "right"]].set_visible(False)
    bars.legend(loc="lower center", bbox_to_anchor=(0.5, -0.25), frameon=False)
    for y in range(3):
        bars.text(50, y, "100% Very Low", ha="center", va="center", color="#253845", weight="bold")
    fig.suptitle("Singapore cyclone pilot: wind coverage and WSF class", x=0.055, ha="left", fontsize=18, weight="bold")
    fig.text(0.055, 0.045, f"{result['mapped_buildings']:,} mapped buildings · Overture 2026-10-21.0 · selected 2016 land boundary\n"
             "WSF reports Very Low for all built-up area. Transferring that class to these buildings is a conditional scenario.\n"
             "Original STORM wind rasters exclude this latitude; numeric wind values remain unavailable. Preprocessing equivalence is unverified.",
             fontsize=9, color="#49575d")
    fig.subplots_adjust(left=0.065, right=0.975, bottom=0.25, top=0.83, wspace=0.32)
    fig.savefig(ROOT / "results/singapore_coverage.png", dpi=170, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    plot()
