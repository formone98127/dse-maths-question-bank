# -*- coding: utf-8 -*-
"""2026 DSE Maths Core Paper 2 (ZH) — 8 Vector Redraws (SVG + 200dpi PNG).

Usage:
    python make_2026P2_zh_figs.py

Outputs clean unwatermarked base vector figures to 2026P2_zh_figs_svg/:
    - 2026P2_zh_Q14.svg / .png
    - 2026P2_zh_Q18.svg / .png
    - 2026P2_zh_Q20.svg / .png
    - 2026P2_zh_Q22.svg / .png
    - 2026P2_zh_Q25.svg / .png
    - 2026P2_zh_Q38.svg / .png
    - 2026P2_zh_Q39.svg / .png
    - 2026P2_zh_Q40.svg / .png

Geometry basis (measured from 300dpi PDF renders + exact geometric constraints):
  Q14 (p04.png):
    Lines L1, L2 intersecting strictly on the positive x-axis at (1, 0).
    Deskewed PDF intercept ratios: L1 y-int = 0.701, L2 y-int = 0.447.
    Open-chevron arrowheads on positive x and y axes. No caption.
  Q18 (p06.png):
    Trapezium ABCD (AB // DC), diagonal BD, E on BD, EF // AB, BF // AD, segment FC.
    PDF-measured outer vertices (DC=1.0, H=0.694): A=(0.255, 0.694), B=(0.746, 0.694),
    D=(0, 0), C=(1, 0). With exact t=0.448 along BD, E is on BD, EF // AB // DC,
    and BF // AD to machine precision (visual match <2px; HKEAA draws schematic AB:DC≈0.49).
    (Note: no parallel marks or angle arcs in PDF; no caption.)
  Q20 (p06.png):
    Horizontal rectangle ABCD (C top-left, B top-right, D bottom-left, A bottom-right),
    E on BC, AB & DE produced meeting at F. PDF-faithful W/H=4.00, CE=1.40, exact
    collinearity D-E-F and A-B-F, F=(4.0, 2.857). No right-angle marks, no caption.
  Q22 (p07.png):
    Concave pentagon: vertical left edge, horizontal top/bottom edges with right-angle
    square marks at top-left and bottom-left. Measured height-normalized coords (H=1):
    BL=(0,0), TL=(0,1), TR=(1.132,1), V=(0.765,0.635), BR=(1.408,0) (p≈44.8°, r≈44.7°,
    exterior notch angle q≈89.5° facing right). No caption.
  Q25 (p08.png):
    Circle PQRS centre O, segments OP, OQ, PR, SQ, SR, T = PR ∩ OQ, angle arc ∠QSR at S.
    Exact mathematical angles matching PDF orientation: θ_P=-115°, θ_Q=-33° (∠POT=82°),
    θ_R=+21° (∠PTQ=104°, exact OP=OR), θ_S=+168°. No vertex dots, no caption.
  Q38 (p12.png):
    Circle ABCD, chords AB, AD, AC, BD, E = AC ∩ BD, BD produced to T, tangent TC with
    exact AB // TC and exact OC ⊥ TC. Exact mathematical cyclic angles matching PDF layout:
    θ_B=169°, θ_D=11°, θ_A=57°, θ_C=-67° (exact ∠ABD=∠CTE=23°, ∠AED=85°, ∠ADE=56°).
    Angle arc at D between DA and DE. No centre O, no parallel arrows, no caption.
  Q39 (p12.png):
    Quadrilateral STUV with diagonals TV, SU, angle arc ∠SUV at U, no right-angle marks.
    Exact cyclic mathematical solution (ST=8, SV=5, ∠UTV=30°, ∠TSU=∠TVU=90°), rotated
    so SV is horizontal: S=(0,0), V=(1,0), T=(-0.800, 1.386), U=(1.800, 1.039).
  Q40 (p13.png):
    Vertical right triangular prism ABCDEF, dashed hidden DF, solid diagonals CE and BE.
    PDF-measured parallel-edge upright prism (scaled width=1.0):
    C=(0, 0.858), A=(0.594, 0.722), B=(1.0, 0.946);
    D=(0, -0.072), E=(0.594, -0.264), F=(1.0, 0.016) (subtle PDF perspective match).

Note on watermarking:
  Outputs clean unwatermarked base assets for side-by-side visual verification.
  Apply add_dse_hub_watermark.py separately afterwards.
"""

from pathlib import Path
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Arc


plt.rcParams.update({
    "font.family": ["STIXGeneral", "Times New Roman", "Microsoft JhengHei", "DejaVu Sans"],
    "mathtext.fontset": "stix",
    "font.size": 13,
    "svg.fonttype": "path",
    "axes.unicode_minus": False,
})

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "2026P2_zh_figs_svg"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LW = 1.25
LW_THIN = 0.95


def newfig(w, h, equal=True):
    fig, ax = plt.subplots(figsize=(w, h))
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


def lbl(ax, x, y, s, fs=13.5, ha="center", va="center"):
    ax.text(x, y, s, fontsize=fs, ha=ha, va=va, color="black")


def line_intersect(p1, p2, p3, p4):
    d1 = p2 - p1
    d2 = p4 - p3
    M = np.column_stack([d1, -d2])
    t = np.linalg.solve(M, p3 - p1)
    return p1 + t[0] * d1


def open_chevron(ax, tip, direction, length=0.07, half_angle_deg=25, lw=LW):
    u = direction / np.linalg.norm(direction)
    ang = np.radians(half_angle_deg)
    c, s = np.cos(ang), np.sin(ang)
    back = -u * length
    v1 = np.array([back[0] * c - back[1] * s, back[0] * s + back[1] * c])
    v2 = np.array([back[0] * c + back[1] * s, -back[0] * s + back[1] * c])
    p1 = tip + v1
    p2 = tip + v2
    ax.plot([p1[0], tip[0], p2[0]], [p1[1], tip[1], p2[1]],
            "k-", lw=lw, solid_capstyle="round", solid_joinstyle="miter")


def rightangle(ax, p, d1, d2, size=0.08):
    u1 = d1 / np.linalg.norm(d1)
    u2 = d2 / np.linalg.norm(d2)
    a = p + u1 * size
    b = a + u2 * size
    c = p + u2 * size
    ax.plot([a[0], b[0], c[0]], [a[1], b[1], c[1]], "k-", lw=LW_THIN, solid_joinstyle="miter")


def angle_arc(ax, center, p1, p2, r, reflex=False, lw=LW_THIN):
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
    ax.add_patch(Arc(center, 2 * r, 2 * r, angle=0, theta1=t1, theta2=t2, lw=lw, color="black"))


# ============================================================ Q14
def draw_q14():
    # Deskewed PDF intercept ratios: intersection on +x axis at (1, 0)
    x_int = 1.000
    y1 = 0.701
    y2 = 0.447

    fig, ax = newfig(4.5, 3.6)

    # Axes (open-chevron arrowheads on positive ends only)
    x_min, x_max = -0.25, 1.26
    y_min, y_max = -0.16, 0.99
    ax.plot([x_min, x_max], [0.0, 0.0], "k-", lw=LW, solid_capstyle="butt")
    ax.plot([0.0, 0.0], [y_min, y_max], "k-", lw=LW, solid_capstyle="butt")
    open_chevron(ax, np.array([x_max, 0.0]), np.array([1.0, 0.0]), length=0.075, half_angle_deg=24)
    open_chevron(ax, np.array([0.0, y_max]), np.array([0.0, 1.0]), length=0.075, half_angle_deg=24)

    # Lines L1 and L2 starting slightly left of y-axis, meeting at (1, 0), extending into Q4
    xs_line = np.array([-0.145, 1.16])
    ys1 = y1 * (1.0 - xs_line / x_int)
    ys2 = y2 * (1.0 - xs_line / x_int)
    ax.plot(xs_line, ys1, "k-", lw=LW, solid_capstyle="round")
    ax.plot(xs_line, ys2, "k-", lw=LW, solid_capstyle="round")

    # Labels
    lbl(ax, -0.04, y_max - 0.02, "$y$", fs=13.5, ha="right", va="center")
    lbl(ax, x_max - 0.01, -0.045, "$x$", fs=13.5, ha="center", va="top")
    lbl(ax, -0.035, -0.035, "$O$", fs=13.0, ha="right", va="top")
    lbl(ax, xs_line[0] - 0.025, ys1[0] + 0.01, "$L_1$", fs=13.5, ha="right", va="center")
    lbl(ax, xs_line[0] - 0.025, ys2[0] + 0.01, "$L_2$", fs=13.5, ha="right", va="center")

    # Bottom-right whitespace for watermark
    ax.set_xlim(-0.34, 1.38)
    ax.set_ylim(-0.30, 1.08)
    save_fig(fig, "2026P2_zh_Q14")


# ============================================================ Q18
def draw_q18():
    # Outer trapezium from PDF measurements (DC=1.0, H=0.694)
    D = np.array([0.000, 0.000])
    C = np.array([1.000, 0.000])
    A = np.array([0.255, 0.694])
    B = np.array([0.746, 0.694])
    # Exact parallelism EF // AB // DC and BF // AD with E on BD
    t = 0.448
    E = (1.0 - t) * B + t * D
    F = B + t * (D - A)

    fig, ax = newfig(4.6, 3.55)
    for p1, p2 in ((A, B), (B, C), (C, D), (D, A), (B, D), (E, F), (B, F), (F, C)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round", solid_joinstyle="round")

    lbl(ax, A[0] - 0.01, A[1] + 0.022, "$A$", fs=13.5, ha="center", va="bottom")
    lbl(ax, B[0] + 0.01, B[1] + 0.022, "$B$", fs=13.5, ha="center", va="bottom")
    lbl(ax, D[0] - 0.015, D[1] - 0.012, "$D$", fs=13.5, ha="right", va="top")
    lbl(ax, C[0] + 0.015, C[1] - 0.012, "$C$", fs=13.5, ha="left", va="top")
    lbl(ax, E[0] - 0.005, E[1] - 0.030, "$E$", fs=13.5, ha="center", va="top")
    lbl(ax, F[0] - 0.018, F[1] - 0.030, "$F$", fs=13.5, ha="center", va="top")

    # Extra bottom-right padding keeps watermark clear of C
    ax.set_xlim(-0.10, 1.12)
    ax.set_ylim(-0.17, 0.80)
    save_fig(fig, "2026P2_zh_Q18")


# ============================================================ Q20
def draw_q20():
    # Horizontal rectangle ABCD (C top-left, B top-right, D bottom-left, A bottom-right)
    # Exact collinearity D-E-F and A-B-F, PDF-faithful W/H = 4.00 and CE = 1.40
    W, H = 4.00, 1.00
    C = np.array([0.0, H])
    D = np.array([0.0, 0.0])
    A = np.array([W, 0.0])
    B = np.array([W, H])
    E = np.array([1.40, H])
    F = line_intersect(D, E, A, B)  # (4.0, 2.857)

    fig, ax = newfig(4.8, 3.6)
    for p1, p2 in ((C, D), (D, A), (A, F), (C, B), (D, F)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round", solid_joinstyle="round")

    lbl(ax, C[0] - 0.08, C[1], "$C$", fs=13.5, ha="right", va="center")
    lbl(ax, D[0] - 0.07, D[1] - 0.06, "$D$", fs=13.5, ha="right", va="top")
    lbl(ax, A[0] + 0.04, A[1] - 0.08, "$A$", fs=13.5, ha="center", va="top")
    lbl(ax, B[0] + 0.09, B[1], "$B$", fs=13.5, ha="left", va="center")
    lbl(ax, E[0] - 0.06, E[1] + 0.09, "$E$", fs=13.5, ha="center", va="bottom")
    lbl(ax, F[0] + 0.09, F[1] + 0.05, "$F$", fs=13.5, ha="left", va="bottom")

    ax.set_xlim(-0.38, 4.42)
    ax.set_ylim(-0.62, 3.16)
    save_fig(fig, "2026P2_zh_Q20")


# ============================================================ Q22
def draw_q22():
    # Concave pentagon, height normalized to 1.0 (measured p≈44.8°, r≈44.7°, q≈89.5°)
    BL = np.array([0.000, 0.000])
    TL = np.array([0.000, 1.000])
    TR = np.array([1.132, 1.000])
    V = np.array([0.765, 0.635])
    BR = np.array([1.408, 0.000])

    fig, ax = newfig(4.2, 3.25)
    pts = [BL, TL, TR, V, BR, BL]
    ax.plot([p[0] for p in pts], [p[1] for p in pts],
            "k-", lw=LW, solid_capstyle="round", solid_joinstyle="miter")

    # Right-angle square marks at TL and BL
    rightangle(ax, TL, np.array([1.0, 0.0]), np.array([0.0, -1.0]), size=0.10)
    rightangle(ax, BL, np.array([1.0, 0.0]), np.array([0.0, 1.0]), size=0.10)

    # Angle arcs: p at TR, q at V (facing right, outside pentagon notch), r at BR
    angle_arc(ax, TR, TL, V, r=0.14)
    angle_arc(ax, V, BR, TR, r=0.14)
    angle_arc(ax, BR, BL, V, r=0.15)

    lbl(ax, TR[0] - 0.175, TR[1] - 0.065, "$p$", fs=13.5, ha="right", va="center")
    lbl(ax, V[0] + 0.18, V[1] - 0.005, "$q$", fs=13.5, ha="left", va="center")
    lbl(ax, BR[0] - 0.185, BR[1] + 0.075, "$r$", fs=13.5, ha="right", va="center")

    # Comfortable bottom-right padding keeps watermark clear of bottom-right vertex
    ax.set_xlim(-0.10, 1.56)
    ax.set_ylim(-0.22, 1.10)
    save_fig(fig, "2026P2_zh_Q22")


# ============================================================ Q25
def draw_q25():
    # Circle PQRS centre O; exact mathematical angles matching PDF layout:
    # ∠POT = 82°, ∠PTQ = 104° => ∠OPT = 22° => ∠POR = 136° (so OP = OR)
    O = np.array([0.0, 0.0])
    r = 1.0
    tP = np.radians(-115.0)
    tQ = np.radians(-33.0)    # tQ - tP = 82°
    tR = np.radians(21.0)     # tR - tP = 136° (matches PDF R≈22.8°, clears label O cleanly)
    tS = np.radians(168.0)

    P = r * np.array([np.cos(tP), np.sin(tP)])
    Q = r * np.array([np.cos(tQ), np.sin(tQ)])
    R = r * np.array([np.cos(tR), np.sin(tR)])
    S = r * np.array([np.cos(tS), np.sin(tS)])
    T = line_intersect(P, R, O, Q)

    fig, ax = newfig(4.2, 4.1)
    ax.add_patch(Circle(O, r, fill=False, edgecolor="black", linewidth=LW))

    for p1, p2 in ((O, P), (O, Q), (P, R), (S, Q), (S, R)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round")

    # Angle arc at S (∠QSR)
    angle_arc(ax, S, Q, R, r=0.26)

    lbl(ax, O[0] - 0.01, O[1] + 0.065, "$O$", fs=13.5, ha="center", va="bottom")
    lbl(ax, T[0] + 0.035, T[1] + 0.055, "$T$", fs=13.5, ha="left", va="bottom")
    lbl(ax, P[0] - 0.05, P[1] - 0.05, "$P$", fs=13.5, ha="right", va="top")
    lbl(ax, Q[0] + 0.05, Q[1] - 0.04, "$Q$", fs=13.5, ha="left", va="top")
    lbl(ax, R[0] + 0.06, R[1] + 0.03, "$R$", fs=13.5, ha="left", va="center")
    lbl(ax, S[0] - 0.06, S[1] + 0.02, "$S$", fs=13.5, ha="right", va="center")

    ax.set_xlim(-1.22, 1.24)
    ax.set_ylim(-1.28, 1.15)
    save_fig(fig, "2026P2_zh_Q25")


# ============================================================ Q38
def draw_q38():
    # Exact cyclic geometry: ∠ABD = ∠CTE = 23°, ∠AED = 85°, ∠ADE = 56°, AB // TC, OC ⊥ TC
    O = np.array([0.0, 0.0])
    r = 1.0
    tB = np.radians(169.0)
    tD = np.radians(11.0)
    tA = np.radians(57.0)
    tC = np.radians(-67.0)

    A = r * np.array([np.cos(tA), np.sin(tA)])
    B = r * np.array([np.cos(tB), np.sin(tB)])
    C = r * np.array([np.cos(tC), np.sin(tC)])
    D = r * np.array([np.cos(tD), np.sin(tD)])

    # Exact tangent direction at C (perpendicular to OC, parallel to AB)
    tang_dir = np.array([-np.sin(tC), np.cos(tC)])
    T = line_intersect(B, D, C, C + tang_dir)
    E = line_intersect(A, C, B, D)

    fig, ax = newfig(5.8, 3.35)
    ax.add_patch(Circle(O, r, fill=False, edgecolor="black", linewidth=LW))

    for p1, p2 in ((A, B), (A, D), (A, C), (B, T), (C, T)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round")

    # Angle arc at D (∠ADE)
    angle_arc(ax, D, A, E, r=0.22)

    lbl(ax, A[0] + 0.03, A[1] + 0.06, "$A$", fs=13.5, ha="left", va="bottom")
    lbl(ax, B[0] - 0.05, B[1] + 0.01, "$B$", fs=13.5, ha="right", va="center")
    lbl(ax, C[0] - 0.02, C[1] - 0.07, "$C$", fs=13.5, ha="center", va="top")
    lbl(ax, D[0] + 0.055, D[1] + 0.05, "$D$", fs=13.5, ha="left", va="bottom")
    lbl(ax, E[0] - 0.07, E[1] - 0.07, "$E$", fs=13.5, ha="right", va="top")
    lbl(ax, T[0] + 0.06, T[1], "$T$", fs=13.5, ha="left", va="center")

    # Bottom-right space stays well below BT / T for watermark
    ax.set_xlim(-1.22, T[0] + 0.25)
    ax.set_ylim(-1.24, 1.15)
    save_fig(fig, "2026P2_zh_Q38")


# ============================================================ Q39
def draw_q39():
    # Exact cyclic quadrilateral STUV: ST=8, SV=5, ∠UTV=30°, ∠TSU=∠TVU=90°
    # Rotated so SV is horizontal (matches PDF layout; no right-angle marks)
    S = np.array([0.000, 0.000])
    V = np.array([1.000, 0.000])
    T = np.array([-0.800, 1.3856])
    U = np.array([1.800, 1.0392])

    fig, ax = newfig(4.8, 3.35)
    for p1, p2 in ((S, T), (T, U), (U, V), (V, S), (T, V), (S, U)):
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round", solid_joinstyle="round")

    # Angle arc at U (∠SUV)
    angle_arc(ax, U, S, V, r=0.36)

    lbl(ax, T[0] - 0.04, T[1] + 0.03, "$T$", fs=13.5, ha="right", va="bottom")
    lbl(ax, U[0] + 0.05, U[1] + 0.03, "$U$", fs=13.5, ha="left", va="bottom")
    lbl(ax, S[0] - 0.04, S[1] - 0.05, "$S$", fs=13.5, ha="right", va="top")
    lbl(ax, V[0] + 0.03, V[1] - 0.05, "$V$", fs=13.5, ha="left", va="top")

    ax.set_xlim(-1.02, 2.08)
    ax.set_ylim(-0.42, 1.62)
    save_fig(fig, "2026P2_zh_Q39")


# ============================================================ Q40
def draw_q40():
    # Vertical right triangular prism ABCDEF (PDF-faithful upright oblique view)
    # Normalized by width (B_x - C_x = 1.0), subtle PDF perspective preserved on front edge AE
    C = np.array([0.000, 0.858])
    A = np.array([0.594, 0.722])
    B = np.array([1.000, 0.946])

    D = np.array([0.000, -0.072])
    E = np.array([0.594, -0.264])
    F = np.array([1.000, 0.016])

    fig, ax = newfig(3.9, 4.45)

    # Solid visible edges and diagonals CE, BE
    solid = (
        (C, A), (A, B), (B, C),
        (C, D), (A, E), (B, F),
        (D, E), (E, F),
        (C, E), (B, E),
    )
    for p1, p2 in solid:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], "k-", lw=LW, solid_capstyle="round", solid_joinstyle="round")

    # Hidden dashed edge DF
    ax.plot([D[0], F[0]], [D[1], F[1]], "k--", lw=LW_THIN + 0.15, dashes=(4.5, 3.5), dash_capstyle="butt")

    lbl(ax, C[0] - 0.03, C[1] + 0.015, "$C$", fs=13.5, ha="right", va="center")
    lbl(ax, A[0] - 0.01, A[1] + 0.045, "$A$", fs=13.5, ha="center", va="bottom")
    lbl(ax, B[0] + 0.025, B[1] + 0.025, "$B$", fs=13.5, ha="left", va="bottom")
    lbl(ax, D[0] - 0.03, D[1] - 0.02, "$D$", fs=13.5, ha="right", va="top")
    lbl(ax, E[0], E[1] - 0.04, "$E$", fs=13.5, ha="center", va="top")
    lbl(ax, F[0] + 0.035, F[1] - 0.015, "$F$", fs=13.5, ha="left", va="center")

    # Extra bottom-right padding keeps watermark clear of E and F
    ax.set_xlim(-0.16, 1.24)
    ax.set_ylim(-0.54, 1.09)
    save_fig(fig, "2026P2_zh_Q40")


def main():
    draw_q14()
    draw_q18()
    draw_q20()
    draw_q22()
    draw_q25()
    draw_q38()
    draw_q39()
    draw_q40()


if __name__ == "__main__":
    main()
