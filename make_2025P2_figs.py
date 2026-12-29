# -*- coding: utf-8 -*-
"""2025 DSE Maths Core Paper 2 (ZH & EN) — Vector Redraws (SVG + 200dpi PNG).

Usage:
    python make_2025P2_figs.py

Outputs clean unwatermarked base vector figures to:
    docs/2025P2_zh_figs_svg/2025P2_zh_Q<NN>.{svg,png}
    docs/2025P2_figs_svg/2025P2_en_Q<NN>.{svg,png}

Verified figure list (identical in both 2025_Core_P2_ZH.pdf and 2025_Core_P2_EN.pdf):
    9 figures: Q14, Q17, Q18, Q19, Q21, Q22, Q23, Q29, Q38.
    (Q20 has NO figure in either official PDF; Q28 is a 2-row data table.)

Geometry basis (measured from 250dpi PDF renders + exact mathematical constraints):
  Q14 (p05): Line L (px + qy = 7) with y-int = 1.17, x-int = 0.81, open-chevron axes.
  Q17 (p06): Parallelogram ABCD (W/H=1.723, slant dx/H=0.245), exact ratios:
             AE:EB = 1:3, AF:FD = 2:3, DG:GC = 2:1, H = EG ∩ BC.
  Q18 (p07): △WXY with horizontal base WY, Z on WY, vertical XZ (no right-angle mark).
             PDF-measured proportions: WZ/WY = 0.337, H/WY = 0.613.
  Q19 (p07): Exact unit square ABCD, exact rhombus CDEF with F on AC produced,
             BG // AC with G = DF ∩ BG (exact DF = FG).
  Q21 (p08): Rectangle ABCD (W/H=1.130), point E inside with exact ∠AED = 90°
             (x_E = 0.643·W, y_E = sqrt((W/2)^2 - (x_E - W/2)^2)). No right-angle mark.
  Q22 (p08): Circle RSTUV with exact cyclic angles matching PDF constraints:
             RT // VU, RT bisects ∠SRU, ∠RTS = ∠URV = 33° (arcs RS=UV=66°, ST=TU=VR=76°).
             Positioned at θ_R=22°, θ_V=98°, θ_U=164°, θ_T=240°, θ_S=316°.
             Single angle arc at ∠RUT.
  Q23 (p08): Quadrilateral ABCD with vertical AC, horizontal CD and AB,
             exact ∠ACD = ∠BAC = 90° and ∠ABC + ∠ADC = 90° (DC/AC=0.880, AB/AC=1.136).
             No right-angle marks.
  Q29 (p10): Bar chart (books read 3..7, frequencies 4, 8, 6, 2, 2), 45° diagonal hatch,
             left+bottom+right spines, dotted horizontal gridlines at 2, 4, 6, 8.
             Separate ZH ('教師人數' vertical stacked / '閱書數目') and EN labels.
  Q38 (p13): Circle ABCD with exact diameter AC, ∠BEC = 96°, ∠CDT = 41° (exact ∠CDE = 47°).
             θ_A=145°, θ_C=325°, θ_D=47°, θ_B=231°. Tangent DT to lower-right only.
             Single angle arc at ∠CDE.

Note on watermarking:
  Outputs clean unwatermarked base assets for side-by-side visual verification.
  Apply add_dse_hub_watermark.py separately afterwards.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Arc, Rectangle


plt.rcParams.update({
    "font.family": ["STIXGeneral", "Times New Roman", "Microsoft JhengHei", "DejaVu Sans"],
    "mathtext.fontset": "stix",
    "font.size": 13,
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_ZH = SCRIPT_DIR / "docs" / "2025P2_zh_figs_svg"
OUT_EN = SCRIPT_DIR / "docs" / "2025P2_figs_svg"
OUT_ZH.mkdir(parents=True, exist_ok=True)
OUT_EN.mkdir(parents=True, exist_ok=True)

LW = 1.25
LW_THIN = 0.90
ZH_FONT = "Microsoft JhengHei"


def newfig(w, h, equal=True):
    fig, ax = plt.subplots(figsize=(w, h))
    if equal:
        ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save_to(fig, out_dir: Path, stem: str, pad=0.06, close=True):
    svg_path = out_dir / f"{stem}.svg"
    png_path = out_dir / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    if close:
        plt.close(fig)
    print(f"saved {svg_path.relative_to(SCRIPT_DIR)} + .png")


def save_both(draw_fn, qnum: str, pad=0.06):
    fig = draw_fn()
    save_to(fig, OUT_ZH, f"2025P2_zh_{qnum}", pad=pad, close=False)
    save_to(fig, OUT_EN, f"2025P2_en_{qnum}", pad=pad, close=True)


def lbl(ax, x, y, s, fs=13.5, ha="center", va="center", **kw):
    ax.text(x, y, s, fontsize=fs, ha=ha, va=va, color="black", **kw)


def seg(ax, p1, p2, lw=LW, ls="-"):
    ax.plot(
        [p1[0], p2[0]], [p1[1], p2[1]],
        color="black", lw=lw, linestyle=ls,
        solid_capstyle="round", solid_joinstyle="round",
    )


def line_intersect(p1, p2, p3, p4):
    d1 = np.asarray(p2, float) - np.asarray(p1, float)
    d2 = np.asarray(p4, float) - np.asarray(p3, float)
    M = np.column_stack([d1, -d2])
    t = np.linalg.solve(M, np.asarray(p3, float) - np.asarray(p1, float))
    return np.asarray(p1, float) + t[0] * d1


def open_chevron(ax, tip, direction, length=0.065, half_angle_deg=26, lw=LW):
    u = np.asarray(direction, float)
    u = u / np.linalg.norm(u)
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    back = -u * length
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    ax.plot([tip[0] + v1[0], tip[0], tip[0] + v2[0]],
            [tip[1] + v1[1], tip[1], tip[1] + v2[1]],
            color="black", lw=lw, solid_capstyle="round", solid_joinstyle="round")


def angle_arc(ax, vertex, p1, p2, radius=0.14, lw=LW_THIN):
    v1 = np.asarray(p1, float) - np.asarray(vertex, float)
    v2 = np.asarray(p2, float) - np.asarray(vertex, float)
    a1 = np.degrees(np.arctan2(v1[1], v1[0])) % 360.0
    a2 = np.degrees(np.arctan2(v2[1], v2[0])) % 360.0
    diff = (a2 - a1) % 360.0
    if diff > 180.0:
        a1, a2 = a2, a1
        diff = 360.0 - diff
    arc = Arc(
        vertex, 2 * radius, 2 * radius,
        angle=0, theta1=a1, theta2=a1 + diff,
        color="black", lw=lw,
    )
    ax.add_patch(arc)


def draw_q14():
    """Q14 — Straight line L (px + qy = 7) with y-int=1.17, x-int=0.81."""
    fig, ax = newfig(3.8, 4.1)

    # Axes
    x_min, x_max = -0.19, 1.18
    y_min, y_max = -0.17, 1.43
    seg(ax, (x_min, 0), (x_max, 0))
    seg(ax, (0, y_min), (0, y_max))
    open_chevron(ax, (x_max, 0), (1, 0), length=0.068, half_angle_deg=26)
    open_chevron(ax, (0, y_max), (0, 1), length=0.068, half_angle_deg=26)

    # Unit ticks at 1
    tl = 0.032
    seg(ax, (1.0, -tl), (1.0, tl), lw=1.1)
    seg(ax, (-tl, 1.0), (tl, 1.0), lw=1.1)

    # Line L: y = 1.172 * (1 - x / 0.811)
    y_int = 1.172
    x_int = 0.811
    xs = np.array([-0.073, 0.909])
    ys = y_int * (1.0 - xs / x_int)
    seg(ax, (xs[0], ys[0]), (xs[1], ys[1]), lw=1.3)

    # Labels
    lbl(ax, -0.045, -0.045, "$O$", fs=13, ha="right", va="top")
    lbl(ax, x_max + 0.025, 0.0, "$x$", fs=13.5, ha="left", va="center")
    lbl(ax, -0.03, y_max + 0.005, "$y$", fs=13.5, ha="right", va="top")
    lbl(ax, 1.0, -0.055, "$1$", fs=13, ha="center", va="top")
    lbl(ax, -0.055, 1.0, "$1$", fs=13, ha="right", va="center")
    lbl(ax, xs[0] - 0.02, ys[0] + 0.02, "$L$", fs=13.5, ha="right", va="bottom")

    # Generous bottom-right margin for watermark
    ax.set_xlim(-0.28, 1.38)
    ax.set_ylim(-0.34, 1.50)
    return fig


def draw_q17():
    """Q17 — Parallelogram ABCD, ratios AE:EB=1:3, AF:FD=2:3, DG:GC=2:1, H=EG∩BC."""
    W, H_p, dx = 1.723, 1.000, 0.245
    A = np.array([0.0, 0.0])
    B = np.array([W, 0.0])
    D = np.array([dx, H_p])
    C = np.array([W + dx, H_p])

    E = A + 0.25 * (B - A)        # BE = 3AE
    F = A + (2.0 / 5.0) * (D - A) # 2DF = 3AF
    G = D + (2.0 / 3.0) * (C - D) # DG = 2CG
    H = line_intersect(E, G, B, C)

    fig, ax = newfig(4.8, 4.5)
    for p1, p2 in ((A, B), (B, H), (A, D), (D, C), (F, E), (E, H)):
        seg(ax, p1, p2)

    lbl(ax, A[0] - 0.03, A[1] - 0.04, "$A$", ha="right", va="top")
    lbl(ax, E[0], E[1] - 0.05, "$E$", ha="center", va="top")
    lbl(ax, B[0] + 0.03, B[1] - 0.04, "$B$", ha="left", va="top")
    lbl(ax, F[0] - 0.04, F[1] + 0.01, "$F$", ha="right", va="center")
    lbl(ax, D[0] - 0.03, D[1] + 0.03, "$D$", ha="right", va="bottom")
    lbl(ax, G[0] - 0.03, G[1] + 0.04, "$G$", ha="right", va="bottom")
    lbl(ax, C[0] + 0.045, C[1] - 0.005, "$C$", ha="left", va="center")
    lbl(ax, H[0] + 0.02, H[1] + 0.04, "$H$", ha="center", va="bottom")

    ax.set_xlim(-0.20, H[0] + 0.28)
    ax.set_ylim(-0.28, H[1] + 0.22)
    return fig


def draw_q18():
    """Q18 — △WXY with horizontal base WY, Z on WY, vertical XZ (no right-angle mark)."""
    W = np.array([0.0, 0.0])
    Y = np.array([1.0, 0.0])
    Z = np.array([0.337, 0.0])
    X = np.array([0.337, 0.613])

    fig, ax = newfig(4.8, 3.2)
    for p1, p2 in ((W, Y), (W, X), (X, Y), (X, Z)):
        seg(ax, p1, p2)

    lbl(ax, W[0] - 0.015, W[1] - 0.032, "$W$", ha="center", va="top")
    lbl(ax, Z[0], Z[1] - 0.032, "$Z$", ha="center", va="top")
    lbl(ax, Y[0] + 0.015, Y[1] - 0.032, "$Y$", ha="center", va="top")
    lbl(ax, X[0], X[1] + 0.028, "$X$", ha="center", va="bottom")

    ax.set_xlim(-0.10, 1.14)
    ax.set_ylim(-0.18, 0.72)
    return fig


def draw_q19():
    """Q19 — Exact square ABCD, rhombus CDEF (F on AC produced), BG // AC, G=DF∩BG."""
    B = np.array([0.0, 0.0])
    A = np.array([1.0, 0.0])
    C = np.array([0.0, 1.0])
    D = np.array([1.0, 1.0])

    u_AC = np.array([-1.0, 1.0]) / np.sqrt(2.0)
    F = C + u_AC              # exact CF = CD = 1 along AC produced
    E = F + np.array([1.0, 0.0])  # exact rhombus CDEF
    # BG // AC passes through B=(0,0) with direction u_AC
    G = line_intersect(D, F, B, B + u_AC)

    fig, ax = newfig(5.5, 4.1)
    for p1, p2 in (
        (B, A), (A, D), (D, C), (C, B),
        (A, C), (C, F), (F, E), (E, D),
        (D, F), (F, G), (B, F), (B, G),
    ):
        seg(ax, p1, p2)

    lbl(ax, B[0], B[1] - 0.08, "$B$", ha="center", va="top")
    lbl(ax, A[0], A[1] - 0.08, "$A$", ha="center", va="top")
    lbl(ax, C[0] + 0.07, C[1] + 0.06, "$C$", ha="left", va="bottom")
    lbl(ax, D[0] + 0.07, D[1], "$D$", ha="left", va="center")
    lbl(ax, E[0], E[1] + 0.07, "$E$", ha="center", va="bottom")
    lbl(ax, F[0] + 0.02, F[1] + 0.08, "$F$", ha="center", va="bottom")
    lbl(ax, G[0] - 0.07, G[1] + 0.05, "$G$", ha="right", va="bottom")

    ax.set_xlim(G[0] - 0.30, A[0] + 0.34)
    ax.set_ylim(-0.38, G[1] + 0.25)
    return fig


def draw_q21():
    """Q21 — Rectangle ABCD (W/H=1.130), E inside with exact ∠AED = 90°."""
    W, H_r = 1.130, 1.000
    A = np.array([0.0, 0.0])
    D = np.array([W, 0.0])
    B = np.array([0.0, H_r])
    C = np.array([W, H_r])

    xE = 0.643 * W
    # Exact semicircle on diameter AD
    yE = np.sqrt((W / 2.0) ** 2 - (xE - W / 2.0) ** 2)
    E = np.array([xE, yE])

    fig, ax = newfig(4.2, 3.8)
    for p1, p2 in ((A, B), (B, C), (C, D), (D, A), (A, E), (D, E)):
        seg(ax, p1, p2)

    lbl(ax, A[0] - 0.025, A[1] - 0.025, "$A$", ha="right", va="top")
    lbl(ax, D[0] + 0.025, D[1] - 0.025, "$D$", ha="left", va="top")
    lbl(ax, B[0] - 0.025, B[1] + 0.025, "$B$", ha="right", va="bottom")
    lbl(ax, C[0] + 0.025, C[1] + 0.025, "$C$", ha="left", va="bottom")
    lbl(ax, E[0] - 0.02, E[1] + 0.045, "$E$", ha="center", va="bottom")

    ax.set_xlim(-0.16, W + 0.20)
    ax.set_ylim(-0.20, H_r + 0.14)
    return fig


def _circle_pt(deg, r=1.0):
    t = np.radians(deg)
    return np.array([r * np.cos(t), r * np.sin(t)])


def draw_q22():
    """Q22 — Cyclic pentagon RSTUV (exact RT//VU, RT bisects ∠SRU, ∠RTS=∠URV=33°)."""
    # Exact arcs: RS=66°, ST=76°, TU=76°, UV=66°, VR=76° (sum=360°)
    ang_R = 22.0
    ang_V = ang_R + 76.0   # 98°
    ang_U = ang_V + 66.0   # 164°
    ang_T = ang_U + 76.0   # 240°
    ang_S = ang_T + 76.0   # 316°

    R = _circle_pt(ang_R)
    S = _circle_pt(ang_S)
    T = _circle_pt(ang_T)
    U = _circle_pt(ang_U)
    V = _circle_pt(ang_V)

    fig, ax = newfig(4.4, 4.4)
    ax.add_patch(Circle((0, 0), 1.0, fill=False, edgecolor="black", lw=LW))
    for p1, p2 in ((R, S), (S, T), (T, U), (U, V), (V, R), (U, R), (R, T)):
        seg(ax, p1, p2)

    angle_arc(ax, U, R, T, radius=0.20, lw=LW_THIN)

    for pt, ang, name in ((R, ang_R, "$R$"), (S, ang_S, "$S$"), (T, ang_T, "$T$"),
                          (U, ang_U, "$U$"), (V, ang_V, "$V$")):
        lp = _circle_pt(ang, r=1.11)
        lbl(ax, lp[0], lp[1], name)

    ax.set_xlim(-1.26, 1.32)
    ax.set_ylim(-1.32, 1.24)
    return fig


def draw_q23():
    """Q23 — Quadrilateral ABCD with vertical AC, exact ∠ACD=∠BAC=90°, ∠ABC+∠ADC=90°."""
    dc = 0.880
    ab = 1.0 / dc  # 1.13636 -> exact tan(ADC)*tan(ABC)=1 => ∠ABC+∠ADC=90°
    C = np.array([0.0, 0.0])
    A = np.array([0.0, 1.0])
    D = np.array([-dc, 0.0])
    B = np.array([ab, 1.0])

    fig, ax = newfig(5.0, 2.9)
    for p1, p2 in ((D, C), (C, A), (A, D), (A, B), (B, C)):
        seg(ax, p1, p2)

    lbl(ax, D[0] - 0.05, D[1], "$D$", ha="right", va="center")
    lbl(ax, C[0], C[1] - 0.055, "$C$", ha="center", va="top")
    lbl(ax, A[0], A[1] + 0.055, "$A$", ha="center", va="bottom")
    lbl(ax, B[0] + 0.05, B[1], "$B$", ha="left", va="center")

    ax.set_xlim(-dc - 0.22, ab + 0.26)
    ax.set_ylim(-0.26, 1.18)
    return fig


def draw_q29(lang: str):
    """Q29 — Bar chart: books read (3..7) vs frequencies (4, 8, 6, 2, 2)."""
    xs = np.array([3, 4, 5, 6, 7], dtype=float)
    ys = np.array([4, 8, 6, 2, 2], dtype=float)
    bar_w = 0.42

    fig, ax = plt.subplots(figsize=(5.6, 3.35))
    ax.set_facecolor("white")

    # Dotted horizontal gridlines behind bars
    for gy in (2, 4, 6, 8):
        ax.plot([2.5, 7.5], [gy, gy], color="black", lw=0.85,
                linestyle=(0, (1.2, 1.6)), zorder=1)

    # Diagonal hatched bars (match PDF dense 45° black hatching on white)
    old_hlw = plt.rcParams.get("hatch.linewidth", 1.0)
    plt.rcParams["hatch.linewidth"] = 0.85
    for x, y in zip(xs, ys):
        ax.add_patch(Rectangle(
            (x - bar_w / 2, 0), bar_w, y,
            facecolor="white", edgecolor="black", linewidth=1.05,
            hatch="/////", zorder=3,
        ))
    plt.rcParams["hatch.linewidth"] = old_hlw

    ax.set_xlim(2.5, 7.5)
    ax.set_ylim(0, 8.65)
    ax.set_xticks(xs)
    ax.set_xticklabels([str(int(v)) for v in xs], fontsize=12.5)
    ax.set_yticks([0, 2, 4, 6, 8])
    ax.set_yticklabels(["0", "2", "4", "6", "8"], fontsize=12.5)

    ax.spines["top"].set_visible(False)
    ax.spines["left"].set_linewidth(1.1)
    ax.spines["bottom"].set_linewidth(1.1)
    ax.spines["right"].set_linewidth(1.1)
    ax.spines["left"].set_color("black")
    ax.spines["bottom"].set_color("black")
    ax.spines["right"].set_color("black")

    # Left outward y ticks only; no x ticks; no right ticks (matches PDF)
    ax.tick_params(axis="y", which="both", left=True, right=False,
                   direction="out", length=4.5, width=1.0, pad=5)
    ax.tick_params(axis="x", which="both", bottom=False, top=False, pad=6)

    if lang == "zh":
        # Upright stacked Chinese characters matching HKEAA ZH paper
        ax.text(
            -0.095, 0.50, "教\n師\n人\n數",
            transform=ax.transAxes,
            fontfamily=ZH_FONT, fontsize=12.5,
            ha="center", va="center", linespacing=1.18, color="black",
        )
        ax.set_xlabel("閱書數目", fontfamily=ZH_FONT, fontsize=12.5, labelpad=8)
    else:
        ax.set_ylabel("Number of teachers", fontsize=12.5, labelpad=9)
        ax.set_xlabel("Number of books read", fontsize=12.5, labelpad=8)

    # Extra bottom-right padding so watermark never grazes x-axis label
    fig.subplots_adjust(left=0.13, right=0.97, top=0.95, bottom=0.26)
    return fig


def draw_q38():
    """Q38 — Circle ABCD, exact diameter AC, ∠BEC=96°, ∠CDT=41° (∠CDE=47°)."""
    ang_A = 145.0
    ang_C = ang_A + 180.0   # 325° (exact diameter)
    ang_D = ang_C + 82.0    # 47°  (arc CD = 82° => ∠CAD = ∠CDT = 41°)
    ang_B = ang_C - 94.0    # 231° (arc BC = 94° => ∠BDC = 47°, ∠BEC = 96°)

    A = _circle_pt(ang_A)
    B = _circle_pt(ang_B)
    C = _circle_pt(ang_C)
    D = _circle_pt(ang_D)
    E = line_intersect(A, C, B, D)

    # Tangent at D pointing to lower-right (perpendicular to OD)
    t_dir = np.array([np.sin(np.radians(ang_D)), -np.cos(np.radians(ang_D))])
    T = D + 0.78 * t_dir

    fig, ax = newfig(4.8, 4.4)
    ax.add_patch(Circle((0, 0), 1.0, fill=False, edgecolor="black", lw=LW))
    for p1, p2 in ((A, C), (B, D), (C, D), (D, T)):
        seg(ax, p1, p2)

    angle_arc(ax, D, B, C, radius=0.17, lw=LW_THIN)

    for pt, ang, name in ((A, ang_A, "$A$"), (B, ang_B, "$B$"),
                          (C, ang_C, "$C$"), (D, ang_D, "$D$")):
        lp = _circle_pt(ang, r=1.10)
        lbl(ax, lp[0], lp[1], name)
    lbl(ax, E[0] - 0.01, E[1] + 0.075, "$E$", ha="center", va="bottom")
    lbl(ax, T[0] + 0.02, T[1] - 0.045, "$T$", ha="center", va="top")

    ax.set_xlim(-1.24, 1.38)
    ax.set_ylim(-1.30, 1.20)
    return fig


def main():
    shared = [
        ("Q14", draw_q14, 0.06),
        ("Q17", draw_q17, 0.06),
        ("Q18", draw_q18, 0.06),
        ("Q19", draw_q19, 0.06),
        ("Q21", draw_q21, 0.06),
        ("Q22", draw_q22, 0.06),
        ("Q23", draw_q23, 0.06),
        ("Q38", draw_q38, 0.06),
    ]
    for qnum, fn, pad in shared:
        save_both(fn, qnum, pad=pad)

    for lang, out_dir, stem in (
        ("zh", OUT_ZH, "2025P2_zh_Q29"),
        ("en", OUT_EN, "2025P2_en_Q29"),
    ):
        fig = draw_q29(lang)
        svg_path = out_dir / f"{stem}.svg"
        png_path = out_dir / f"{stem}.png"
        fig.savefig(svg_path, facecolor="white")
        fig.savefig(png_path, dpi=200, facecolor="white")
        plt.close(fig)
        print(f"saved {svg_path.relative_to(SCRIPT_DIR)} + .png")


if __name__ == "__main__":
    main()
