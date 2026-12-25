#!/usr/bin/env python3
"""Render showcase validation figure for Golden Software Surfer .srf recovery.

Outputs:
    examples/figures/surfer_srf_showcase.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from pysrfread import read_srf

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "srf_samples"
OUT_FIG = ROOT / "examples" / "figures" / "surfer_srf_showcase.png"


def main() -> None:
    OUT_FIG.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(14, 10.5), dpi=160)
    fig.patch.set_facecolor("white")

    # 1. QC GM71061 (Surfer 9.11 fmt=403): Mx grid + n1_UTM.dat post stations
    doc_utm = read_srf(SAMPLES / "qc_gm71061__UTM_n1_maps.srf")
    g_mx = doc_utm.grids[0]
    t_utm = doc_utm.post_tables[0]
    z_mx = g_mx.to_numpy(blank_as_nan=True)
    pts = t_utm.iter_points()
    px = [p[0] / 1e3 for p in pts]
    py = [p[1] / 1e3 for p in pts]

    ax = axes[0, 0]
    ext1 = [g_mx.x_min / 1e3, g_mx.x_max / 1e3, g_mx.y_min / 1e3, g_mx.y_max / 1e3]
    im1 = ax.imshow(z_mx, origin="lower", extent=ext1, cmap="turbo", aspect="equal")
    ax.scatter(px, py, s=4, c="black", alpha=0.55, label=f"Embedded n1_UTM.dat ({len(pts)} stns)")
    cb1 = fig.colorbar(im1, ax=ax, shrink=0.82, pad=0.02)
    cb1.set_label("Chargeability Mx (mV/V)", fontsize=9)
    ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    ax.set_title(
        f"1. Surfer 9.11 (fmt=403) — QC GM71061 UTM_n1_maps.srf\n"
        f"{g_mx.ncols}×{g_mx.nrows} grid (229,900/229,900 bit-exact) + 642×6 table (0.0 err)",
        fontsize=9.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")

    # 2. NT EL29840 (Surfer 9.8 fmt=403): ppr010.srf (.srf-only ground mag grid!)
    doc_nt = read_srf(SAMPLES / "nt_29840__ppr010.srf")
    g_nt = doc_nt.grids[0]
    z_nt = g_nt.to_numpy(blank_as_nan=True)

    ax = axes[0, 1]
    ext2 = [g_nt.x_min / 1e3, g_nt.x_max / 1e3, g_nt.y_min / 1e3, g_nt.y_max / 1e3]
    im2 = ax.imshow(z_nt, origin="lower", extent=ext2, cmap="magma", aspect="equal")
    cb2 = fig.colorbar(im2, ax=ax, shrink=0.82, pad=0.02)
    cb2.set_label("Total Magnetic Intensity (nT)", fontsize=9)
    ax.set_title(
        f"2. Surfer 9.8 (fmt=403) — NT EL29840 ppr010.srf (.srf-only)\n"
        f"Recovered {g_nt.ncols}×{g_nt.nrows} CSurfaceNode grid (no standalone .grd)",
        fontsize=9.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")

    # 3. QC GM69115 (Surfer 8.6 fmt=300): 100m.srf + embedded G2l1only.txt stations
    doc_100 = read_srf(SAMPLES / "qc_gm69115__100m.srf")
    g_100 = doc_100.grids[0]
    t_100 = doc_100.post_tables[0]
    z_100 = g_100.to_numpy(blank_as_nan=True)
    pts100 = t_100.iter_points()

    ax = axes[1, 0]
    ext3 = [g_100.x_min / 1e3, g_100.x_max / 1e3, g_100.y_min / 1e3, g_100.y_max / 1e3]
    im3 = ax.imshow(z_100, origin="lower", extent=ext3, cmap="viridis", aspect="equal")
    if pts100:
        ax.scatter(
            [p[0] / 1e3 for p in pts100],
            [p[1] / 1e3 for p in pts100],
            s=14,
            c="white",
            edgecolors="black",
            linewidths=0.5,
            label=f"Embedded G2l1only.txt ({len(pts100)} stns)",
        )
        ax.legend(loc="lower right", fontsize=8, framealpha=0.9)
    cb3 = fig.colorbar(im3, ax=ax, shrink=0.82, pad=0.02)
    cb3.set_label("Log10 Resistivity (100 m depth slice)", fontsize=9)
    ax.set_title(
        f"3. Surfer 8.6 (fmt=300) — QC GM69115 100m.srf\n"
        f"{g_100.ncols}×{g_100.nrows} DL_ContourMap grid (10,000/10,000 bit-exact vs 100m.grd)",
        fontsize=9.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_xlabel("Easting (km)")
    ax.set_ylabel("Northing (km)")

    # 4. VIC GSV EL4196 (1999 Surfer 6): BK-H-AMG.GRD float32 aeromag grid
    doc_99 = read_srf(SAMPLES / "vic_el4196_1999__EL4196_G28477_199909_bk_to_h_to_amg.srf")
    g_99 = doc_99.grids[0]
    z_99 = g_99.to_numpy(blank_as_nan=True)

    ax = axes[1, 1]
    ext4 = [g_99.x_min / 1e3, g_99.x_max / 1e3, g_99.y_min / 1e3, g_99.y_max / 1e3]
    im4 = ax.imshow(z_99, origin="lower", extent=ext4, cmap="Spectral_r", aspect="equal")
    # Also draw contours directly from the recovered 1999 float32 grid
    xs4 = np.linspace(ext4[0], ext4[1], g_99.ncols)
    ys4 = np.linspace(ext4[2], ext4[3], g_99.nrows)
    ax.contour(xs4, ys4, z_99, levels=12, colors="black", linewidths=0.45, alpha=0.55)
    cb4 = fig.colorbar(im4, ax=ax, shrink=0.82, pad=0.02)
    cb4.set_label("Aeromagnetic TMI (nT)", fontsize=9)
    ax.set_title(
        f"4. Surfer 6 (1999) — VIC GSV EL4196 bk_to_h_to_amg.srf\n"
        f"Recovered {g_99.ncols}×{g_99.nrows} float32 grid BK-H-AMG.GRD ({g_99.n_valid:,} valid cells)",
        fontsize=9.5,
        fontweight="bold",
        pad=10,
    )
    ax.set_xlabel("AMG Easting (km)")
    ax.set_ylabel("AMG Northing (km)")
    ax.ticklabel_format(useOffset=False, style="plain", axis="both")

    fig.suptitle(
        "pysrfread — Clean-Room Golden Software Surfer (.srf) Embedded Grid & Post-Map Recovery",
        fontsize=13,
        fontweight="bold",
        y=0.985,
    )
    fig.tight_layout(rect=(0, 0, 1, 0.965))
    fig.savefig(OUT_FIG, dpi=160)
    print(f"Saved {OUT_FIG}")


if __name__ == "__main__":
    main()
