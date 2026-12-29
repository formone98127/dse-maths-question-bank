# -*- coding: utf-8 -*-
"""2024–2025 DSE Maths Marking Scheme (MS) — genuine vector figures (SVG + 200dpi PNG).

Usage:
    python make_ms_2425_figs.py

Outputs clean unwatermarked base vector figures to:
    docs/ms_figs_svg/2024/M2_2024_Q10d.{svg,png}

Notes:
  2024 M2 Q10(d) (ZH page_22 / printed p.80 & EN m2_p11 / printed p.11 are 100%
  identical and language-neutral — one shared file):
    Exact curve: y = f(x) = 2(x + 2)^2 / (2x^2 + 6x + 5) = 1 + (2x + 3) / (2x^2 + 6x + 5)
    Horizontal asymptote: y = 1 (dotted)
    Local minimum & x-intercept: (-2, 0)
    Local maximum: (-1, 2) (marked with a small cross 'x')
    y-intercept: (0, 8/5) (marked with a short right tick on y-axis)
    Domain matching official HKEAA PDF: x in [-10, 10], y-axis in [-0.5, 2.5]
    Scale ratio matching official HKEAA PDF: sx = 14.4 pt/u, sy = 90.0 pt/u -> aspect = 6.25

Apply add_dse_hub_watermark.py separately AFTER visual comparison verification.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_2024 = SCRIPT_DIR / "docs" / "ms_figs_svg" / "2024"
OUT_2024.mkdir(parents=True, exist_ok=True)


def open_chevron_display(ax, tip, direction_disp, length_pt=6.0, half_angle_deg=24, lw=0.95):
    """Draw an open V-shaped chevron with symmetric screen-space geometry (for anisotropic axes)."""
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
        color="black",
        lw=lw,
        solid_capstyle="round",
        solid_joinstyle="miter",
        zorder=6,
    )


def cross_marker_display(ax, pt, size_pt=3.2, lw=0.95):
    """Draw a small symmetric screen-space 'x' marker centered on `pt`."""
    c_disp = ax.transData.transform(pt)
    d_px = (size_pt * 0.5) * ax.figure.dpi / 72.0
    inv = ax.transData.inverted().transform
    p1 = inv(c_disp + np.array([-d_px, -d_px]))
    p2 = inv(c_disp + np.array([d_px, d_px]))
    p3 = inv(c_disp + np.array([-d_px, d_px]))
    p4 = inv(c_disp + np.array([d_px, -d_px]))
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="black", lw=lw, solid_capstyle="round", zorder=7)
    ax.plot([p3[0], p4[0]], [p3[1], p4[1]], color="black", lw=lw, solid_capstyle="round", zorder=7)


def draw_2024_m2_q10d():
    # Exact PDF scale: sx = 14.4 pt/u, sy = 90.0 pt/u -> data aspect sy / sx = 6.25
    # Exact physical plot span in inches: width = 288 pt = 4.0 in, height = 270 pt = 3.75 in
    fig_w, fig_h = 5.2, 4.6
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.set_aspect(6.25)
    ax.axis("off")

    x_min, x_max = -10.0, 10.0
    y_min, y_max = -0.5, 2.5

    # Exact curve y = f(x) = 2(x + 2)^2 / (2x^2 + 6x + 5)
    # Dense non-uniform sampling around [-3.5, 0.5] for silky-smooth steep rise & extrema
    xs_left = np.linspace(x_min, -3.5, 300, endpoint=False)
    xs_mid = np.linspace(-3.5, 0.5, 600, endpoint=False)
    xs_right = np.linspace(0.5, x_max, 350)
    xs = np.concatenate([xs_left, xs_mid, xs_right])
    ys = 2.0 * (xs + 2.0) ** 2 / (2.0 * xs ** 2 + 6.0 * xs + 5.0)
    ax.plot(xs, ys, color="black", lw=1.25, solid_capstyle="round", solid_joinstyle="round", zorder=4)

    # Horizontal asymptote y = 1 (fine dotted/short-dashed matching official HKEAA PDF)
    ax.plot(
        [x_min, x_max],
        [1.0, 1.0],
        color="black",
        lw=0.80,
        linestyle=(0, (1.5, 1.5)),
        zorder=2,
    )

    # Coordinate axes
    ax.plot([x_min, x_max], [0.0, 0.0], color="black", lw=0.85, solid_capstyle="butt", zorder=3)
    ax.plot([0.0, 0.0], [y_min, y_max], color="black", lw=0.85, solid_capstyle="butt", zorder=3)

    # Axis limits with clean margins (slightly extra bottom-right for watermark safety)
    ax.set_xlim(-10.55, 11.10)
    ax.set_ylim(-0.70, 2.74)

    # Force transform before drawing screen-space symmetric arrowheads, ticks, and cross marker
    fig.canvas.draw()
    open_chevron_display(ax, [x_max, 0.0], [1.0, 0.0], length_pt=5.8, half_angle_deg=24, lw=0.85)
    open_chevron_display(ax, [0.0, y_max], [0.0, 1.0], length_pt=5.8, half_angle_deg=24, lw=0.85)

    # Small 'x' marker at local maximum (-1, 2)
    cross_marker_display(ax, [-1.0, 2.0], size_pt=4.4, lw=0.85)

    # Short tick on y-axis (pointing right) at y = 8/5 = 1.6
    inv = ax.transData.inverted().transform
    t_px = 4.2 * ax.figure.dpi / 72.0
    p_y_tick_end = inv(ax.transData.transform([0.0, 1.6]) + np.array([t_px, 0.0]))
    ax.plot([0.0, p_y_tick_end[0]], [1.6, 1.6], color="black", lw=0.80, solid_capstyle="butt", zorder=5)

    # Short tick on x-axis (pointing down) at x = -2
    p_x_tick_end = inv(ax.transData.transform([-2.0, 0.0]) + np.array([0.0, -3.5 * ax.figure.dpi / 72.0]))
    ax.plot([-2.0, -2.0], [0.0, p_x_tick_end[1]], color="black", lw=0.80, solid_capstyle="butt", zorder=5)

    # Labels matching official HKEAA PDF positions & typography
    fs = 12.0
    ax.text(0.0, y_max + 0.055, "$y$", fontsize=fs, ha="center", va="bottom")
    ax.text(x_max + 0.24, 0.0, "$x$", fontsize=fs, ha="left", va="center")
    ax.text(-0.28, -0.055, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(-2.0, -0.068, "$-2$", fontsize=fs - 0.5, ha="center", va="top")
    ax.text(-1.38, 2.02, "$(-1,\\,2)$", fontsize=fs - 0.5, ha="right", va="center")
    ax.text(0.62, 1.64, "$\\dfrac{8}{5}$", fontsize=fs - 0.4, ha="left", va="center")
    ax.text(4.35, 0.96, "$y = 1$", fontsize=fs - 0.5, ha="center", va="top")
    ax.text(6.65, 1.22, "$y = \\mathrm{f}(x)$", fontsize=fs - 0.5, ha="center", va="bottom")

    svg_path = OUT_2024 / "M2_2024_Q10d.svg"
    png_path = OUT_2024 / "M2_2024_Q10d.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=0.06, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=0.06, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.relative_to(SCRIPT_DIR)} + {png_path.name}")


def main():
    draw_2024_m2_q10d()
    print("done.")


if __name__ == "__main__":
    main()
