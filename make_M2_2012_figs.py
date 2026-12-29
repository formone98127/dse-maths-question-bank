# -*- coding: utf-8 -*-
"""2012 DSE Maths M2 (EN & ZH) — 8 unique diagrams x 2 langs = 16 vector figures (SVG + 200dpi PNG).

Usage:
    python make_M2_2012_figs.py

Outputs clean unwatermarked base vector figures to M2_figs_svg/2012/:
    M2_2012_{en,zh}_{Q06_1,Q06_2,Q07,Q09,Q10,Q12,Q14_1,Q14_2}.{svg,png}

Geometry / curve basis (verified against 2457x3486 PDF page renders p06, p08, p10, p13, p15):
  Q06_1 (Figure 1 / 圖 1):
    Upright right circular cone frustum with dashed upper cone completed to apex.
    R = 1.00, r = 0.60, H = 1.08, apex height = H * R / (R - r) = 2.70 (exact similar triangles).
    Ellipse vertical ratio ry/rx = 0.227 (measured from PDF: 40/176.5).
  Q06_2 (Figure 2 / 圖 2):
    Inverted frustum glass (rim radius 4 cm, base radius 3 cm, height 10 cm).
    Exact radii ratio rx_bot/rx_top = 3/4 = 0.750; height H_cup = 2.55 * rx_top (PDF measured 2.55).
    Water height fraction h/10 = 0.56 (PDF measured 0.558), ellipse ratio ry/rx = 0.255.
    Clipped vector sinusoidal ripple water texture, white halo behind '3 cm', open-chevron arrows.
  Q07 (Figure 3 / 圖 3):
    Parallelepiped OADBECFG from exact parallel basis vectors measured on PDF p08:
    u = OA = (1.000, 0.000), v = OB = (0.207, 0.165), w = OC = (0.116, 0.437).
    All 12 edges solid; open-chevron vector arrows at A, B, C.
  Q09 (Figure 4 / 圖 4):
    Exact curve y = sqrt(x * sin(x)) for 0 <= x <= pi, vertical scale matched to PDF p10
    (h/pi = 0.382 vs exact 0.429 -> subtle y_scale = 0.89). Diagonal vector hatch lines.
  Q10 (Figure 5 / 圖 5):
    Isosceles triangle OAB with OA = OB, AB = 1, angle AOY = theta, angle YOB = 3*theta,
    AY = y = (1/4) sec^2(theta) exact! theta = 28.0 deg (PDF measured 28.19 deg).
  Q12 (Figure 6 / 圖 6):
    Acute scalene triangle ABC measured on PDF p13: A=(0,0), B=(1,0), C=(0.3067, 0.6065).
    Exact midpoint D=(0.5,0) with tick, exact centroid G=(A+B+C)/3=(0.4356,0.2022),
    exact circumcentre O=(0.5000,0.1279), both marked with 'x' matching PDF within 0.005.
  Q14_1 (Figure 7 / 圖 7):
    Gamma: y = k * x^(1/2) (part (a) proves p = 1/2), tangent at A(a, ka^p) through B(-a, 0).
    a = 1, k = 0.80, subtle visual aspect matching PDF p15; exact tangency slope k/(2*sqrt(a)).
  Q14_2 (Figure 8 / 圖 8):
    Equal-aspect exact geometry for part (b): a = 1, k = 2/sqrt(3), Gamma: y = k*sqrt(x),
    circle C centre (0, 5/sqrt(3)), radius 2, tangent to Gamma and tangent line through B(-1,0)
    at A(1, k). Shaded region bounded by x = 0, Gamma, and C with diagonal vector hatch lines.

Apply add_dse_hub_watermark.py separately AFTER §9.4 visual verification.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Arc, Circle, PathPatch
from matplotlib.path import Path as MplPath


plt.rcParams.update({
    "font.family": ["Times New Roman", "Microsoft JhengHei", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "M2_figs_svg" / "2012"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LW = 1.25
LW_THIN = 0.95
EN_FONT = ["Times New Roman", "DejaVu Serif"]
ZH_FONT = ["Microsoft JhengHei", "MingLiU", "DejaVu Sans"]


def new_fig(figsize, equal=True):
    fig, ax = plt.subplots(figsize=figsize)
    if equal:
        ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save_fig(fig, stem, pad=0.06):
    svg_path = OUT_DIR / f"{stem}.svg"
    png_path = OUT_DIR / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.name} + {png_path.name}")


def draw_caption(ax, x, y, lang, fig_num, fs=12.5):
    if lang == "en":
        ax.text(
            x, y, f"Figure {fig_num}",
            ha="center", va="top", fontsize=fs, fontweight="bold",
            fontfamily=EN_FONT, color="black",
        )
    else:
        ax.text(
            x, y, f"圖 {fig_num}",
            ha="center", va="top", fontsize=fs, fontweight="bold",
            fontfamily=ZH_FONT, color="black",
        )


def open_chevron(ax, tip, direction, length=0.14, half_angle_deg=26, lw=LW):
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


def double_arrow(ax, p1, p2, head_len=0.14, half_angle_deg=26, lw=LW_THIN):
    p1 = np.asarray(p1, dtype=float)
    p2 = np.asarray(p2, dtype=float)
    d = p2 - p1
    ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="black", lw=lw, solid_capstyle="round", zorder=5)
    open_chevron(ax, p1, -d, length=head_len, half_angle_deg=half_angle_deg, lw=lw)
    open_chevron(ax, p2, d, length=head_len, half_angle_deg=half_angle_deg, lw=lw)


def draw_ellipse_arc(ax, cx, cy, rx, ry, t0_deg, t1_deg, n=200, **kwargs):
    t = np.linspace(np.radians(t0_deg), np.radians(t1_deg), n)
    x = cx + rx * np.cos(t)
    y = cy + ry * np.sin(t)
    ax.plot(x, y, **kwargs)


def draw_dashed_line(ax, p1, p2, n_dashes=10, gap_ratio=0.45, lw=LW, zorder=3):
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


def draw_clipped_hatch(ax, poly_xy, angle_deg=45.0, spacing=0.10, lw=0.72, color="black", zorder=1):
    """Draw crisp parallel vector hatch lines strictly clipped to a closed polygon."""
    pts = np.asarray(poly_xy, dtype=float)
    path = MplPath(pts)
    patch = PathPatch(path, facecolor="none", edgecolor="none")
    ax.add_patch(patch)

    xmin, ymin = pts.min(axis=0)
    xmax, ymax = pts.max(axis=0)
    cx, cy = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
    diag = np.hypot(xmax - xmin, ymax - ymin)

    ang = np.radians(angle_deg)
    u = np.array([np.cos(ang), np.sin(ang)])       # along hatch line
    n = np.array([-np.sin(ang), np.cos(ang)])      # perpendicular

    n_half = int(np.ceil(diag / spacing)) + 1
    for k in range(-n_half, n_half + 1):
        origin = np.array([cx, cy]) + k * spacing * n
        p1 = origin - diag * u
        p2 = origin + diag * u
        line, = ax.plot(
            [p1[0], p2[0]], [p1[1], p2[1]],
            color=color, lw=lw, solid_capstyle="butt", zorder=zorder,
        )
        line.set_clip_path(patch)


def angle_arc(ax, center, p1, p2, r, lw=LW_THIN):
    a1 = np.degrees(np.arctan2(p1[1] - center[1], p1[0] - center[0])) % 360
    a2 = np.degrees(np.arctan2(p2[1] - center[1], p2[0] - center[0])) % 360
    ccw = (a2 - a1) % 360
    if ccw <= 180:
        t1, t2 = a1, a1 + ccw
    else:
        t1, t2 = a2, a2 + (360 - ccw)
    ax.add_patch(Arc(center, 2 * r, 2 * r, angle=0, theta1=t1, theta2=t2, lw=lw, color="black"))


# ---------------------------------------------------------------------------
# Q06_1 — Figure 1 / 圖 1: Frustum of a cone with dashed upper cone
# ---------------------------------------------------------------------------
def draw_q06_1(lang):
    R = 1.00
    r = 0.58
    H = 1.00
    apex_y = H * R / (R - r)  # exact similar triangles
    ell_ratio = 0.255
    ry_bot = ell_ratio * R
    ry_top = ell_ratio * r

    fig, ax = new_fig((3.45, 3.65))

    # Solid frustum slant edges
    ax.plot([-R, -r], [0.0, H], color="black", lw=LW, solid_capstyle="round", zorder=3)
    ax.plot([R, r], [0.0, H], color="black", lw=LW, solid_capstyle="round", zorder=3)

    # Dashed upper cone slant edges to apex
    draw_dashed_line(ax, [-r, H], [0.0, apex_y], n_dashes=12, gap_ratio=0.45, lw=LW)
    draw_dashed_line(ax, [r, H], [0.0, apex_y], n_dashes=12, gap_ratio=0.45, lw=LW)

    # Top ellipse (fully solid)
    draw_ellipse_arc(ax, 0.0, H, r, ry_top, 0, 360, color="black", lw=LW, zorder=4)

    # Bottom ellipse (front solid, back dashed)
    draw_ellipse_arc(ax, 0.0, 0.0, R, ry_bot, 180, 360, color="black", lw=LW, zorder=4)
    draw_ellipse_arc(
        ax, 0.0, 0.0, R, ry_bot, 0, 180,
        color="black", lw=LW, dashes=(4.8, 3.2), zorder=2,
    )

    # Dashed height H, top radius r, bottom radius R
    draw_dashed_line(ax, [0.0, 0.0], [0.0, H], n_dashes=8, gap_ratio=0.42, lw=LW)
    draw_dashed_line(ax, [0.0, H], [r, H], n_dashes=5, gap_ratio=0.42, lw=LW)
    draw_dashed_line(ax, [0.0, 0.0], [R, 0.0], n_dashes=8, gap_ratio=0.42, lw=LW)

    # Labels (cleanly inside each ellipse with zero line overlap)
    ax.text(-0.075, 0.48 * H, "$H$", fontsize=12.5, ha="right", va="center")
    ax.text(
        0.42 * r, H - 0.028, "$r$", fontsize=11.0, ha="center", va="top",
        zorder=5, bbox=dict(facecolor="white", edgecolor="none", pad=0.25),
    )
    ax.text(0.32 * R, 0.035, "$R$", fontsize=11.5, ha="center", va="bottom", zorder=5)

    draw_caption(ax, 0.0, -ry_bot - 0.13, lang, 1)

    # Extra bottom-right space for watermark
    ax.set_xlim(-1.26, 1.48)
    ax.set_ylim(-0.72, apex_y + 0.14)
    save_fig(fig, f"M2_2012_{lang}_Q06_1")


# ---------------------------------------------------------------------------
# Q06_2 — Figure 2 / 圖 2: Inverted frustum glass with water
# ---------------------------------------------------------------------------
def draw_q06_2(lang):
    rx_top = 1.00
    rx_bot = 0.75              # exact 3/4 ratio (3 cm vs 4 cm)
    H = 2.55                   # PDF-measured H / rx_top
    h_frac = 0.56              # PDF-measured liquid depth ratio (h/10 ≈ 0.558)
    h_w = h_frac * H
    rx_w = rx_bot + h_frac * (rx_top - rx_bot)
    ell_ratio = 0.270
    ry_top = ell_ratio * rx_top
    ry_bot = ell_ratio * rx_bot
    ry_w = ell_ratio * rx_w

    fig, ax = new_fig((4.65, 3.85))

    # Liquid clipping polygon: top arc of water surface + walls + bottom arc
    t_top = np.linspace(0.0, np.pi, 160)
    t_bot = np.linspace(np.pi, 2.0 * np.pi, 160)
    liq_poly = np.vstack([
        np.column_stack([rx_w * np.cos(t_top), h_w + ry_w * np.sin(t_top)]),
        np.column_stack([rx_bot * np.cos(t_bot), ry_bot * np.sin(t_bot)]),
    ])
    liq_path = MplPath(liq_poly)
    liq_patch = PathPatch(liq_path, facecolor="none", edgecolor="none")
    ax.add_patch(liq_patch)

    # Subtle authentic vector wavy/ripple pattern matching HKEAA water shading
    y_rows = np.arange(-ry_bot + 0.03, h_w + ry_w - 0.02, 0.105)
    xs = np.linspace(-rx_w - 0.05, rx_w + 0.05, 220)
    wl = 0.24  # ripple wavelength
    amp = 0.019
    for idx, y0 in enumerate(y_rows):
        phase = 0.5 * np.pi if (idx % 2 == 1) else 0.0
        ys = y0 + amp * np.sin(2.0 * np.pi * xs / wl + phase)
        line, = ax.plot(
            xs, ys, color="black", lw=0.88,
            dashes=(3.0, 2.2), zorder=1,
        )
        line.set_clip_path(liq_patch)

    # Glass walls (solid)
    ax.plot([-rx_bot, -rx_top], [0.0, H], color="black", lw=LW, solid_capstyle="round", zorder=4)
    ax.plot([rx_bot, rx_top], [0.0, H], color="black", lw=LW, solid_capstyle="round", zorder=4)

    # Top rim ellipse (solid)
    draw_ellipse_arc(ax, 0.0, H, rx_top, ry_top, 0, 360, color="black", lw=LW, zorder=4)

    # Water surface ellipse (full dashed matching PDF)
    draw_ellipse_arc(
        ax, 0.0, h_w, rx_w, ry_w, 0, 360,
        color="black", lw=LW, dashes=(4.6, 2.8), zorder=4,
    )

    # Bottom ellipse (front solid, back dashed)
    draw_ellipse_arc(ax, 0.0, 0.0, rx_bot, ry_bot, 180, 360, color="black", lw=LW, zorder=4)
    draw_ellipse_arc(
        ax, 0.0, 0.0, rx_bot, ry_bot, 0, 180,
        color="black", lw=LW, dashes=(4.6, 2.8), zorder=3,
    )

    # Dimension arrows (open chevrons matching PDF)
    double_arrow(ax, [0.0, H], [rx_top, H], head_len=0.14, half_angle_deg=25, lw=LW_THIN)
    double_arrow(ax, [0.0, 0.0], [rx_bot, 0.0], head_len=0.14, half_angle_deg=25, lw=LW_THIN)
    double_arrow(ax, [-1.14, 0.0], [-1.14, h_w], head_len=0.16, half_angle_deg=24, lw=LW_THIN)
    double_arrow(ax, [1.22, 0.0], [1.22, H], head_len=0.16, half_angle_deg=24, lw=LW_THIN)

    # Dimension labels (Times New Roman for 'cm' and numerals, STIX italic for 'h')
    ax.text(
        0.50 * rx_top, H + 0.042, "4 cm",
        fontsize=11.0, ha="center", va="bottom", fontfamily=EN_FONT, zorder=6,
    )
    ax.text(
        0.48 * rx_bot, 0.040, "3 cm",
        fontsize=10.5, ha="center", va="bottom", fontfamily=EN_FONT, zorder=6,
        bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.95),
    )
    ax.text(
        -1.26, 0.50 * h_w, "$h$ cm",
        fontsize=12.0, ha="right", va="center", fontfamily=EN_FONT,
    )
    ax.text(
        1.34, 0.50 * H, "10 cm",
        fontsize=12.0, ha="left", va="center", fontfamily=EN_FONT,
    )

    draw_caption(ax, 0.0, -ry_bot - 0.17, lang, 2)

    ax.set_xlim(-2.00, 2.20)
    ax.set_ylim(-0.76, H + ry_top + 0.14)
    save_fig(fig, f"M2_2012_{lang}_Q06_2")


# ---------------------------------------------------------------------------
# Q07 — Figure 3 / 圖 3: Parallelepiped OADBECFG
# ---------------------------------------------------------------------------
def draw_q07(lang):
    u = np.array([1.000, 0.000])
    v = np.array([0.207, 0.165])
    w = np.array([0.116, 0.437])

    O = np.array([0.0, 0.0])
    A = u
    B = v
    D = u + v
    C = w
    F = u + w
    E = v + w
    G = u + v + w

    fig, ax = new_fig((5.3, 3.25))

    edges = [
        (O, A), (O, B), (O, C),
        (A, D), (B, D),
        (C, F), (C, E), (F, G), (E, G),
        (A, F), (B, E), (D, G),
    ]
    for p1, p2 in edges:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="black", lw=LW, solid_capstyle="round")

    # Vector arrows at A, B, C pointing away from O (open chevrons)
    open_chevron(ax, A, u, length=0.055, half_angle_deg=28, lw=LW)
    open_chevron(ax, B, v, length=0.052, half_angle_deg=28, lw=LW)
    open_chevron(ax, C, w, length=0.052, half_angle_deg=28, lw=LW)

    fs = 12.5
    ax.text(O[0] - 0.015, O[1] - 0.008, "$O$", fontsize=fs, ha="right", va="top")
    ax.text(A[0] + 0.004, A[1] - 0.022, "$A$", fontsize=fs, ha="left", va="top")
    ax.text(B[0] - 0.004, B[1] - 0.028, "$B$", fontsize=fs, ha="center", va="top")
    ax.text(D[0] + 0.022, D[1] - 0.006, "$D$", fontsize=fs, ha="left", va="center")
    ax.text(C[0] - 0.020, C[1] + 0.004, "$C$", fontsize=fs, ha="right", va="center")
    ax.text(E[0] - 0.018, E[1] + 0.016, "$E$", fontsize=fs, ha="right", va="bottom")
    ax.text(F[0] + 0.016, F[1] - 0.022, "$F$", fontsize=fs, ha="left", va="top")
    ax.text(G[0] + 0.018, G[1] + 0.014, "$G$", fontsize=fs, ha="left", va="bottom")

    draw_caption(ax, 0.5 * (O[0] + G[0]), -0.10, lang, 3)

    ax.set_xlim(-0.14, 1.50)
    ax.set_ylim(-0.27, 0.72)
    save_fig(fig, f"M2_2012_{lang}_Q07")


# ---------------------------------------------------------------------------
# Q09 — Figure 4 / 圖 4: Area under y = sqrt(x sin x) for 0 <= x <= pi
# ---------------------------------------------------------------------------
def draw_q09(lang):
    xs = np.linspace(0.0, np.pi, 500)
    ys_raw = np.sqrt(np.maximum(0.0, xs * np.sin(xs)))
    y_scale = 0.89   # matches PDF h/pi = 0.382 (exact math max/pi = 0.429)
    ys = ys_raw * y_scale

    fig, ax = new_fig((4.8, 2.75))

    # Diagonal vector hatch strictly inside curve and x-axis
    poly = np.vstack([
        np.column_stack([xs, ys]),
        [[np.pi, 0.0], [0.0, 0.0]],
    ])
    draw_clipped_hatch(ax, poly, angle_deg=47.0, spacing=0.048, lw=0.66)

    # Curve outline
    ax.plot(xs, ys, color="black", lw=LW, solid_capstyle="round", zorder=3)

    # Axes with open chevron arrows
    x_min, x_max = -0.36, np.pi + 0.38
    y_min, y_max = -0.20, 1.40
    ax.plot([x_min, x_max], [0.0, 0.0], color="black", lw=LW, zorder=4)
    ax.plot([0.0, 0.0], [y_min, y_max], color="black", lw=LW, zorder=4)
    open_chevron(ax, [x_max, 0.0], [1, 0], length=0.14, half_angle_deg=24, lw=LW)
    open_chevron(ax, [0.0, y_max], [0, 1], length=0.14, half_angle_deg=24, lw=LW)

    # Labels
    ax.text(x_max + 0.05, 0.0, "$x$", fontsize=12.5, ha="left", va="center")
    ax.text(-0.07, y_max - 0.01, "$y$", fontsize=12.5, ha="right", va="center")
    ax.text(-0.06, -0.06, "$O$", fontsize=12.5, ha="right", va="top")
    ax.text(np.pi, -0.075, "$\\pi$", fontsize=12.5, ha="center", va="top")
    ax.text(0.11, 1.07, "$y = \\sqrt{x\\sin x}$", fontsize=11.5, ha="left", va="bottom")

    draw_caption(ax, 0.5 * np.pi, -0.29, lang, 4)

    ax.set_xlim(-0.52, np.pi + 0.65)
    ax.set_ylim(-0.56, 1.50)
    save_fig(fig, f"M2_2012_{lang}_Q09")


# ---------------------------------------------------------------------------
# Q10 — Figure 5 / 圖 5: Isosceles triangle OAB with angles theta and 3*theta
# ---------------------------------------------------------------------------
def draw_q10(lang):
    theta_deg = 28.0  # PDF measured 28.19 deg
    th = np.radians(theta_deg)
    A = np.array([0.0, 0.0])
    B = np.array([1.0, 0.0])
    O = np.array([0.5, 0.5 / np.tan(2.0 * th)])
    # Exact AY = (1/4) sec^2(theta)
    Y = np.array([0.25 / (np.cos(th) ** 2), 0.0])

    fig, ax = new_fig((5.1, 2.65))

    for p1, p2 in ((O, A), (O, B), (A, B), (O, Y)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="black", lw=LW, solid_capstyle="round")

    # Angle arcs matching PDF: smaller radius for theta, slightly larger for 3*theta
    r_th = 0.088
    r_3th = 0.070
    angle_arc(ax, O, A, Y, r_th, lw=LW_THIN)
    angle_arc(ax, O, Y, B, r_3th, lw=LW_THIN)

    fs = 12.5
    ax.text(O[0] + 0.008, O[1] + 0.015, "$O$", fontsize=fs, ha="center", va="bottom")
    ax.text(A[0] - 0.012, A[1] - 0.018, "$A$", fontsize=fs, ha="right", va="top")
    ax.text(Y[0], Y[1] - 0.020, "$Y$", fontsize=fs, ha="center", va="top")
    ax.text(B[0] + 0.012, B[1] - 0.018, "$B$", fontsize=fs, ha="left", va="top")

    # theta and 3*theta label placement along bisectors
    ang_A = np.arctan2(A[1] - O[1], A[0] - O[0])
    ang_Y = np.arctan2(Y[1] - O[1], Y[0] - O[0])
    ang_B = np.arctan2(B[1] - O[1], B[0] - O[0])
    mid1 = 0.5 * (ang_A + ang_Y)
    mid2 = 0.5 * (ang_Y + ang_B)
    p_th = O + 0.132 * np.array([np.cos(mid1), np.sin(mid1)])
    p_3th = O + 0.126 * np.array([np.cos(mid2), np.sin(mid2)])
    ax.text(p_th[0], p_th[1], "$\\theta$", fontsize=12.0, ha="center", va="center")
    ax.text(p_3th[0], p_3th[1], "$3\\theta$", fontsize=12.0, ha="center", va="center")

    draw_caption(ax, 0.50, -0.075, lang, 5)

    ax.set_xlim(-0.10, 1.12)
    ax.set_ylim(-0.22, O[1] + 0.10)
    save_fig(fig, f"M2_2012_{lang}_Q10")


# ---------------------------------------------------------------------------
# Q12 — Figure 6 / 圖 6: Acute scalene triangle ABC with D, G, O
# ---------------------------------------------------------------------------
def draw_q12(lang):
    A = np.array([0.0, 0.0])
    B = np.array([1.0, 0.0])
    C = np.array([0.3067, 0.6065])

    D = 0.5 * (A + B)
    G = (A + B + C) / 3.0
    O = np.array([0.5, (C[0] ** 2 + C[1] ** 2 - C[0]) / (2.0 * C[1])])

    fig, ax = new_fig((4.8, 3.65))

    for p1, p2 in ((A, B), (B, C), (C, A)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="black", lw=LW, solid_capstyle="round")

    # Midpoint tick at D on AB
    tick = 0.014
    ax.plot([D[0], D[0]], [D[1] - tick, D[1] + tick], color="black", lw=LW_THIN)

    # Small 'x' crosses at centroid G and circumcentre O
    cross = 0.0095
    for P in (G, O):
        ax.plot([P[0] - cross, P[0] + cross], [P[1] - cross, P[1] + cross], color="black", lw=LW_THIN)
        ax.plot([P[0] - cross, P[0] + cross], [P[1] + cross, P[1] - cross], color="black", lw=LW_THIN)

    fs = 12.5
    ax.text(A[0] - 0.014, A[1] - 0.010, "$A$", fontsize=fs, ha="right", va="top")
    ax.text(B[0] + 0.014, B[1] - 0.010, "$B$", fontsize=fs, ha="left", va="top")
    ax.text(C[0], C[1] + 0.018, "$C$", fontsize=fs, ha="center", va="bottom")
    ax.text(D[0], D[1] - 0.032, "$D$", fontsize=fs, ha="center", va="top")
    ax.text(G[0] + 0.014, G[1] + 0.012, "$G$", fontsize=fs, ha="left", va="bottom")
    ax.text(O[0] + 0.016, O[1] + 0.010, "$O$", fontsize=fs, ha="left", va="bottom")

    draw_caption(ax, 0.50, -0.105, lang, 6)

    ax.set_xlim(-0.10, 1.13)
    ax.set_ylim(-0.22, C[1] + 0.11)
    save_fig(fig, f"M2_2012_{lang}_Q12")


# ---------------------------------------------------------------------------
# Q14_1 — Figure 7 / 圖 7: Gamma: y = k x^p with tangent at A(a, ka^p) through B(-a, 0)
# ---------------------------------------------------------------------------
def draw_q14_1(lang):
    a = 1.0
    k = 1.00   # p = 1/2 proved in part (a); matches visual curve & tangent slope on PDF p15
    x_curve_max = 4.65
    xs = np.linspace(0.0, x_curve_max, 500)
    ys = k * np.sqrt(xs)

    A = np.array([a, k * np.sqrt(a)])
    B = np.array([-a, 0.0])
    slope = k / (2.0 * np.sqrt(a))
    xt1, xt2 = -1.62, 4.55
    yt1 = slope * (xt1 + a)
    yt2 = slope * (xt2 + a)

    fig, ax = new_fig((5.0, 3.45), equal=True)

    # Curve Gamma and tangent line
    ax.plot(xs, ys, color="black", lw=LW, solid_capstyle="round", zorder=3)
    ax.plot([xt1, xt2], [yt1, yt2], color="black", lw=LW, solid_capstyle="round", zorder=3)

    # Axes with open chevron arrows
    x_min, x_max = -2.35, 5.05
    y_min, y_max = -0.58, 3.05
    ax.plot([x_min, x_max], [0.0, 0.0], color="black", lw=LW, zorder=4)
    ax.plot([0.0, 0.0], [y_min, y_max], color="black", lw=LW, zorder=4)
    open_chevron(ax, [x_max, 0.0], [1, 0], length=0.22, half_angle_deg=24, lw=LW)
    open_chevron(ax, [0.0, y_max], [0, 1], length=0.22, half_angle_deg=24, lw=LW)

    ax.text(x_max + 0.08, 0.0, "$x$", fontsize=12.5, ha="left", va="center")
    ax.text(0.14, y_max - 0.04, "$y$", fontsize=12.5, ha="left", va="center")
    ax.text(-0.10, -0.11, "$O$", fontsize=12.0, ha="right", va="top")
    ax.text(B[0] - 0.08, 0.14, "$B(-a, 0)$", fontsize=11.5, ha="right", va="bottom")
    ax.text(A[0] + 0.12, A[1] - 0.14, "$A(a, ka^p)$", fontsize=11.5, ha="left", va="top")
    ax.text(4.35, k * np.sqrt(4.35) - 0.18, "$\\Gamma$", fontsize=12.0, ha="center", va="top")

    draw_caption(ax, 1.35, -0.78, lang, 7)

    ax.set_xlim(-2.55, 5.45)
    ax.set_ylim(-1.26, 3.22)
    save_fig(fig, f"M2_2012_{lang}_Q14_1")


# ---------------------------------------------------------------------------
# Q14_2 — Figure 8 / 圖 8: Circle C tangent to Gamma at A(1, k) and shaded region
# ---------------------------------------------------------------------------
def draw_q14_2(lang):
    k = 2.0 / np.sqrt(3.0)     # exact: 2*sqrt(3)/3 ≈ 1.15470
    y_c = 5.0 / np.sqrt(3.0)   # exact: 5*sqrt(3)/3 ≈ 2.88675
    r_c = 2.0

    A = np.array([1.0, k])
    B = np.array([-1.0, 0.0])

    # Shaded region bounded by x = 0, Gamma: y = k*sqrt(x), and lower arc of C
    xs_fill = np.linspace(0.0, 1.0, 200)
    y_gam = k * np.sqrt(xs_fill)
    y_cir = y_c - np.sqrt(np.maximum(0.0, r_c ** 2 - xs_fill ** 2))
    poly = np.vstack([
        np.column_stack([xs_fill, y_gam]),
        np.column_stack([xs_fill[::-1], y_cir[::-1]]),
    ])

    fig, ax = new_fig((5.3, 4.70), equal=True)

    # Diagonal hatch in shaded region
    draw_clipped_hatch(ax, poly, angle_deg=34.0, spacing=0.056, lw=0.66, zorder=1)

    # Circle C
    circ = Circle((0.0, y_c), r_c, facecolor="none", edgecolor="black", lw=LW, zorder=3)
    ax.add_patch(circ)

    # Curve Gamma: y = k*sqrt(x)
    xs_g = np.linspace(0.0, 4.25, 500)
    ax.plot(xs_g, k * np.sqrt(xs_g), color="black", lw=LW, solid_capstyle="round", zorder=3)

    # Tangent line at A passing through B(-1, 0): slope = k/2
    slope = 0.5 * k
    xt1, xt2 = -1.78, 4.25
    ax.plot([xt1, xt2], [slope * (xt1 + 1.0), slope * (xt2 + 1.0)], color="black", lw=LW, zorder=3)

    # Axes with open chevron arrows
    x_min, x_max = -2.35, 5.35
    y_min, y_max = -0.58, 5.45
    ax.plot([x_min, x_max], [0.0, 0.0], color="black", lw=LW, zorder=4)
    ax.plot([0.0, 0.0], [y_min, y_max], color="black", lw=LW, zorder=4)
    open_chevron(ax, [x_max, 0.0], [1, 0], length=0.28, half_angle_deg=24, lw=LW)
    open_chevron(ax, [0.0, y_max], [0, 1], length=0.28, half_angle_deg=24, lw=LW)

    ax.text(x_max + 0.12, 0.0, "$x$", fontsize=12.5, ha="left", va="center")
    ax.text(0.18, y_max - 0.08, "$y$", fontsize=12.5, ha="left", va="center")
    ax.text(-0.12, -0.13, "$O$", fontsize=12.0, ha="right", va="top")
    ax.text(B[0] - 0.10, 0.14, "$B(-1, 0)$", fontsize=11.5, ha="right", va="bottom")
    ax.text(A[0] + 0.18, A[1] - 0.14, "$A(1, k)$", fontsize=11.5, ha="left", va="top")
    ax.text(4.10, k * np.sqrt(4.10) - 0.22, "$\\Gamma$", fontsize=12.0, ha="center", va="top")
    ax.text(1.52, y_c + 1.48, "$C$", fontsize=12.0, ha="left", va="bottom")

    draw_caption(ax, 1.40, -0.82, lang, 8)

    ax.set_xlim(-2.55, 5.95)
    ax.set_ylim(-1.68, 5.75)
    save_fig(fig, f"M2_2012_{lang}_Q14_2")


def main():
    draw_fns = [
        draw_q06_1,
        draw_q06_2,
        draw_q07,
        draw_q09,
        draw_q10,
        draw_q12,
        draw_q14_1,
        draw_q14_2,
    ]
    for fn in draw_fns:
        for lang in ("en", "zh"):
            fn(lang)
    print(f"done -> {OUT_DIR}")


if __name__ == "__main__":
    main()
