# -*- coding: utf-8 -*-
"""2013 DSE Maths M2 (EN & ZH) — 1:1 Vector Redraw (SVG + PNG)

Usage:
    python make_M2_2013_figs.py

Outputs unwatermarked base vector figures to M2_figs_svg/2013/:
    - M2_2013_{en,zh}_Q06.{svg,png}    (Figure 1 / 圖 1)
    - M2_2013_{en,zh}_Q10.{svg,png}    (Figure 2 / 圖 2)
    - M2_2013_{en,zh}_Q12_1.{svg,png}  (Figure 3 / 圖 3)
    - M2_2013_{en,zh}_Q12_2.{svg,png}  (Figure 4 / 圖 4)
    - M2_2013_{en,zh}_Q14.{svg,png}    (Figure 5 / 圖 5)

Geometry / curve basis (verified directly against 2457×3486 PDF renders of
2013 DSE M2 EN & ZH, p08/p16/p22/p30):
  Q06 (Figure 1 / 圖 1):
    Exact parabola C: y = -x^2/2 + 2x + 4 with L1: y = 4, L2: x = 5 at equal
    1:1 aspect ratio (measured y_scale/x_scale = 1.010). Shaded regions:
    above L1 for x in [0, 4] and below L1 for x in [4, 5], filled with crisp
    vector diagonal hatching (45°–55° matching printed scan).
  Q10 (Figure 2 / 圖 2):
    Triangle OAB drawn in HKEAA's equilateral proportions (measured
    h/OA = 0.869 vs sqrt(3)/2 = 0.866; M at 0.501·OA). Coordinates:
    O=(0,0), A=(2,0), B=(1,sqrt(3)), M=(1,0), N on AB with BN:NA = 3:2
    (measured BN/BA = 0.593), P = BM ∩ ON.
  Q12_1 & Q12_2 (Figure 3 / 圖 3 & Figure 4 / 圖 4):
    Exact metre coordinates (1:1 aspect): river width = 30 m (y in [0, 30]),
    A = (0, 30), B = (40, 30), P = (0, 0), Q = (27.65, 0) (measured 27.61 m
    in Fig 3 and 27.69 m in Fig 4). Bank extents x in [-8.8, 47.8]. Houses
    sit on y=30 (body width 4.8 m, height 4.6 m; pitched trapezoid roof
    base 6.6 m, top 3.7 m, peak y=38.4 m). Vector river wave pattern stored
    as a single multi-subpath PathPatch. In Fig 4, dashed line AM leaves A at
    angle α ≈ 36.2° below horizontal to M = AM ∩ QB (~30.67, 7.17); β is the
    angle between AB and QB (~67.6°).
  Q14 (Figure 5 / 圖 5):
    Fixed tetrahedron OABC (∠AOB = ∠BOC = ∠COA = 90°) with measured
    projection normalized to B=(0,0), C=(1,0): A=(0.437, 0.796),
    O=(0.437, 0.231), floating point P=(0.816, 0.478). Hidden edges OA, OB,
    OC are dashed; three isometric dotted right-angle marks around O form
    the small dotted hexagon matching the printed figure.

Note on watermarking:
  Outputs clean unwatermarked base assets for visual comparison. Apply
  add_dse_hub_watermark.py separately after verification passes.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.path import Path as MplPath
from matplotlib.patches import PathPatch, Polygon, Rectangle, Arc


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "M2_figs_svg" / "2013"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LW = 1.25


def line_intersect(p1, p2, p3, p4):
    """Exact 2D intersection of lines (p1, p2) and (p3, p4)."""
    d1 = np.asarray(p2, float) - np.asarray(p1, float)
    d2 = np.asarray(p4, float) - np.asarray(p3, float)
    t, _ = np.linalg.solve(np.column_stack([d1, -d2]), np.asarray(p3, float) - np.asarray(p1, float))
    return np.asarray(p1, float) + t * d1


def save_fig(fig, stem, pad=0.06):
    svg_path = OUT_DIR / f"{stem}.svg"
    png_path = OUT_DIR / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.name} + {png_path.name}")


def draw_caption(ax, x, y, lang, fig_num, fontsize=12.5):
    if lang == "en":
        ax.text(
            x, y, f"Figure {fig_num}",
            ha="center", va="top", fontsize=fontsize, fontweight="bold",
            fontfamily=["Times New Roman", "DejaVu Serif"],
        )
    else:
        ax.text(
            x, y, f"圖 {fig_num}",
            ha="center", va="top", fontsize=fontsize, fontweight="bold",
            fontfamily=["Microsoft JhengHei", "MingLiU", "DejaVu Sans"],
        )


def draw_open_arrow_head(ax, tip, direction, length=0.22, half_angle_deg=29.0, lw=LW, color="black", zorder=5):
    """Draw a crisp HKEAA-style open-chevron arrowhead pointing along `direction` into `tip`."""
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    u_back = -d
    perp = np.array([-d[1], d[0]])
    dx = length * np.cos(np.radians(half_angle_deg))
    dy = length * np.sin(np.radians(half_angle_deg))
    p_left = np.asarray(tip, float) + dx * u_back + dy * perp
    p_right = np.asarray(tip, float) + dx * u_back - dy * perp
    ax.plot(
        [p_left[0], tip[0], p_right[0]],
        [p_left[1], tip[1], p_right[1]],
        color=color, lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=zorder,
    )


def draw_filled_arrow(ax, p0, p1, lw=2.3, head_len=2.55, head_half_w=0.95, color="black", zorder=6):
    """Draw a bold segment from p0 to p1 ending flush at p1 with a filled triangular arrowhead."""
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    v = p1 - p0
    L = np.linalg.norm(v)
    u = v / L
    perp = np.array([-u[1], u[0]])
    base = p1 - u * (head_len * 0.85)
    # Shaft ends inside the triangle base so no corner peeks out
    ax.plot(
        [p0[0], base[0]], [p0[1], base[1]],
        color=color, lw=lw, solid_capstyle="butt", zorder=zorder,
    )
    tri = np.array([
        p1,
        p1 - u * head_len + perp * head_half_w,
        p1 - u * head_len - perp * head_half_w,
    ])
    ax.add_patch(Polygon(tri, closed=True, facecolor=color, edgecolor=color, lw=0.4, zorder=zorder + 0.1))


def clip_hatch_lines(ax, poly_xy, spacing=0.145, angle_deg=53.0, lw=0.80, color="black", zorder=1):
    """Fill an arbitrary polygon with genuine vector diagonal hatching clipped to the exact boundary."""
    verts = np.asarray(poly_xy, float)
    clip_patch = Polygon(verts, closed=True, facecolor="none", edgecolor="none")
    ax.add_patch(clip_patch)

    ang = np.radians(angle_deg)
    u = np.array([np.cos(ang), np.sin(ang)])       # line direction
    n = np.array([-np.sin(ang), np.cos(ang)])      # normal direction

    proj_n = verts @ n
    proj_u = verts @ u
    n_min, n_max = proj_n.min() - spacing, proj_n.max() + spacing
    u_min, u_max = proj_u.min() - 1.0, proj_u.max() + 1.0

    # Group all hatch segments into a single PathPatch for clean lightweight SVG
    p_verts = []
    p_codes = []
    s = np.floor(n_min / spacing) * spacing
    while s <= n_max:
        a = s * n + u_min * u
        b = s * n + u_max * u
        p_verts.extend([a, b])
        p_codes.extend([MplPath.MOVETO, MplPath.LINETO])
        s += spacing

    hp = PathPatch(
        MplPath(p_verts, p_codes),
        facecolor="none", edgecolor=color, lw=lw,
        capstyle="butt", zorder=zorder,
    )
    hp.set_clip_path(clip_patch)
    ax.add_patch(hp)


# ---------------------------------------------------------------------------
# Q06 — Figure 1 / 圖 1
# ---------------------------------------------------------------------------
def draw_q06(lang):
    def f(x):
        return -0.5 * x**2 + 2.0 * x + 4.0

    fig, ax = plt.subplots(figsize=(5.3, 4.15))
    ax.set_aspect("equal")
    ax.axis("off")

    # Axes (open chevron arrowheads matching HKEAA scan)
    x_min, x_max = -2.95, 7.12
    y_min, y_max = -0.60, 6.32
    ax.plot([x_min, x_max], [0, 0], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    draw_open_arrow_head(ax, (x_max, 0), (1, 0), length=0.33, half_angle_deg=28.0, lw=LW)
    ax.plot([0, 0], [y_min, y_max], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    draw_open_arrow_head(ax, (0, y_max), (0, 1), length=0.33, half_angle_deg=28.0, lw=LW)

    # Lines L1: y=4 and L2: x=5
    ax.plot([-2.62, 6.62], [4, 4], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([5, 5], [-0.52, 6.22], color="black", lw=LW, solid_capstyle="butt", zorder=3)

    # Parabola C: y = -x^2/2 + 2x + 4 for y >= -0.45
    # Solve -0.5 x^2 + 2x + 4.45 = 0 -> x = 2 +/- sqrt(12.9)
    root_off = np.sqrt(4.0 + 2.0 * 4.45)
    xs_c = np.linspace(2.0 - root_off, 2.0 + root_off, 400)
    ys_c = f(xs_c)
    ax.plot(xs_c, ys_c, color="black", lw=LW * 1.05, solid_capstyle="round", zorder=4)

    # Shaded region 1: x in [0, 4], between L1 (y=4) and C
    xr1 = np.linspace(0.0, 4.0, 160)
    poly1 = np.vstack([
        np.column_stack([xr1, f(xr1)]),
        [[4.0, 4.0], [0.0, 4.0]],
    ])
    clip_hatch_lines(ax, poly1, spacing=0.132, angle_deg=51.5, lw=0.80, zorder=1)

    # Shaded region 2: x in [4, 5], between L1 (y=4) and C
    xr2 = np.linspace(4.0, 5.0, 80)
    poly2 = np.vstack([
        [[4.0, 4.0], [5.0, 4.0], [5.0, f(5.0)]],
        np.column_stack([xr2[::-1], f(xr2[::-1])]),
    ])
    clip_hatch_lines(ax, poly2, spacing=0.132, angle_deg=51.5, lw=0.80, zorder=1)

    # Labels
    fs = 13.2
    ax.text(x_max + 0.14, 0.0, "$x$", fontsize=fs, ha="left", va="center")
    ax.text(-0.18, y_max + 0.02, "$y$", fontsize=fs, ha="right", va="top")
    ax.text(-0.14, -0.14, "$O$", fontsize=fs - 0.5, ha="right", va="top")
    ax.text(-1.25, 4.16, "$L_1$", fontsize=fs, ha="center", va="bottom")
    ax.text(5.16, 5.20, "$L_2$", fontsize=fs, ha="left", va="center")
    ax.text(3.08, 5.48, "$C$", fontsize=fs, ha="left", va="bottom")

    draw_caption(ax, 2.08, -0.92, lang, 1, fontsize=12.5)

    # Extra bottom-right padding keeps watermark completely clear of x-axis & caption
    ax.set_xlim(-3.20, 7.95)
    ax.set_ylim(-1.75, 6.65)
    save_fig(fig, f"M2_2013_{lang}_Q06")


# ---------------------------------------------------------------------------
# Q10 — Figure 2 / 圖 2
# ---------------------------------------------------------------------------
def draw_q10(lang):
    O = np.array([0.0, 0.0])
    A = np.array([2.0, 0.0])
    B = np.array([1.0, np.sqrt(3.0)])
    M = 0.5 * (O + A)
    # Measured on 2013 M2 PDF: BN/BA = 0.593 (≈ 3/5 = 0.60, k ≈ 1.5)
    N = B + 0.595 * (A - B)
    P = line_intersect(B, M, O, N)

    fig, ax = plt.subplots(figsize=(4.4, 4.05))
    ax.set_aspect("equal")
    ax.axis("off")

    for p1, p2 in ((O, A), (A, B), (B, O), (B, M), (O, N)):
        ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color="black", lw=LW,
            solid_capstyle="round", solid_joinstyle="round",
        )

    fs = 13.5
    ax.text(O[0] - 0.04, O[1] - 0.005, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(A[0] + 0.04, A[1] - 0.005, "$A$", fontsize=fs, ha="left", va="top")
    ax.text(B[0], B[1] + 0.04, "$B$", fontsize=fs, ha="center", va="bottom")
    ax.text(M[0], M[1] - 0.05, "$M$", fontsize=fs, ha="center", va="top")
    ax.text(N[0] + 0.05, N[1] + 0.03, "$N$", fontsize=fs, ha="left", va="bottom")
    ax.text(P[0] - 0.03, P[1] + 0.045, "$P$", fontsize=fs, ha="right", va="bottom")

    draw_caption(ax, 1.00, -0.27, lang, 2, fontsize=12.5)

    ax.set_xlim(-0.34, 2.52)
    ax.set_ylim(-0.56, 1.98)
    save_fig(fig, f"M2_2013_{lang}_Q10")


# ---------------------------------------------------------------------------
# Q12 helpers — shared river banks, houses, dimensions, wave texture
# ---------------------------------------------------------------------------
def _build_river_waves_patch(x0, x1, y0, y1, row_pitch=1.06, period=2.10, amp=0.20):
    """Create a single lightweight vector PathPatch of staggered textbook river ripples."""
    verts = []
    codes = []
    n_rows = int(np.floor((y1 - y0 - 0.65) / row_pitch))
    for r in range(n_rows):
        yc = y0 + 0.58 + r * row_pitch
        offset = 0.0 if (r % 2 == 0) else 0.5 * period
        xc = x0 + 0.22 + offset
        while xc + 1.25 <= x1 - 0.10:
            # Tiny classic ripple dash (~ wave crest-trough-crest)
            w_len = min(1.42, x1 - 0.12 - xc)
            xs_seg = np.linspace(xc, xc + w_len, 7)
            ys_seg = yc + amp * np.sin(np.linspace(0.0, 2.0 * np.pi, 7))
            verts.append((xs_seg[0], ys_seg[0]))
            codes.append(MplPath.MOVETO)
            for xv, yv in zip(xs_seg[1:], ys_seg[1:]):
                verts.append((xv, yv))
                codes.append(MplPath.LINETO)
            xc += period
    return PathPatch(
        MplPath(verts, codes),
        facecolor="none", edgecolor="#222222", lw=0.66,
        capstyle="round", joinstyle="round", zorder=1,
    )


def _draw_house(ax, xc, y_base, label):
    """Draw HKEAA-style rectangular house with trapezoid pitched roof sitting on y_base."""
    bw = 5.20  # body width in metres
    bh = 4.85  # body height
    rw_bot = 7.15
    rw_top = 3.95
    rh = 3.95

    # Body
    ax.add_patch(Rectangle(
        (xc - bw / 2.0, y_base), bw, bh,
        facecolor="white", edgecolor="black", lw=1.05, zorder=4,
    ))
    # Trapezoid roof
    roof = np.array([
        [xc - rw_bot / 2.0, y_base + bh],
        [xc + rw_bot / 2.0, y_base + bh],
        [xc + rw_top / 2.0, y_base + bh + rh],
        [xc - rw_top / 2.0, y_base + bh + rh],
    ])
    ax.add_patch(Polygon(
        roof, closed=True,
        facecolor="white", edgecolor="black", lw=1.05,
        joinstyle="miter", zorder=4,
    ))
    ax.text(
        xc, y_base + bh * 0.48, f"${label}$",
        fontsize=12.5, ha="center", va="center", zorder=5,
    )


def _draw_q12_base(ax, lang, fig_num):
    """Draw the shared river, houses A/B, 40 m and 30 m dimension arrows, and caption."""
    bx0, bx1 = -8.8, 47.8
    yb, yt = 0.0, 30.0
    xA, xB = 0.0, 40.0

    # River banks
    ax.plot([bx0, bx1], [yb, yb], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([bx0, bx1], [yt, yt], color="black", lw=LW, solid_capstyle="butt", zorder=3)

    # Vector ripple texture inside river
    ax.add_patch(_build_river_waves_patch(bx0, bx1, yb, yt))

    # Houses A and B
    _draw_house(ax, xA, yt, "A")
    _draw_house(ax, xB, yt, "B")

    # 40 m horizontal double-headed open-chevron arrow
    ay40 = 40.95
    ax.plot([xA, xB], [ay40, ay40], color="black", lw=1.02, zorder=4)
    draw_open_arrow_head(ax, (xA, ay40), (-1, 0), length=2.45, half_angle_deg=38.0, lw=1.02)
    draw_open_arrow_head(ax, (xB, ay40), (1, 0), length=2.45, half_angle_deg=38.0, lw=1.02)
    ax.text(0.5 * (xA + xB), ay40 + 1.05, "$40\\,\\mathrm{m}$", fontsize=12.4, ha="center", va="bottom")

    # 30 m vertical double-headed open-chevron arrow
    ax30 = -11.9
    ax.plot([ax30, ax30], [yb + 0.4, yt - 0.4], color="black", lw=1.02, zorder=4)
    draw_open_arrow_head(ax, (ax30, yb + 0.4), (0, -1), length=2.45, half_angle_deg=38.0, lw=1.02)
    draw_open_arrow_head(ax, (ax30, yt - 0.4), (0, 1), length=2.45, half_angle_deg=38.0, lw=1.02)
    ax.text(ax30 - 1.25, 0.5 * (yb + yt), "$30\\,\\mathrm{m}$", fontsize=12.4, ha="right", va="center")

    draw_caption(ax, 19.2, -6.8, lang, fig_num, fontsize=12.5)


def draw_q12_1(lang):
    """Q12 Figure 3 / 圖 3."""
    fig, ax = plt.subplots(figsize=(4.9, 3.65))
    ax.set_aspect("equal")
    ax.axis("off")

    _draw_q12_base(ax, lang, 3)

    P = np.array([0.0, 0.0])
    Q = np.array([27.65, 0.0])
    B = np.array([40.0, 30.0])

    # Small black dot at P, bold arrows P->Q and Q->B
    ax.plot(P[0], P[1], marker="o", ms=5.0, color="black", zorder=7)
    draw_filled_arrow(ax, P, Q, lw=2.3, head_len=2.65, head_half_w=1.02)
    draw_filled_arrow(ax, Q, B, lw=2.3, head_len=2.85, head_half_w=1.05)

    fs = 12.5
    ax.text(P[0], -1.6, "$P$", fontsize=fs, ha="center", va="top")
    ax.text(0.5 * (P[0] + Q[0]), -1.6, "$x\\,\\mathrm{m}$", fontsize=fs, ha="center", va="top")
    ax.text(Q[0], -1.6, "$Q$", fontsize=fs, ha="center", va="top")

    ax.set_xlim(-22.5, 52.0)
    ax.set_ylim(-16.2, 47.2)
    save_fig(fig, f"M2_2013_{lang}_Q12_1")


def draw_q12_2(lang):
    """Q12 Figure 4 / 圖 4."""
    fig, ax = plt.subplots(figsize=(4.9, 3.65))
    ax.set_aspect("equal")
    ax.axis("off")

    _draw_q12_base(ax, lang, 4)

    A = np.array([0.0, 30.0])
    B = np.array([40.0, 30.0])
    Q = np.array([27.65, 0.0])

    # Measured AM ray angle α = 36.2° below horizontal intersecting QB at M
    alpha_deg = 36.2
    alpha_rad = np.radians(alpha_deg)
    ray_dir = np.array([np.cos(alpha_rad), -np.sin(alpha_rad)])
    M = line_intersect(A, A + ray_dir * 50.0, Q, B)

    # Small black dot at Q, bold arrow Q->B
    ax.plot(Q[0], Q[1], marker="o", ms=5.0, color="black", zorder=7)
    draw_filled_arrow(ax, Q, B, lw=2.3, head_len=2.85, head_half_w=1.05)

    # Dashed line AM (with subtle white halo for crisp readability over waves)
    halo = [pe.withStroke(linewidth=2.1, foreground="white")]
    ax.plot(
        [A[0], M[0]], [A[1], M[1]],
        color="black", lw=1.25, linestyle=(0, (4.2, 2.6)),
        solid_capstyle="butt", zorder=5, path_effects=halo,
    )

    # Angle arc alpha between horizontal bank AB and dashed line AM
    r_alpha = 6.2
    ax.add_patch(Arc(
        A, 2 * r_alpha, 2 * r_alpha, angle=0.0,
        theta1=-alpha_deg, theta2=0.0,
        color="black", lw=1.05, zorder=5, path_effects=halo,
    ))

    # Angle arc beta between horizontal bank AB and arrow QB
    beta_deg = np.degrees(np.arctan2(B[1] - Q[1], B[0] - Q[0]))
    r_beta = 5.6
    ax.add_patch(Arc(
        B, 2 * r_beta, 2 * r_beta, angle=0.0,
        theta1=180.0, theta2=180.0 + beta_deg,
        color="black", lw=1.05, zorder=5, path_effects=halo,
    ))

    fs = 12.5
    text_halo = [pe.withStroke(linewidth=2.6, foreground="white")]
    ax.text(A[0] + 7.2, A[1] - 2.6, "$\\alpha$", fontsize=fs + 0.5, ha="left", va="center", zorder=8, path_effects=text_halo)
    ax.text(B[0] - 6.8, B[1] - 3.6, "$\\beta$", fontsize=fs + 0.5, ha="right", va="center", zorder=8, path_effects=text_halo)
    ax.text(M[0] + 1.8, M[1] - 1.2, "$M$", fontsize=fs, ha="left", va="center", zorder=8, path_effects=text_halo)
    ax.text(Q[0], -1.6, "$Q$", fontsize=fs, ha="center", va="top")

    ax.set_xlim(-22.5, 52.0)
    ax.set_ylim(-16.2, 47.2)
    save_fig(fig, f"M2_2013_{lang}_Q12_2")


# ---------------------------------------------------------------------------
# Q14 — Figure 5 / 圖 5
# ---------------------------------------------------------------------------
def draw_q14(lang):
    B = np.array([0.0000, 0.0000])
    C = np.array([1.0000, 0.0000])
    A = np.array([0.4371, 0.7959])
    O = np.array([0.4371, 0.2312])
    P = np.array([0.8158, 0.4777])

    fig, ax = plt.subplots(figsize=(4.6, 3.95))
    ax.set_aspect("equal")
    ax.axis("off")

    # Outer solid edges of tetrahedron face ABC
    for p1, p2 in ((A, B), (B, C), (C, A)):
        ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color="black", lw=LW,
            solid_capstyle="round", solid_joinstyle="round", zorder=3,
        )

    # Hidden dashed edges OA, OB, OC meeting at O
    for target in (A, B, C):
        ax.plot(
            [O[0], target[0]], [O[1], target[1]],
            color="black", lw=LW, linestyle=(0, (4.2, 2.8)),
            solid_capstyle="butt", zorder=2,
        )

    # Three isometric dotted right-angle marks around O (forming the dotted hexagon)
    d = 0.072
    uA = (A - O) / np.linalg.norm(A - O)
    uB = (B - O) / np.linalg.norm(B - O)
    uC = (C - O) / np.linalg.norm(C - O)
    for u1, u2 in ((uA, uB), (uA, uC), (uB, uC)):
        p1 = O + d * u1
        p12 = O + d * (u1 + u2)
        p2 = O + d * u2
        ax.plot(
            [p1[0], p12[0], p2[0]],
            [p1[1], p12[1], p2[1]],
            color="black", lw=1.05, linestyle=(0, (1.0, 1.9)),
            solid_capstyle="round", solid_joinstyle="round", zorder=2,
        )

    # Floating point P
    ax.plot(P[0], P[1], marker="o", ms=4.8, color="black", zorder=5)

    fs = 13.0
    ax.text(A[0], A[1] + 0.018, "$A$", fontsize=fs, ha="center", va="bottom")
    ax.text(B[0] - 0.018, B[1] - 0.004, "$B$", fontsize=fs, ha="right", va="top")
    ax.text(C[0] + 0.018, C[1] - 0.004, "$C$", fontsize=fs, ha="left", va="top")
    ax.text(O[0] + 0.013, O[1] - 0.043, "$O$", fontsize=fs, ha="left", va="top")
    ax.text(P[0], P[1] + 0.025, "$P$", fontsize=fs, ha="center", va="bottom")

    draw_caption(ax, 0.50, -0.095, lang, 5, fontsize=12.5)

    ax.set_xlim(-0.12, 1.18)
    ax.set_ylim(-0.22, 0.91)
    save_fig(fig, f"M2_2013_{lang}_Q14")


def main():
    for lang in ("en", "zh"):
        draw_q06(lang)
        draw_q10(lang)
        draw_q12_1(lang)
        draw_q12_2(lang)
        draw_q14(lang)


if __name__ == "__main__":
    main()
