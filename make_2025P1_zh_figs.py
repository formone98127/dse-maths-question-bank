# -*- coding: utf-8 -*-
"""2025 DSE Maths Core Paper 1 (ZH) — Vector Redraw (SVG + 200dpi PNG).

Usage:
    python make_2025P1_zh_figs.py

Outputs clean unwatermarked base vector figures to 2025P1_zh_figs_svg/:
    - 2025P1_zh_Q08.svg / .png   (bowtie triangles △SUW & △TVW)
    - 2025P1_zh_Q12.svg / .png   (horizontal box-and-whisker diagram)

Geometry / data basis (measured on 2467x3492 ~300dpi PDF renders):
  Q08 (p06.png):
    Bowtie triangles △SUW and △TVW with ST meeting UV at W, W midpoint of ST,
    and SU // VT. Measured PDF orientations: ST at 42.1°, UV at 149.7°,
    SU/VT parallel (~68.7°), |SW|≈|TW|≈2.21·|UW|≈2.21·|VW|.
    Constructed with exact congruence △SUW ≅ △TVW and exact parallelism SU // VT.
    No parallel arrows, no tick marks, no point X, no caption.
  Q12 (p10.png):
    Horizontal box-and-whisker plot for values 46, 54, 61, 64, 67 drawn to exact
    proportional scale (widths 8, 7, 3, 3; matching PDF measured 8.00, 6.96, 3.01, 3.09).
    Vertical dotted drop lines to a plain horizontal baseline (no arrowhead, no ticks).
    Axis label '體重 (kg)' to the right of the baseline. No caption.

Note on watermarking:
  Outputs clean unwatermarked base assets for side-by-side visual verification.
  Apply add_dse_hub_watermark.py separately afterwards.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "2025P1_zh_figs_svg"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LW = 1.25
ZH_FONT = "Microsoft JhengHei"


def save_fig(fig, stem, pad=0.06):
    svg_path = OUT_DIR / f"{stem}.svg"
    png_path = OUT_DIR / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.name} + {png_path.name}")


def draw_q08():
    """Q08 — Bowtie triangles △SUW & △TVW (no parallel/tick marks, no X, no caption)."""
    ang_ST = np.radians(42.1)
    ang_UV = np.radians(149.7)
    r_ST = 1.000
    r_UV = 0.453  # measured ratio (|UW|+|VW|)/(|SW|+|TW|) = 552.6 / 1219.8

    W = np.array([0.0, 0.0])
    S = np.array([r_ST * np.cos(ang_ST), r_ST * np.sin(ang_ST)])
    T = -S
    V = np.array([r_UV * np.cos(ang_UV), r_UV * np.sin(ang_UV)])
    U = -V

    fig, ax = plt.subplots(figsize=(4.6, 4.0))
    ax.set_aspect("equal")
    ax.axis("off")

    for p1, p2 in ((S, T), (U, V), (S, U), (V, T)):
        ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color="black", lw=LW,
            solid_capstyle="round", solid_joinstyle="round",
        )

    fs = 13.0
    ax.text(S[0] + 0.018, S[1] + 0.018, "$S$", fontsize=fs, ha="left", va="bottom")
    ax.text(T[0] - 0.018, T[1] - 0.020, "$T$", fontsize=fs, ha="right", va="top")
    ax.text(V[0] + 0.005, V[1] + 0.032, "$V$", fontsize=fs, ha="center", va="bottom")
    ax.text(U[0] + 0.005, U[1] - 0.036, "$U$", fontsize=fs, ha="center", va="top")
    ax.text(W[0] - 0.020, W[1] + 0.042, "$W$", fontsize=fs, ha="right", va="bottom")

    # Generous bottom-right margin so watermark sits cleanly below/right of U and T
    ax.set_xlim(-0.92, 1.12)
    ax.set_ylim(-0.92, 0.85)
    save_fig(fig, "2025P1_zh_Q08")


def draw_q12():
    """Q12 — Horizontal box-and-whisker diagram (exact scale 46, 54, 61, 64, 67)."""
    vals = [46, 54, 61, 64, 67]
    # Exact scale: widths 8, 7, 3, 3
    xs = [float(v - vals[0]) for v in vals]  # [0, 8, 15, 18, 21]

    fig, ax = plt.subplots(figsize=(7.2, 1.85))
    ax.set_aspect("auto")
    ax.axis("off")

    y_axis = 0.0
    y_mid = 0.45
    bh = 0.21

    # Plain horizontal baseline (no arrowhead, no tick marks)
    ax.plot([-1.6, 22.7], [y_axis, y_axis], color="black", lw=1.0, solid_capstyle="butt")

    # Whiskers
    ax.plot([xs[0], xs[1]], [y_mid, y_mid], color="black", lw=1.35)
    ax.plot([xs[3], xs[4]], [y_mid, y_mid], color="black", lw=1.35)

    # Box and median line
    ax.add_patch(Rectangle(
        (xs[1], y_mid - bh), xs[3] - xs[1], 2 * bh,
        fill=False, edgecolor="black", linewidth=1.35, joinstyle="miter",
    ))
    ax.plot([xs[2], xs[2]], [y_mid - bh, y_mid + bh], color="black", lw=1.35)

    # Vertical dotted drop lines to horizontal baseline
    drop_tops = [y_mid, y_mid - bh, y_mid - bh, y_mid - bh, y_mid]
    for xv, yt, val in zip(xs, drop_tops, vals):
        ax.plot([xv, xv], [y_axis, yt], color="black", lw=0.9, ls=":", dashes=(1.3, 1.8))
        ax.text(xv, y_axis - 0.09, f"{val}", fontsize=12.5, ha="center", va="top")

    # Axis label '體重 (kg)' to the right of baseline
    ax.text(23.15, y_axis, "體重 (kg)", fontsize=12.5, ha="left", va="center", fontfamily=ZH_FONT)

    # Extra bottom-right padding keeps watermark well clear of '67' and '體重 (kg)'
    ax.set_xlim(-2.1, 29.0)
    ax.set_ylim(-0.48, 0.80)
    save_fig(fig, "2025P1_zh_Q12")


def main():
    draw_q08()
    draw_q12()


if __name__ == "__main__":
    main()
