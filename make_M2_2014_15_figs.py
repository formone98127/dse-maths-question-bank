# -*- coding: utf-8 -*-
"""2014 & 2015 DSE Maths M2 (EN & ZH) — 6 unique diagrams × 2 langs = 12 vector figures.

Usage:
    python make_M2_2014_15_figs.py

Outputs clean unwatermarked base vector figures (SVG + 200 dpi PNG):
  M2_figs_svg/2014/:
    - M2_2014_{en,zh}_Q06.{svg,png}    (Figure 1 / 圖 1)
    - M2_2014_{en,zh}_Q10_1.{svg,png}  (Figure 2 / 圖 2)
    - M2_2014_{en,zh}_Q10_2.{svg,png}  (Figure 3 / 圖 3)
    - M2_2014_{en,zh}_Q11.{svg,png}    (Figure 4 / 圖 4)
    - M2_2014_{en,zh}_Q13.{svg,png}    (Figure 5 / 圖 5)
  M2_figs_svg/2015/:
    - M2_2015_{en,zh}_Q12.{svg,png}    (no caption in printed paper)

Geometry / curve basis (exact equations cross-checked against ~300 dpi PDF renders):
  2014 Q06 (Figure 1 / 圖 1, p.8):
    Exact curve y = x e^(-x) and straight line y = x / e intersecting at O=(0,0)
    and (1, 1/e), with PDF-measured display scale ratio sy/sx = 4.50. Shaded
    region on [0, 1] hatched with explicit clipped vector diagonal lines.
  2014 Q10_1 (Figure 2 / 圖 2, p.16):
    Exact rectangular bookcase ABCD with AB=24 cm, BC=192 cm (true 8:1 aspect),
    wall AD produced, floor DC produced, and ladder HK of length 270 cm leaning
    against the wall, corner B=(24,192), and floor (exact root θ ≈ 67.00° of
    24 sec θ + 192 csc θ = 270; PDF measures 66.9°).
  2014 Q10_2 (Figure 3 / 圖 3, p.16):
    Same bookcase ABCD (24×192), wall, and floor ending at E, with the 270 cm
    ladder sliding past B at the exact part (c)(i) position CK = 160 cm
    (θ = arctan(192/160) ≈ 50.19°, BK = √(192²+160²) ≈ 250.05 cm, HB ≈ 19.95 cm).
  2014 Q11 (Figure 4 / 圖 4, p.20):
    Triangle vertices O=(0,0), B=(1,0), A=(0.3973, 0.5569) (PDF-measured).
    Exact cevian ratio AD:DO = OC:CB = t:(1-t) with t = 0.43 (PDF measures
    OC/OB = 0.447, AD/AO = 0.411). Only OA, OB, AC, BD are drawn (no AB edge),
    with E = AC ∩ BD exact.
  2014 Q13 (Figure 5 / 圖 5, p.28):
    Exact curve y = cos²(x) sin⁴(x) for π ≤ x ≤ 2π (two equal peaks of height
    4/27 at π + arcsin√(2/3) and 2π - arcsin√(2/3)). PDF-measured aspect
    peak_h / (2π - π) = 0.769. Explicit vector diagonal hatching on both lobes,
    plus genuine vector 3D ribbon rotation arrow around the y-axis.
  2015 Q12 (no caption, p.22):
    Exact parabola AB: x² - 4y + 8 = 0 from B=(2,3) to A=(6,11) and exact line
    segment BC: 3x + y - 9 = 0 from B=(2,3) to C=(3,0), with display aspect
    sy/sx = 0.80 matching the printed HKEAA figure proportions.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Polygon, PathPatch
from matplotlib.path import Path as MplPath


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_2014 = SCRIPT_DIR / "M2_figs_svg" / "2014"
OUT_2015 = SCRIPT_DIR / "M2_figs_svg" / "2015"
OUT_2014.mkdir(parents=True, exist_ok=True)
OUT_2015.mkdir(parents=True, exist_ok=True)

LW = 1.25
LW_THIN = 0.90
LW_LADDER = 2.35
EN_FONT = ["Times New Roman", "DejaVu Serif"]
ZH_FONT = ["Microsoft JhengHei", "MingLiU", "DejaVu Sans"]


def save_fig(fig, out_dir: Path, stem: str, pad=0.06):
    svg_path = out_dir / f"{stem}.svg"
    png_path = out_dir / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.relative_to(SCRIPT_DIR)} + {png_path.name}")


def draw_caption(ax, x, y, lang: str, fig_num: int, fs=13.0):
    if lang == "en":
        ax.text(
            x, y, f"Figure {fig_num}",
            ha="center", va="top", fontsize=fs, fontweight="bold",
            fontfamily=EN_FONT,
        )
    else:
        ax.text(
            x, y, f"圖 {fig_num}",
            ha="center", va="top", fontsize=fs, fontweight="bold",
            fontfamily=ZH_FONT,
        )


def open_chevron(ax, tip, direction, length=0.14, half_angle_deg=23, lw=LW, zorder=5):
    """Draw a crisp open V-shaped chevron arrowhead pointing along `direction`."""
    tip = np.asarray(tip, dtype=float)
    d = np.asarray(direction, dtype=float)
    u = d / np.linalg.norm(d)
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    back = -u * length
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    p1 = tip + v1
    p2 = tip + v2
    ax.plot(
        [p1[0], tip[0], p2[0]], [p1[1], tip[1], p2[1]],
        color="black", lw=lw, solid_capstyle="round", solid_joinstyle="miter",
        zorder=zorder,
    )


def line_intersect(p1, p2, p3, p4):
    """Exact 2D intersection of lines (p1, p2) and (p3, p4)."""
    d1 = p2 - p1
    d2 = p4 - p3
    t, _ = np.linalg.solve(np.column_stack([d1, -d2]), p3 - p1)
    return p1 + t * d1


def add_vector_hatching(ax, poly_xy, spacing=0.055, angle_deg=53.0, lw=0.72, color="black", zorder=1):
    """Draw explicit vector diagonal hatch lines clipped cleanly to a polygon."""
    verts = np.asarray(poly_xy, dtype=float)
    path = MplPath(verts)
    clip_patch = PathPatch(path, facecolor="none", edgecolor="none")
    ax.add_patch(clip_patch)

    ang = np.radians(angle_deg)
    # Unit direction along hatch lines and perpendicular normal
    u = np.array([np.cos(ang), np.sin(ang)])
    n = np.array([-np.sin(ang), np.cos(ang)])

    proj_n = verts @ n
    proj_u = verts @ u
    n_min, n_max = proj_n.min() - spacing, proj_n.max() + spacing
    u_min, u_max = proj_u.min() - spacing, proj_u.max() + spacing

    c_vals = np.arange(n_min, n_max + 0.5 * spacing, spacing)
    for c in c_vals:
        p1 = c * n + u_min * u
        p2 = c * n + u_max * u
        ln, = ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color=color, lw=lw, zorder=zorder)
        ln.set_clip_path(clip_patch)


def angle_arc(ax, center, p1, p2, r, lw=LW_THIN, zorder=4):
    """Draw minor CCW arc at center between rays center->p1 and center->p2."""
    a1 = np.degrees(np.arctan2(p1[1] - center[1], p1[0] - center[0])) % 360.0
    a2 = np.degrees(np.arctan2(p2[1] - center[1], p2[0] - center[0])) % 360.0
    ccw = (a2 - a1) % 360.0
    if ccw <= 180.0:
        t1, t2 = a1, a1 + ccw
    else:
        t1, t2 = a2, a2 + (360.0 - ccw)
    ax.add_patch(Arc(center, 2 * r, 2 * r, angle=0, theta1=t1, theta2=t2, lw=lw, color="black", zorder=zorder))


# ---------------------------------------------------------------------------
# 2014 Q06 — Figure 1 / 圖 1
# ---------------------------------------------------------------------------
def draw_2014_q06(lang: str):
    # Display coordinates: X = x, Y = sy_sx * y so y-scale matches printed PDF (sy/sx = 4.50)
    sy = 4.50
    y1 = sy / np.e  # display height at intersection (1, 1/e) ≈ 1.6555

    fig, ax = plt.subplots(figsize=(5.5, 4.1))
    ax.set_aspect("equal")
    ax.axis("off")

    # Axes extents (measured from ~300 dpi EN PDF)
    x_left, x_right = -0.30, 3.42
    y_bot, y_top = -0.28 * y1, 1.21 * y1
    ax.plot([x_left, x_right], [0, 0], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([0, 0], [y_bot, y_top], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    open_chevron(ax, [x_right, 0], [1, 0], length=0.145, half_angle_deg=25, lw=LW)
    open_chevron(ax, [0, y_top], [0, 1], length=0.145, half_angle_deg=25, lw=LW)

    # Shaded region between y = x e^(-x) (top) and y = x / e (bottom) for x ∈ [0, 1]
    xs_shade = np.linspace(0.0, 1.0, 200)
    top_xy = np.column_stack([xs_shade, sy * xs_shade * np.exp(-xs_shade)])
    bot_xy = np.column_stack([xs_shade[::-1], sy * xs_shade[::-1] / np.e])
    shade_poly = np.vstack([top_xy, bot_xy])
    add_vector_hatching(ax, shade_poly, spacing=0.036, angle_deg=53.0, lw=0.68, zorder=1)

    # Curve y = x e^(-x)
    xc = np.linspace(-0.072, 2.84, 500)
    yc = sy * xc * np.exp(-xc)
    ax.plot(xc, yc, color="black", lw=LW, solid_capstyle="round", zorder=4)

    # Straight line y = x / e
    xl = np.array([-0.225, 1.185])
    yl = sy * xl / np.e
    ax.plot(xl, yl, color="black", lw=LW, solid_capstyle="round", zorder=4)

    # Labels (STIX math italic matching PDF)
    ax.text(x_right + 0.09, 0.0, "$x$", fontsize=13.5, ha="left", va="center")
    ax.text(0.05, y_top + 0.07, "$y$", fontsize=13.5, ha="center", va="bottom")
    ax.text(0.04, -0.05, "$O$", fontsize=13, ha="left", va="top")
    ax.text(1.74, 1.56, "$y = xe^{-x}$", fontsize=13, ha="left", va="center")
    ax.text(0.62, 0.78, r"$y = \dfrac{x}{e}$", fontsize=13, ha="left", va="center")

    draw_caption(ax, 1.56, y_bot - 0.05, lang, 1, fs=13.5)

    # Extra right/bottom margin for clean watermark placement
    ax.set_xlim(-0.42, 3.85)
    ax.set_ylim(y_bot - 0.40, y_top + 0.25)
    save_fig(fig, OUT_2014, f"M2_2014_{lang}_Q06")


# ---------------------------------------------------------------------------
# 2014 Q10_1 & Q10_2 — Figures 2 & 3 / 圖 2 & 圖 3
# ---------------------------------------------------------------------------
def _solve_ladder_touching_theta(ab=24.0, bc=192.0, length=270.0):
    """Exact root θ ∈ (arctan(2), π/2) of ab/cos θ + bc/sin θ = length."""
    lo, hi = np.arctan(2.0), np.radians(85.0)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        val = ab / np.cos(mid) + bc / np.sin(mid)
        if val < length:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def draw_2014_q10(lang: str, fig_idx: int):
    """fig_idx=1 -> Figure 2 (Q10_1, touching wall); fig_idx=2 -> Figure 3 (Q10_2, sliding with CK=160)."""
    ab = 24.0
    bc = 192.0
    ladder_len = 270.0
    s = 1.0 / bc  # normalize bookcase height BC = 1.0
    w = ab * s    # 0.125
    h = 1.0

    D = np.array([0.0, 0.0])
    C = np.array([w, 0.0])
    A = np.array([0.0, h])
    B = np.array([w, h])

    if fig_idx == 1:
        theta = _solve_ladder_touching_theta(ab, bc, ladder_len)
        ck = (bc / np.tan(theta)) * s
        K = np.array([w + ck, 0.0])
        H = np.array([0.0, h + w * np.tan(theta)])
        wall_top = H[1] + 0.125
        floor_right = 1.13
        fig_num = 2
        stem = f"M2_2014_{lang}_Q10_1"
    else:
        # Exact part (c)(i) condition: CK = 160 cm, HK = 270 cm
        theta = np.arctan2(192.0, 160.0)
        ck = 160.0 * s
        K = np.array([w + ck, 0.0])
        u_up = np.array([-np.cos(theta), np.sin(theta)])
        H = K + (ladder_len * s) * u_up
        wall_top = h + 0.34
        floor_right = K[0] + 0.14
        fig_num = 3
        stem = f"M2_2014_{lang}_Q10_2"

    fig, ax = plt.subplots(figsize=(4.4, 4.4))
    ax.set_aspect("equal")
    ax.axis("off")

    # Bookcase ABCD hatching (explicit diagonal vector lines)
    add_vector_hatching(ax, [D, C, B, A], spacing=0.024, angle_deg=53.0, lw=0.66, zorder=1)
    # Bookcase outline
    ax.plot([D[0], C[0], B[0], A[0], D[0]], [D[1], C[1], B[1], A[1], D[1]],
            color="black", lw=LW, solid_joinstyle="miter", zorder=3)

    # Wall and floor lines
    ax.plot([0.0, 0.0], [0.0, wall_top], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([0.0, floor_right], [0.0, 0.0], color="black", lw=LW, solid_capstyle="butt", zorder=3)

    # Ladder HK (thick solid black bar)
    ax.plot([H[0], K[0]], [H[1], K[1]], color="black", lw=LW_LADDER,
            solid_capstyle="butt", zorder=4)

    # Angle arc for θ at K
    angle_arc(ax, K, K + np.array([-0.2, 0.0]), H, r=0.115, lw=LW_THIN, zorder=4)
    ang_mid = np.pi - 0.5 * theta
    ax.text(
        K[0] + 0.145 * np.cos(ang_mid) - 0.010,
        K[1] + 0.145 * np.sin(ang_mid) - 0.004,
        r"$\theta$", fontsize=12.5, ha="right", va="center",
    )

    # Vertex labels
    ax.text(A[0] - 0.025, A[1], "$A$", fontsize=12.5, ha="right", va="center")
    ax.text(D[0] - 0.005, D[1] - 0.03, "$D$", fontsize=12.5, ha="center", va="top")
    ax.text(C[0], C[1] - 0.03, "$C$", fontsize=12.5, ha="center", va="top")
    ax.text(K[0], K[1] - 0.03, "$K$", fontsize=12.5, ha="center", va="top")
    if fig_idx == 1:
        ax.text(H[0] - 0.025, H[1], "$H$", fontsize=12.5, ha="right", va="center")
        ax.text(B[0] + 0.030, B[1] + 0.022, "$B$", fontsize=12.5, ha="left", va="bottom")
    else:
        ax.text(H[0], H[1] + 0.028, "$H$", fontsize=12.5, ha="center", va="bottom")
        ax.text(B[0] + 0.035, B[1] + 0.005, "$B$", fontsize=12.5, ha="left", va="center")
        ax.text(floor_right + 0.025, -0.025, "$E$", fontsize=12.5, ha="left", va="top")

    cap_x = 0.52 if fig_idx == 1 else 0.56
    draw_caption(ax, cap_x, -0.145, lang, fig_num, fs=13.0)

    ax.set_xlim(-0.18, max(floor_right + 0.36, 1.54))
    ax.set_ylim(-0.35, wall_top + 0.08)
    save_fig(fig, OUT_2014, stem)


# ---------------------------------------------------------------------------
# 2014 Q11 — Figure 4 / 圖 4
# ---------------------------------------------------------------------------
def draw_2014_q11(lang: str):
    O = np.array([0.0000, 0.0000])
    B = np.array([1.0000, 0.0000])
    A = np.array([0.3973, 0.5569])  # PDF-measured
    # Exact mathematical condition: AD : DO = OC : CB = t : (1 - t), t = 0.43
    t = 0.43
    C = t * B
    D = (1.0 - t) * A
    E = line_intersect(A, C, B, D)

    fig, ax = plt.subplots(figsize=(5.5, 3.45))
    ax.set_aspect("equal")
    ax.axis("off")

    # Printed PDF draws OA, OB, AC, BD (no AB edge!)
    for P1, P2 in ((O, A), (O, B), (A, C), (B, D)):
        ax.plot(
            [P1[0], P2[0]], [P1[1], P2[1]],
            color="black", lw=LW, solid_capstyle="round", solid_joinstyle="round",
        )

    fs = 13.0
    ax.text(O[0] - 0.014, O[1] - 0.004, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(A[0], A[1] + 0.016, "$A$", fontsize=fs, ha="center", va="bottom")
    ax.text(B[0] + 0.014, B[1], "$B$", fontsize=fs, ha="left", va="center")
    ax.text(C[0], C[1] - 0.022, "$C$", fontsize=fs, ha="center", va="top")
    ax.text(D[0] - 0.015, D[1] + 0.008, "$D$", fontsize=fs, ha="right", va="bottom")
    ax.text(E[0] + 0.014, E[1] + 0.014, "$E$", fontsize=fs, ha="left", va="bottom")

    draw_caption(ax, 0.49, -0.095, lang, 4, fs=13.0)

    ax.set_xlim(-0.09, 1.16)
    ax.set_ylim(-0.22, 0.64)
    save_fig(fig, OUT_2014, f"M2_2014_{lang}_Q11")


# ---------------------------------------------------------------------------
# 2014 Q13 — Figure 5 / 圖 5
# ---------------------------------------------------------------------------
def _draw_rotation_ribbon_arrow(ax, yc, lw=1.05):
    """Genuine vector 3D curved ribbon arrow revolving around the y-axis."""
    rx = 0.72
    # Back ribbon: emerging from behind left of y-axis, sweeping to the right edge
    # as a thin shaded gray band (zorder below y-axis).
    tb = np.linspace(np.radians(150), np.radians(0), 60)
    xb = rx * np.cos(tb)
    yb_top = yc + 0.26 + 0.10 * np.sin(tb)
    yb_bot = yb_top - 0.145
    back_poly = np.vstack([
        np.column_stack([xb, yb_top]),
        np.column_stack([xb[::-1], yb_bot[::-1]]),
    ])
    ax.add_patch(Polygon(
        back_poly, closed=True, facecolor="#dcdcdc", edgecolor="black",
        lw=lw, joinstyle="round", zorder=2,
    ))

    # Front ribbon: sweeps cleanly forward-downward from the right fold (x=rx, y ∈ [yc+0.115, yc+0.26])
    # across the front of the y-axis into a crisp white left-pointing arrowhead.
    tf = np.linspace(0.0, np.radians(-118), 60)
    xf = rx * np.cos(tf)
    yf_top = yc + 0.26 + 0.34 * np.sin(tf)
    yf_bot = yf_top - 0.145

    neck_x = xf[-1]
    neck_yt = yf_top[-1]
    neck_yb = yf_bot[-1]
    tip_x = neck_x - 0.42
    tip_y = 0.5 * (neck_yt + neck_yb) - 0.01
    barb_top = np.array([neck_x + 0.02, neck_yt + 0.125])
    barb_bot = np.array([neck_x + 0.02, neck_yb - 0.120])

    front_poly = np.vstack([
        np.column_stack([xf, yf_top]),
        [barb_top],
        [[tip_x, tip_y]],
        [barb_bot],
        np.column_stack([xf[::-1], yf_bot[::-1]]),
    ])
    ax.add_patch(Polygon(
        front_poly, closed=True, facecolor="white", edgecolor="black",
        lw=lw, joinstyle="miter", zorder=5,
    ))


def draw_2014_q13(lang: str):
    # Scale so x=π..2π has width span=3.1416 and peak height = 0.769 * π (measured on PDF)
    y_max_true = 4.0 / 27.0
    peak_h = 0.769 * np.pi
    sy = peak_h / y_max_true

    fig, ax = plt.subplots(figsize=(6.2, 3.7))
    ax.set_aspect("equal")
    ax.axis("off")

    # Axes extents (measured from PDF)
    x_left = -0.22 * np.pi
    x_right = 2.19 * np.pi
    y_bot = -0.14 * peak_h
    y_top = 1.14 * peak_h
    ax.plot([x_left, x_right], [0, 0], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([0, 0], [y_bot, y_top], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    open_chevron(ax, [x_right, 0], [1, 0], length=0.22, half_angle_deg=25, lw=LW)
    open_chevron(ax, [0, y_top], [0, 1], length=0.22, half_angle_deg=25, lw=LW)

    # Exact curve y = cos²(x) sin⁴(x) on [π, 2π]
    xs = np.linspace(np.pi, 2.0 * np.pi, 500)
    ys = sy * (np.cos(xs) ** 2) * (np.sin(xs) ** 4)
    poly = np.vstack([[np.pi, 0.0], np.column_stack([xs, ys]), [2.0 * np.pi, 0.0]])
    add_vector_hatching(ax, poly, spacing=0.060, angle_deg=53.0, lw=0.66, zorder=1)
    ax.plot(xs, ys, color="black", lw=LW, solid_capstyle="round", zorder=4)

    # Downward ticks at π and 2π
    tick_len = 0.048 * peak_h
    for tx in (np.pi, 2.0 * np.pi):
        ax.plot([tx, tx], [0.0, -tick_len], color="black", lw=LW, zorder=3)
    ax.text(np.pi, -tick_len - 0.05, r"$\pi$", fontsize=13, ha="center", va="top")
    ax.text(2.0 * np.pi, -tick_len - 0.05, r"$2\pi$", fontsize=13, ha="center", va="top")

    # 3D ribbon rotation arrow around y-axis
    _draw_rotation_ribbon_arrow(ax, yc=0.62 * peak_h, lw=1.05)

    # Labels
    ax.text(x_right + 0.14, 0.0, "$x$", fontsize=13.5, ha="left", va="center")
    ax.text(-0.16, y_top + 0.02, "$y$", fontsize=13.5, ha="right", va="center")
    ax.text(-0.10, -0.09, "$O$", fontsize=12.5, ha="right", va="top")
    ax.text(2.38, 0.72 * peak_h, r"$y = \cos^2 x\,\sin^4 x$", fontsize=13, ha="center", va="center")

    draw_caption(ax, 0.99 * np.pi, -0.22 * peak_h, lang, 5, fs=13.0)

    ax.set_xlim(-0.98, 2.42 * np.pi)
    ax.set_ylim(-0.42 * peak_h, y_top + 0.25)
    save_fig(fig, OUT_2014, f"M2_2014_{lang}_Q13")


# ---------------------------------------------------------------------------
# 2015 Q12 — no caption in printed paper
# ---------------------------------------------------------------------------
def draw_2015_q12(lang: str):
    # Exact mathematical equations:
    #   Curve AB: x² - 4y + 8 = 0  =>  y = (x² + 8) / 4
    #   Line  BC: 3x + y - 9 = 0   =>  y = 9 - 3x
    #   Exact intersection B = (2, 3), x-intercept C = (3, 0), lip A = (6, 11)
    # Display aspect sy/sx = 0.80 matches the printed HKEAA figure proportions cleanly.
    sy = 0.80

    B = np.array([2.0, 3.0 * sy])
    C = np.array([3.0, 0.0])
    A = np.array([6.0, 11.0 * sy])

    fig, ax = plt.subplots(figsize=(4.8, 4.3))
    ax.set_aspect("equal")
    ax.axis("off")

    # Axes extents matching PDF
    x_left, x_right = -1.25, 10.1
    y_bot, y_top = -0.95, 9.85
    ax.plot([x_left, x_right], [0, 0], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    ax.plot([0, 0], [y_bot, y_top], color="black", lw=LW, solid_capstyle="butt", zorder=3)
    open_chevron(ax, [x_right, 0], [1, 0], length=0.42, half_angle_deg=24, lw=LW)
    open_chevron(ax, [0, y_top], [0, 1], length=0.42, half_angle_deg=24, lw=LW)

    # Exact parabola AB and exact line segment BC
    xs = np.linspace(2.0, 6.0, 300)
    ys = sy * (xs ** 2 + 8.0) / 4.0
    ax.plot(xs, ys, color="black", lw=LW, solid_capstyle="round", zorder=4)
    ax.plot([B[0], C[0]], [B[1], C[1]], color="black", lw=LW, solid_capstyle="round", zorder=4)

    # Labels (STIX math italic; no caption on printed paper)
    fs = 13.5
    ax.text(x_right + 0.05, -0.32, "$x$", fontsize=fs, ha="center", va="top")
    ax.text(-0.28, y_top - 0.02, "$y$", fontsize=fs, ha="right", va="top")
    ax.text(-0.20, -0.22, "$O$", fontsize=fs - 0.5, ha="right", va="top")
    ax.text(A[0] + 0.16, A[1] + 0.16, "$A$", fontsize=fs, ha="left", va="bottom")
    ax.text(B[0] - 0.28, B[1] + 0.02, "$B$", fontsize=fs, ha="right", va="center")
    ax.text(C[0], -0.36, "$C$", fontsize=fs, ha="center", va="top")

    ax.set_xlim(-1.65, 11.2)
    ax.set_ylim(-1.85, 10.35)
    save_fig(fig, OUT_2015, f"M2_2015_{lang}_Q12")


def main():
    for lang in ("en", "zh"):
        draw_2014_q06(lang)
        draw_2014_q10(lang, 1)
        draw_2014_q10(lang, 2)
        draw_2014_q11(lang)
        draw_2014_q13(lang)
        draw_2015_q12(lang)
    print("done -> 12 SVGs + 12 PNGs")


if __name__ == "__main__":
    main()
