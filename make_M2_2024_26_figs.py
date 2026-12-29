# -*- coding: utf-8 -*-
"""2024 & 2026 DSE Maths M2 — 3 genuine vector figures (SVG + 200dpi PNG).

Usage:
    python make_M2_2024_26_figs.py

Outputs clean unwatermarked base vector figures to:
    M2_figs_svg/2024/M2_2024_zh_Q09.{svg,png}
    M2_figs_svg/2024/M2_2024_en_Q09.{svg,png}
    M2_figs_svg/2026/M2_2026_en_Q09.{svg,png}

Geometry / curve basis (verified against 2480x3508 PDF renders & legacy 2024_Q9.png):
  2024 M2 Q09 (ZH p12 & EN legacy 2024_Q9.png share identical geometry & labels):
    Perpendicular rays ON (up, open chevron) & OE (right, open chevron) from O.
    Exact physical setup at t = 3 s (speeds 4 m/s & 1 m/s, OC = 10 m):
      O = (0, 0), C = (0, 10), B = (3, 0), A = (12, 0)  [exact OB : OA = 1 : 4].
    Scaled by 1/10 -> C = (0, 1.00), B = (0.30, 0), A = (1.20, 0).
    Measured PDF ratios (ZH p12 / EN legacy):
      OE/ON = 1.540 / 1.518, OC/ON = 0.745 / 0.762 -> L_ON = 1.33, L_OE = 2.04.
      OB/OC = 0.311 / 0.287 (model 0.300), OA/OC = 1.266 / 1.211 (model 1.200).
      angle OCB = 16.7 deg, angle OCA = 50.2 deg, theta = 33.5 deg (EN measured 34.4 deg).
    Dashed segments CB & CA, solid angle arc theta at C, upright roman N & E,
    math italic O, A, B, C, theta. No caption, no right-angle mark, no distances.

  2026 M2 Q09 (EN p18):
    Exact curve C: y = x * exp(-x), passing through O(0, 0) from Q3 slightly below x-axis,
    maximum at (1, e^-1 ≈ 0.3679), decaying asymptotically toward positive x-axis.
    PDF least-squares fit (1775 inliers): sx = 170.21 px/unit, sy = 1341.89 px/unit
      -> aspect sy / sx = 7.884.
    Curve domain matching PDF: x in [-0.048, 4.93].
    Axis extents matching PDF: x in [-1.07, 5.47], y in [-0.056, 0.504].
    Open-chevron arrowheads, math italic x, y, O, C. No grid, ticks, dashed lines,
    coordinates, or caption.

Apply add_dse_hub_watermark.py separately AFTER visual comparison verification.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_2024 = SCRIPT_DIR / "M2_figs_svg" / "2024"
OUT_2026 = SCRIPT_DIR / "M2_figs_svg" / "2026"
OUT_2024.mkdir(parents=True, exist_ok=True)
OUT_2026.mkdir(parents=True, exist_ok=True)

LW = 1.25
LW_THIN = 1.0
EN_FONT = ["Times New Roman", "DejaVu Serif"]


def new_fig(figsize, aspect="equal"):
    fig, ax = plt.subplots(figsize=figsize)
    if aspect is not None:
        ax.set_aspect(aspect)
    ax.axis("off")
    return fig, ax


def save_fig(fig, out_dir, stem, pad=0.06):
    svg_path = out_dir / f"{stem}.svg"
    png_path = out_dir / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.relative_to(SCRIPT_DIR)} + {png_path.name}")


def open_chevron(ax, tip, direction, length=0.10, half_angle_deg=25, lw=LW):
    """Draw an open V-shaped chevron arrowhead pointing along `direction` with apex at `tip`."""
    tip = np.asarray(tip, dtype=float)
    u = np.asarray(direction, dtype=float)
    u = u / np.linalg.norm(u)
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    back = -u * length
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    p1 = tip + v1
    p2 = tip + v2
    ax.plot(
        [p1[0], tip[0], p2[0]], [p1[1], tip[1], p2[1]],
        color="black", lw=lw, solid_capstyle="round", solid_joinstyle="miter", zorder=6,
    )


def open_chevron_display(ax, tip, direction_disp, length_pt=7.5, half_angle_deg=25, lw=LW):
    """Draw an open chevron with symmetric screen-space geometry (for anisotropic axes)."""
    tip_disp = ax.transData.transform(tip)
    u = np.asarray(direction_disp, dtype=float)
    u = u / np.linalg.norm(u)
    length_px = length_pt * ax.figure.dpi / 72.0
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    back = -u * length_px
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    p1_data = ax.transData.inverted().transform(tip_disp + v1)
    p2_data = ax.transData.inverted().transform(tip_disp + v2)
    ax.plot(
        [p1_data[0], tip[0], p2_data[0]],
        [p1_data[1], tip[1], p2_data[1]],
        color="black", lw=lw, solid_capstyle="round", solid_joinstyle="miter", zorder=6,
    )


def draw_dashed_line(ax, p1, p2, n_dashes=16, gap_ratio=0.60, lw=LW, zorder=3):
    """Draw evenly spaced crisp vector dashes starting and ending flush at p1, p2."""
    p1 = np.asarray(p1, dtype=float)
    p2 = np.asarray(p2, dtype=float)
    vec = p2 - p1
    L = np.linalg.norm(vec)
    u = vec / L
    unit = L / (n_dashes + (n_dashes - 1) * gap_ratio)
    pos = 0.0
    for _ in range(n_dashes):
        a = p1 + pos * u
        b = p1 + min(L, pos + unit) * u
        ax.plot([a[0], b[0]], [a[1], b[1]], color="black", lw=lw, solid_capstyle="butt", zorder=zorder)
        pos += unit * (1.0 + gap_ratio)


# ---------------------------------------------------------------------------
# 2024 M2 Q09 — Shared vector diagram for ZH and EN (identical labels)
# ---------------------------------------------------------------------------
def draw_2024_q09(lang):
    O = np.array([0.0, 0.0])
    C = np.array([0.0, 1.00])
    B = np.array([0.30, 0.0])   # exact t = 3 s, OC = 10 m, v_B = 1 m/s
    A = np.array([1.20, 0.0])   # exact t = 3 s, OC = 10 m, v_A = 4 m/s (OB : OA = 1 : 4)
    L_ON = 1.33                 # matches PDF OC/ON ≈ 0.752
    L_OE = 2.04                 # matches PDF OE/ON ≈ 1.534

    fig, ax = new_fig((5.2, 3.65), aspect="equal")

    # Perpendicular solid rays ON and OE with open chevrons
    ax.plot([0.0, 0.0], [0.0, L_ON], color="black", lw=LW, solid_capstyle="round", zorder=4)
    ax.plot([0.0, L_OE], [0.0, 0.0], color="black", lw=LW, solid_capstyle="round", zorder=4)
    open_chevron(ax, [0.0, L_ON], [0.0, 1.0], length=0.072, half_angle_deg=26, lw=LW)
    open_chevron(ax, [L_OE, 0.0], [1.0, 0.0], length=0.072, half_angle_deg=26, lw=LW)

    # Dashed segments CB and CA (proportional dash counts for equal visual dash length)
    len_cb = np.linalg.norm(B - C)
    len_ca = np.linalg.norm(A - C)
    n_cb = 20
    n_ca = max(n_cb, int(round(n_cb * len_ca / len_cb)))
    draw_dashed_line(ax, C, B, n_dashes=n_cb, gap_ratio=0.58, lw=1.15, zorder=3)
    draw_dashed_line(ax, C, A, n_dashes=n_ca, gap_ratio=0.58, lw=1.15, zorder=3)

    # Angle arc theta at C between CB and CA
    a_cb = np.degrees(np.arctan2(B[1] - C[1], B[0] - C[0])) % 360
    a_ca = np.degrees(np.arctan2(A[1] - C[1], A[0] - C[0])) % 360
    r_arc = 0.25
    ax.add_patch(
        Arc(C, 2 * r_arc, 2 * r_arc, angle=0, theta1=a_cb, theta2=a_ca,
            lw=LW_THIN, color="black", zorder=5)
    )

    # Labels: upright roman N, E; STIX math italic O, A, B, C, theta
    fs = 13.0
    ax.text(0.0, L_ON + 0.032, "N", fontsize=12.0, ha="center", va="bottom", fontfamily=EN_FONT)
    ax.text(L_OE + 0.045, 0.0, "E", fontsize=12.0, ha="left", va="center", fontfamily=EN_FONT)
    ax.text(-0.025, -0.022, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(-0.032, C[1], "$C$", fontsize=fs, ha="right", va="center")
    ax.text(B[0], -0.048, "$B$", fontsize=fs, ha="center", va="top")
    ax.text(A[0], -0.048, "$A$", fontsize=fs, ha="center", va="top")

    # theta placed just outside the arc along the angle bisector
    mid_ang = np.radians(0.5 * (a_cb + a_ca))
    p_th = C + (r_arc + 0.095) * np.array([np.cos(mid_ang), np.sin(mid_ang)])
    ax.text(p_th[0], p_th[1], "$\\theta$", fontsize=12.5, ha="center", va="center")

    # Comfortable bottom-right whitespace for watermark (no overlap with E, A, or ray)
    ax.set_xlim(-0.18, 2.26)
    ax.set_ylim(-0.26, 1.50)
    save_fig(fig, OUT_2024, f"M2_2024_{lang}_Q09")


# ---------------------------------------------------------------------------
# 2026 M2 Q09 — Curve C: y = x e^(-x)
# ---------------------------------------------------------------------------
def draw_2026_q09():
    # Exact PDF-fitted anisotropic scale: sx = 170.21 px/unit, sy = 1341.89 px/unit
    aspect = 1341.89 / 170.21  # = 7.8837

    fig, ax = new_fig((5.35, 3.85), aspect=aspect)

    # Exact curve C: y = x * exp(-x)
    xs = np.linspace(-0.046, 4.93, 600)
    ys = xs * np.exp(-xs)
    ax.plot(xs, ys, color="black", lw=1.08, solid_capstyle="round", zorder=3)

    # Axes matching PDF extents (y-axis extends slightly below Q3 curve tip)
    x_min, x_max = -1.07, 5.47
    y_min, y_max = -0.056, 0.504
    ax.plot([x_min, x_max], [0.0, 0.0], color="black", lw=1.08, solid_capstyle="butt", zorder=4)
    ax.plot([0.0, 0.0], [y_min, y_max], color="black", lw=1.08, solid_capstyle="butt", zorder=4)

    # Force layout/transform before computing screen-symmetric chevron arrowheads
    fig.canvas.draw()
    open_chevron_display(ax, [x_max, 0.0], [1.0, 0.0], length_pt=7.2, half_angle_deg=25, lw=1.08)
    open_chevron_display(ax, [0.0, y_max], [0.0, 1.0], length_pt=7.2, half_angle_deg=25, lw=1.08)

    # Labels: STIX math italic x, y, O, C
    fs = 12.5
    ax.text(-0.14, y_max - 0.002, "$y$", fontsize=fs, ha="right", va="center")
    ax.text(x_max + 0.02, -0.015, "$x$", fontsize=fs, ha="left", va="top")
    ax.text(-0.16, -0.016, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(2.02, 0.308, "$C$", fontsize=fs, ha="center", va="center")

    # Comfortable bottom-right whitespace so watermark never overlaps x-axis or 'x' label
    ax.set_xlim(-1.20, 5.88)
    ax.set_ylim(-0.130, 0.530)
    save_fig(fig, OUT_2026, "M2_2026_en_Q09")


def main():
    draw_2024_q09("zh")
    draw_2024_q09("en")
    draw_2026_q09()
    print("done.")


if __name__ == "__main__":
    main()
