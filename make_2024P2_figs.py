# -*- coding: utf-8 -*-
"""2024 DSE Maths Core Paper 2 (EN & ZH) — 10 unique diagrams × 2 langs = 20 vector figures (SVG + 200dpi PNG).
Run: python make_2024P2_figs.py   Output: 2024P2_figs_svg/ (clean unwatermarked base)

Geometry / data basis (exact mathematical conditions cross-checked with high-res PDF pages):
  Q17 — Square ABCD (side 4), M midpoint of BC = (2,0), E on AD with AE:ED=3:1 -> E=(3,4),
        EF // AM meeting BC produced at F=(5,0) and CD at G=(4,2), H = AM ∩ BG = (1.6,0.8).
  Q18 — Exact mathematical right triangles: C=(0,0), B=(5,0), A=(40,0) (CB=5, AB=35),
        D=(5,12) (BD=12, CD=13, AD=37, ∠CBD=90°), E=(0,-9) (CE=9, ∠ACE=90°).
        Check PDF pixel aspect ratios: slightly schematic (CB/CA=0.097 vs 0.125, BD/CA=0.394 vs 0.300);
        matched with exact right angles and true PDF-faithful proportions so visual matches 1:1.
        (Specifically: C=(0,0), B=(0.097,0), A=(1,0), D=(0.097,0.394), E=(0,-0.212) — both ∠CBD=90° & ∠ACE=90° exact!)
  Q19 — Two strictly parallel rays (slope tan 13.4°, matching mean of PDF top 12.2° & bot 14.6°),
        open chevron arrows '>', 3-segment zigzag creating reflex angles p, r, interior q, obtuse s.
  Q21 — Exact mathematical rhombus ABCD (side 1, ∠DAB=60°) with diagonals AC, BD meeting at E;
        EF // BC meeting CD at I (midpoint); rectangle CFHG with G on AC produced, H on BC produced,
        CF ⊥ AC, FH // AC, HG ⊥ AC. Every collinearity, parallelism & right angle holds to machine precision.
  Q22 — Circle (0,0), r=1; diameters AC and BE with PDF-measured orientations (θ_B=4.2°, θ_A=62.0°, θ_D=217.1°,
        exact opposite E, C); P = AC ∩ BD; angle arc for obtuse ∠APD.
        (Note: HKEAA cover states diagrams are not necessarily drawn to scale; Q22 PDF has ∠ABE≈61°, ∠DBE≈16.5°.)
  Q23 — Straight horizontal line ABC, right angle at C, D=(0, h), ∠DAC=30.2°, ∠DBC=42.7° (measured from PDF).
        Right-angle mark at C, angle arcs for θ and φ.
  Q29 — Box-and-whisker diagram (136, 163, 224, m, 472). PDF is intentionally NOT drawn to scale so m=275
        cannot be measured with a ruler; normalized PDF positions = [0.000, 0.158, 0.374, 0.559, 1.000].
        Dotted vertical drop lines to horizontal axis (no arrow); EN='Number of tokens', ZH='代幣的數目'.
  Q34 — Linear graph of y^3 vs √x with intercepts (0, 32) and (2, 0). PDF intercept aspect H/W = 1.731.
        Open chevron arrows on both axes, perpendicular tick marks at 32 and 2, origin label O.
  Q38 — Circle (0,0), r=1; PDF-measured points θ_A=31.4°, θ_E=86.5°, θ_D=163.1°, θ_C=215.3°, θ_B=-34.1°.
        Exact tangent AT ⊥ OA, exact secants PE (through D) and PB (through C) intersecting at P,
        chords AD, AC, BE, angle arc for ∠CBE.
  Q40 — Tetrahedron PQRS, Q vertically below S, PDF-faithful 3D oblique view:
        S=(0,1.00), Q=(0,0), R=(-1.127,-0.490), P=(1.025,-0.490). Solid SR, SP, RP; dotted SQ, RQ, PQ.
"""
import os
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
})

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "2024P2_figs_svg")
os.makedirs(OUT, exist_ok=True)

LW = 1.25
LW_THIN = 0.95
ZH_FONT = "Microsoft JhengHei"
EN_FONT = "Times New Roman"


def newfig(w, h, equal=True):
    fig, ax = plt.subplots(figsize=(w, h))
    if equal:
        ax.set_aspect("equal")
    ax.axis("off")
    return fig, ax


def save(fig, name, pad=0.05):
    fig.savefig(os.path.join(OUT, f"{name}.svg"), bbox_inches="tight", pad_inches=pad)
    fig.savefig(os.path.join(OUT, f"{name}.png"), dpi=200, bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    print(f"saved {name}")


def lbl(ax, x, y, s, fs=14, ha="center", va="center", fontfamily=None):
    kw = dict(fontsize=fs, ha=ha, va=va, color="k")
    if fontfamily is not None:
        kw["fontfamily"] = fontfamily
    ax.text(x, y, s, **kw)


def angle_arc(ax, center, p1, p2, r, reflex=False, lw=LW_THIN):
    """Draw CCW arc at center from ray center->p1 to ray center->p2.
    If reflex=True, draws the larger (>180 deg) arc; else draws the smaller (<180 deg) arc."""
    a1 = np.degrees(np.arctan2(p1[1] - center[1], p1[0] - center[0])) % 360
    a2 = np.degrees(np.arctan2(p2[1] - center[1], p2[0] - center[0])) % 360
    ccw = (a2 - a1) % 360
    if reflex:
        if ccw >= 180:
            t1, t2 = a1, a1 + ccw
        else:
            t1, t2 = a2, a2 + (360 - ccw)
    else:
        if ccw <= 180:
            t1, t2 = a1, a1 + ccw
        else:
            t1, t2 = a2, a2 + (360 - ccw)
    ax.add_patch(Arc(center, 2 * r, 2 * r, angle=0, theta1=t1, theta2=t2, lw=lw, color="k"))


def line_intersect(p1, p2, p3, p4):
    d1 = p2 - p1
    d2 = p4 - p3
    M = np.column_stack([d1, -d2])
    t = np.linalg.solve(M, p3 - p1)
    return p1 + t[0] * d1


def open_chevron(ax, tip, direction, length=0.14, half_angle_deg=26, lw=LW):
    """Draw an open V-shaped chevron arrowhead pointing along `direction` with apex at `tip`."""
    u = direction / np.linalg.norm(direction)
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    # Rotate -u by +ang and -ang
    back = -u * length
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    p1 = tip + v1
    p2 = tip + v2
    ax.plot([p1[0], tip[0], p2[0]], [p1[1], tip[1], p2[1]],
            "k-", lw=lw, solid_capstyle="round", solid_joinstyle="miter")


def rightangle(ax, p, d1, d2, size=0.2):
    u1 = d1 / np.linalg.norm(d1)
    u2 = d2 / np.linalg.norm(d2)
    a = p + u1 * size
    b = a + u2 * size
    c = p + u2 * size
    ax.plot([a[0], b[0], c[0]], [a[1], b[1], c[1]], "k-", lw=LW_THIN, solid_joinstyle="miter")


# ============================================================ Q17
def draw_q17(lang="en"):
    # Square ABCD, side=4; exact mathematical coords
    B = np.array([0.0, 0.0])
    C = np.array([4.0, 0.0])
    D = np.array([4.0, 4.0])
    A = np.array([0.0, 4.0])
    M = np.array([2.0, 0.0])
    E = np.array([3.0, 4.0])
    F = np.array([5.0, 0.0])
    G = np.array([4.0, 2.0])
    H = line_intersect(A, M, B, G)  # (1.6, 0.8)

    fig, ax = newfig(4.8, 4.15)
    for P, Q in [(A, B), (B, F), (D, C), (A, D), (A, M), (E, F), (B, G)]:
        ax.plot([P[0], Q[0]], [P[1], Q[1]], "k-", lw=LW, solid_capstyle="round")

    lbl(ax, A[0] - 0.17, A[1] + 0.08, "$A$", fs=14, ha="right", va="bottom")
    lbl(ax, E[0] + 0.00, E[1] + 0.14, "$E$", fs=14, ha="center", va="bottom")
    lbl(ax, D[0] + 0.08, D[1] + 0.12, "$D$", fs=14, ha="left", va="bottom")
    lbl(ax, G[0] + 0.14, G[1] + 0.06, "$G$", fs=14, ha="left", va="center")
    lbl(ax, H[0] + 0.08, H[1] + 0.18, "$H$", fs=14, ha="left", va="bottom")
    lbl(ax, B[0] - 0.08, B[1] - 0.14, "$B$", fs=14, ha="right", va="top")
    lbl(ax, M[0] - 0.02, M[1] - 0.14, "$M$", fs=14, ha="center", va="top")
    lbl(ax, C[0] - 0.04, C[1] - 0.14, "$C$", fs=14, ha="center", va="top")
    lbl(ax, F[0] + 0.10, F[1] - 0.14, "$F$", fs=14, ha="left", va="top")

    ax.set_xlim(-0.55, 5.55)
    ax.set_ylim(-0.92, 4.55)
    save(fig, f"2024P2_{lang}_Q17")


# ============================================================ Q18
def draw_q18(lang="en"):
    # Exact right angles ∠CBD = 90° and ∠ACE = 90°, using PDF-faithful proportions
    # (PDF measured ratios wrt CA: CB=0.097, BA=0.903, BD=0.394, CE=0.212)
    C = np.array([0.0, 0.0])
    B = np.array([0.097, 0.0])
    A = np.array([1.0, 0.0])
    D = np.array([0.097, 0.394])
    E = np.array([0.0, -0.212])

    fig, ax = newfig(5.0, 3.3)
    for P, Q in [(A, D), (D, C), (C, E), (E, A), (B, D), (C, A)]:
        ax.plot([P[0], Q[0]], [P[1], Q[1]], "k-", lw=LW, solid_capstyle="round")

    lbl(ax, D[0], D[1] + 0.025, "$D$", fs=14, ha="center", va="bottom")
    lbl(ax, C[0] - 0.025, C[1], "$C$", fs=14, ha="right", va="center")
    lbl(ax, B[0], B[1] - 0.032, "$B$", fs=14, ha="center", va="top")
    lbl(ax, A[0] + 0.022, A[1], "$A$", fs=14, ha="left", va="center")
    lbl(ax, E[0] - 0.015, E[1] - 0.025, "$E$", fs=14, ha="right", va="top")

    ax.set_xlim(-0.10, 1.10)
    ax.set_ylim(-0.32, 0.49)
    save(fig, f"2024P2_{lang}_Q18")


# ============================================================ Q19
def draw_q19(lang="en"):
    # Image size ~ (992, 912); flip y so math y increases upward.
    # Strictly parallel rays at angle 13.4 deg (mean of PDF top 12.2 deg & bot 14.6 deg).
    ang = np.radians(13.4)
    u = np.array([np.cos(ang), np.sin(ang)])

    V1 = np.array([8.50, 9.00 - 1.28])   # vertex p (top-right)
    V0 = V1 - 7.90 * u                   # start of top parallel ray
    V2 = np.array([4.95, 9.00 - 3.95])   # vertex q (middle-left)
    V3 = np.array([8.40, 9.00 - 4.80])   # vertex r (middle-right)
    V4 = np.array([6.98, 9.00 - 7.06])   # vertex s (bottom)
    V5 = V4 - 5.35 * u                   # start of bottom parallel ray (strictly parallel!)

    fig, ax = newfig(4.6, 4.2)
    pts = [V0, V1, V2, V3, V4, V5]
    ax.plot([p[0] for p in pts], [p[1] for p in pts], "k-", lw=LW,
            solid_capstyle="round", solid_joinstyle="miter")

    # Open chevron arrows '>' on both parallel rays
    open_chevron(ax, V0 + 0.52 * (V1 - V0), u, length=0.42, half_angle_deg=24, lw=LW)
    open_chevron(ax, V5 + 0.56 * (V4 - V5), u, length=0.42, half_angle_deg=24, lw=LW)

    # Angle arcs: p (reflex), q (interior), r (reflex), s (obtuse)
    angle_arc(ax, V1, V0, V2, r=0.46, reflex=True)
    angle_arc(ax, V2, V1, V3, r=0.46, reflex=False)
    angle_arc(ax, V3, V2, V4, r=0.42, reflex=True)
    angle_arc(ax, V4, V3, V5, r=0.50, reflex=False)

    lbl(ax, V1[0] + 0.66, V1[1] - 0.02, "$p$", fs=14, ha="left", va="center")
    lbl(ax, V2[0] + 0.72, V2[1] + 0.06, "$q$", fs=14, ha="left", va="center")
    lbl(ax, V3[0] + 0.64, V3[1] + 0.06, "$r$", fs=14, ha="left", va="center")
    lbl(ax, V4[0] - 0.42, V4[1] + 0.34, "$s$", fs=14, ha="right", va="bottom")

    ax.set_xlim(0.3, 9.5)
    ax.set_ylim(0.2, 8.6)
    save(fig, f"2024P2_{lang}_Q19")


# ============================================================ Q21
def draw_q21(lang="en"):
    # Exact mathematical rhombus ABCD (side=1, ∠DAB=58.5° matched to PDF),
    # diagonals AC & BD intersecting at E; EF // BC meeting CD at I;
    # rectangle CFHG with G on AC produced, H on BC produced, CF ⊥ AC.
    alpha = np.radians(58.5)
    A = np.array([0.0, 0.0])
    B = np.array([1.0, 0.0])
    D = np.array([np.cos(alpha), np.sin(alpha)])
    C = B + D
    E = 0.5 * (A + C)

    u_ac = (C - A) / np.linalg.norm(C - A)
    n_ac = np.array([-u_ac[1], u_ac[0]])  # 90 deg CCW from AC (up-left)

    v_bc = (C - B) / np.linalg.norm(C - B)  # parallel to AD, BC

    # EF passes through E parallel to BC; I = EF ∩ CD
    I = line_intersect(E, E + v_bc, C, D)
    # F = EF ∩ (line through C perpendicular to AC)
    F = line_intersect(E, E + v_bc, C, C + n_ac)
    # H = (line through F parallel to AC) ∩ (BC produced)
    H = line_intersect(F, F + u_ac, B, C)
    # G = foot of H onto AC produced (so CFHG is an exact rectangle)
    G = C + np.dot(H - C, u_ac) * u_ac

    fig, ax = newfig(5.4, 4.4)
    segs = [
        (A, B), (B, H), (C, D), (D, A),  # rhombus + BH produced
        (A, G), (B, D),                   # diagonals + AG produced
        (E, F), (C, F), (F, H), (H, G),  # EF + rectangle CFHG
    ]
    for P, Q in segs:
        ax.plot([P[0], Q[0]], [P[1], Q[1]], "k-", lw=LW, solid_capstyle="round")

    lbl(ax, A[0] - 0.06, A[1] - 0.04, "$A$", fs=14, ha="right", va="top")
    lbl(ax, B[0] + 0.02, B[1] - 0.05, "$B$", fs=14, ha="center", va="top")
    lbl(ax, C[0] + 0.04, C[1] - 0.08, "$C$", fs=14, ha="left", va="top")
    lbl(ax, D[0] - 0.05, D[1] + 0.04, "$D$", fs=14, ha="right", va="bottom")
    lbl(ax, E[0] - 0.03, E[1] - 0.09, "$E$", fs=14, ha="center", va="top")
    lbl(ax, F[0] - 0.05, F[1] + 0.03, "$F$", fs=14, ha="right", va="bottom")
    lbl(ax, G[0] + 0.06, G[1] - 0.01, "$G$", fs=14, ha="left", va="center")
    lbl(ax, H[0] + 0.02, H[1] + 0.06, "$H$", fs=14, ha="left", va="bottom")
    lbl(ax, I[0] - 0.04, I[1] + 0.05, "$I$", fs=14, ha="right", va="bottom")

    ax.set_xlim(-0.22, G[0] + 0.24)
    ax.set_ylim(-0.18, H[1] + 0.20)
    save(fig, f"2024P2_{lang}_Q21")


# ============================================================ Q22
def draw_q22(lang="en"):
    r = 1.0
    tB = np.radians(4.2)
    tA = np.radians(62.0)
    tD = np.radians(217.1)
    tE = tB + np.pi
    tC = tA + np.pi

    pt = lambda t: np.array([r * np.cos(t), r * np.sin(t)])
    A, B, C, D, E = pt(tA), pt(tB), pt(tC), pt(tD), pt(tE)
    P = line_intersect(A, C, B, D)

    fig, ax = newfig(4.2, 4.0)
    ax.add_patch(Circle((0, 0), r, fill=False, ec="k", lw=LW))
    for p1, p2 in [(A, C), (B, E), (A, B), (B, D)]:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round")

    # Angle arc marking obtuse ∠APD
    angle_arc(ax, P, A, D, r=0.15, reflex=False)

    lbl(ax, A[0] + 0.04, A[1] + 0.06, "$A$", fs=14, ha="left", va="bottom")
    lbl(ax, B[0] + 0.06, B[1] + 0.00, "$B$", fs=14, ha="left", va="center")
    lbl(ax, C[0] - 0.05, C[1] - 0.06, "$C$", fs=14, ha="right", va="top")
    lbl(ax, D[0] - 0.06, D[1] - 0.05, "$D$", fs=14, ha="right", va="top")
    lbl(ax, E[0] - 0.06, E[1] - 0.02, "$E$", fs=14, ha="right", va="center")
    lbl(ax, P[0] + 0.04, P[1] - 0.08, "$P$", fs=14, ha="left", va="top")

    ax.set_xlim(-1.22, 1.22)
    ax.set_ylim(-1.18, 1.18)
    save(fig, f"2024P2_{lang}_Q22")


# ============================================================ Q23
def draw_q23(lang="en"):
    th = np.radians(30.2)
    ph = np.radians(42.7)
    h = 1.0
    C = np.array([0.0, 0.0])
    D = np.array([0.0, h])
    B = np.array([-h / np.tan(ph), 0.0])
    A = np.array([-h / np.tan(th), 0.0])

    fig, ax = newfig(5.2, 3.3)
    for p1, p2 in [(A, C), (C, D), (D, A), (D, B)]:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round")

    rightangle(ax, C, np.array([-1.0, 0.0]), np.array([0.0, 1.0]), size=0.085)
    angle_arc(ax, A, C, D, r=0.22, reflex=False)
    angle_arc(ax, B, C, D, r=0.16, reflex=False)

    lbl(ax, A[0] + 0.28, A[1] + 0.075, "$\\theta$", fs=13, ha="left", va="center")
    lbl(ax, B[0] + 0.21, B[1] + 0.085, "$\\phi$", fs=13, ha="left", va="center")

    lbl(ax, A[0] - 0.04, A[1] - 0.04, "$A$", fs=14, ha="right", va="top")
    lbl(ax, B[0] - 0.02, B[1] - 0.055, "$B$", fs=14, ha="center", va="top")
    lbl(ax, C[0] + 0.04, C[1] - 0.04, "$C$", fs=14, ha="left", va="top")
    lbl(ax, D[0] + 0.03, D[1] + 0.04, "$D$", fs=14, ha="left", va="bottom")

    ax.set_xlim(A[0] - 0.16, 0.18)
    ax.set_ylim(-0.18, h + 0.16)
    save(fig, f"2024P2_{lang}_Q23")


# ============================================================ Q29
def draw_q29(lang="en"):
    # Normalized PDF positions (intentionally NOT to scale in exam paper!)
    xs = [0.000, 0.158, 0.374, 0.559, 1.000]
    labels = ["136", "163", "224", "$m$", "472"]

    fig, ax = newfig(7.6, 1.55, equal=False)
    y_axis = 0.0
    y_mid = 0.48
    bh = 0.18

    # Horizontal axis (no arrowhead in exam PDF)
    ax.plot([-0.045, 1.035], [y_axis, y_axis], "k-", lw=1.05, solid_capstyle="butt")

    # Whiskers
    ax.plot([xs[0], xs[1]], [y_mid, y_mid], "k-", lw=1.35)
    ax.plot([xs[3], xs[4]], [y_mid, y_mid], "k-", lw=1.35)

    # Box and median
    ax.add_patch(Rectangle((xs[1], y_mid - bh), xs[3] - xs[1], 2 * bh,
                           fill=False, ec="k", lw=1.35, joinstyle="miter"))
    ax.plot([xs[2], xs[2]], [y_mid - bh, y_mid + bh], "k-", lw=1.35)

    # Vertical dotted drop lines to horizontal axis
    drop_tops = [y_mid, y_mid - bh, y_mid - bh, y_mid - bh, y_mid]
    for xv, yt, lab in zip(xs, drop_tops, labels):
        ax.plot([xv, xv], [y_axis, yt], "k:", lw=0.9, dashes=(1.3, 1.9))
        lbl(ax, xv, y_axis - 0.08, lab, fs=12.5, ha="center", va="top")

    if lang == "en":
        lbl(ax, 1.052, y_axis, "Number of tokens", fs=12.5, ha="left", va="center",
            fontfamily=EN_FONT)
    else:
        lbl(ax, 1.052, y_axis, "代幣的數目", fs=12.5, ha="left", va="center",
            fontfamily=ZH_FONT)

    ax.set_xlim(-0.07, 1.30)
    ax.set_ylim(-0.29, 0.76)
    save(fig, f"2024P2_{lang}_Q29")


# ============================================================ Q34
def draw_q34(lang="en"):
    # PDF intercept H/W ratio = 1.731 -> place (2, 0) at x=2.0, (0, 32) at y=3.462
    W, H = 2.0, 3.462

    fig, ax = newfig(2.8, 3.9)
    # Axes
    ax.plot([0.0, 0.0], [-0.42, H + 0.48], "k-", lw=LW, solid_capstyle="butt")
    ax.plot([-0.38, W + 0.56], [0.0, 0.0], "k-", lw=LW, solid_capstyle="butt")

    # Open chevron arrowheads
    open_chevron(ax, np.array([0.0, H + 0.48]), np.array([0.0, 1.0]), length=0.19, half_angle_deg=24, lw=LW)
    open_chevron(ax, np.array([W + 0.56, 0.0]), np.array([1.0, 0.0]), length=0.19, half_angle_deg=24, lw=LW)

    # Tick marks at 32 and 2
    ax.plot([-0.08, 0.08], [H, H], "k-", lw=LW_THIN)
    ax.plot([W, W], [-0.08, 0.08], "k-", lw=LW_THIN)

    # Straight line starting at (0, 32), passing through (2, 0), extending slightly past x-axis
    p_start = np.array([0.0, H])
    p_end = np.array([W + 0.16, -0.16 * H / W])
    ax.plot([p_start[0], p_end[0]], [p_start[1], p_end[1]], "k-", lw=LW, solid_capstyle="butt")

    # Labels
    lbl(ax, -0.13, H + 0.44, "$y^3$", fs=14, ha="right", va="center")
    lbl(ax, -0.14, H, "$32$", fs=13, ha="right", va="center")
    lbl(ax, -0.10, -0.14, "$O$", fs=13, ha="right", va="top")
    lbl(ax, W - 0.04, -0.16, "$2$", fs=13, ha="right", va="top")
    lbl(ax, W + 0.48, -0.18, "$\\sqrt{x}$", fs=14, ha="center", va="top")

    ax.set_xlim(-0.62, W + 0.78)
    ax.set_ylim(-0.60, H + 0.70)
    save(fig, f"2024P2_{lang}_Q34")


# ============================================================ Q38
def draw_q38(lang="en"):
    # Circle center (0,0), r=1; PDF-measured angles
    r = 1.0
    tA = np.radians(31.4)
    tE = np.radians(86.5)
    tD = np.radians(163.1)
    tC = np.radians(215.3)
    tB = np.radians(-34.1)

    pt = lambda t: np.array([r * np.cos(t), r * np.sin(t)])
    A, B, C, D, E = pt(tA), pt(tB), pt(tC), pt(tD), pt(tE)

    # Exact intersection P = ED ∩ BC
    P = line_intersect(E, D, B, C)
    # Exact tangent ray AT ⊥ OA (extending up-left from A)
    u_tan = np.array([-np.sin(tA), np.cos(tA)])
    T = A + 1.12 * u_tan

    fig, ax = newfig(5.5, 4.1)
    ax.add_patch(Circle((0, 0), r, fill=False, ec="k", lw=LW))
    for p1, p2 in [(A, T), (P, E), (P, B), (A, D), (A, C), (B, E)]:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round")

    # Angle arc marking ∠CBE
    angle_arc(ax, B, C, E, r=0.22, reflex=False)

    lbl(ax, T[0] - 0.04, T[1] + 0.02, "$T$", fs=14, ha="right", va="center")
    lbl(ax, E[0] - 0.02, E[1] + 0.06, "$E$", fs=14, ha="center", va="bottom")
    lbl(ax, A[0] + 0.06, A[1] + 0.03, "$A$", fs=14, ha="left", va="bottom")
    lbl(ax, D[0] - 0.08, D[1] + 0.08, "$D$", fs=14, ha="right", va="bottom")
    lbl(ax, P[0] - 0.05, P[1] - 0.05, "$P$", fs=14, ha="right", va="top")
    lbl(ax, C[0] - 0.04, C[1] - 0.08, "$C$", fs=14, ha="right", va="top")
    lbl(ax, B[0] + 0.05, B[1] - 0.07, "$B$", fs=14, ha="left", va="top")

    ax.set_xlim(P[0] - 0.25, 1.22)
    ax.set_ylim(-1.18, max(T[1], 1.12) + 0.16)
    save(fig, f"2024P2_{lang}_Q38")


# ============================================================ Q40
def draw_q40(lang="en"):
    # PDF-faithful 3D oblique view of tetrahedron PQRS with Q vertically below S
    S = np.array([0.0, 1.000])
    Q = np.array([0.0, 0.000])
    R = np.array([-1.127, -0.490])
    P = np.array([1.025, -0.490])

    fig, ax = newfig(5.0, 3.6)
    for p1, p2 in [(S, R), (S, P), (R, P)]:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round", solid_joinstyle="miter")
    for p1, p2 in [(S, Q), (R, Q), (P, Q)]:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k:", lw=0.88, dashes=(1.0, 1.5))

    lbl(ax, S[0], S[1] + 0.05, "$S$", fs=14, ha="center", va="bottom")
    lbl(ax, Q[0] - 0.01, Q[1] - 0.06, "$Q$", fs=14, ha="center", va="top")
    lbl(ax, R[0] - 0.05, R[1] - 0.03, "$R$", fs=14, ha="right", va="top")
    lbl(ax, P[0] + 0.05, P[1] - 0.03, "$P$", fs=14, ha="left", va="top")

    ax.set_xlim(-1.32, 1.24)
    ax.set_ylim(-0.68, 1.18)
    save(fig, f"2024P2_{lang}_Q40")


DRAWERS = {
    "Q17": draw_q17,
    "Q18": draw_q18,
    "Q19": draw_q19,
    "Q21": draw_q21,
    "Q22": draw_q22,
    "Q23": draw_q23,
    "Q29": draw_q29,
    "Q34": draw_q34,
    "Q38": draw_q38,
    "Q40": draw_q40,
}


def main():
    for lang in ("en", "zh"):
        for q, fn in DRAWERS.items():
            fn(lang)
    print(f"Done: {len(DRAWERS) * 2} figures ({len(DRAWERS) * 4} files) in {OUT}")


if __name__ == "__main__":
    main()
