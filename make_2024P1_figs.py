# -*- coding: utf-8 -*-
"""2024 DSE Maths Core Paper 1 (EN & ZH) — 1:1 Vector Redraw (SVG + PNG)

Usage:
    python make_2024P1_figs.py

Outputs unwatermarked base vector figures to 2024P1_figs_svg/:
    - 2024P1_en_Q08.svg / .png   (Figure 1)
    - 2024P1_zh_Q08.svg / .png   (圖 1)
    - 2024P1_en_Q18.svg / .png   (Figure 2)
    - 2024P1_zh_Q18.svg / .png   (圖 2)

Geometry basis (total-least-squares line fits measured on the 2480×3507
native vector EN PDF renders, residual < 1.5 px):
  Q08 (Figure 1 / 圖 1):
    Two intersecting triangles ABC and ABD sharing base AB. Note that HKEAA
    draws Figure 1 slightly not to scale (∠ADB≈83.3°, ∠ACB≈86.1°); no right-
    angle marks, ticks, or dimensions appear on the printed figure.
    Normalized with A=(0, 0), B=(1, 0):
      D = (0.2165, 0.4747), C = (0.7403, 0.4740), E = AC ∩ BD ≈ (0.4862, 0.3113)
  Q18 (Figure 2 / 圖 2):
    Quadrilateral sheet PQRS folded along QS. Solid visible edges: PQ, QR, RS,
    QS, and PT (where T = PS ∩ QR). Hidden dashed edge: TS. No angle arcs or
    dimension labels appear on the printed figure.
    Normalized with Px=0, Sx=1, Qy=0:
      P = (0.0000, 0.2713), Q = (0.1340, 0.0000),
      R = (0.3001, 0.4672), S = (1.0000, 0.1809),
      T = PS ∩ QR ≈ (0.2233, 0.2513)

Note on watermarking (OCR_WORKFLOW.md §9.5):
  This script intentionally outputs clean unwatermarked base assets for §9.4
  visual verification. Apply add_dse_hub_watermark.py separately afterwards.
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
OUT_DIR = SCRIPT_DIR / "2024P1_figs_svg"
OUT_DIR.mkdir(parents=True, exist_ok=True)

LW = 1.20


def line_intersect(p1, p2, p3, p4):
    """Exact 2D intersection of lines (p1, p2) and (p3, p4)."""
    d1 = p2 - p1
    d2 = p4 - p3
    mat = np.column_stack([d1, -d2])
    t, _ = np.linalg.solve(mat, p3 - p1)
    return p1 + t * d1


def save_fig(fig, stem, pad=0.06):
    svg_path = OUT_DIR / f"{stem}.svg"
    png_path = OUT_DIR / f"{stem}.png"
    fig.savefig(svg_path, bbox_inches="tight", pad_inches=pad, facecolor="white")
    fig.savefig(png_path, dpi=200, bbox_inches="tight", pad_inches=pad, facecolor="white")
    plt.close(fig)
    print(f"saved {svg_path.name} + {png_path.name}")


def draw_caption(ax, x, y, lang, fig_num):
    if lang == "en":
        ax.text(
            x, y, f"Figure {fig_num}",
            ha="center", va="top", fontsize=13,
            fontfamily=["Times New Roman", "DejaVu Serif"],
        )
    else:
        ax.text(
            x, y, f"圖 {fig_num}",
            ha="center", va="top", fontsize=13,
            fontfamily=["Microsoft JhengHei", "MingLiU", "DejaVu Sans"],
        )


def draw_q08(lang):
    """Q08 — Figure 1 / 圖 1."""
    A = np.array([0.0000, 0.0000])
    B = np.array([1.0000, 0.0000])
    D = np.array([0.2165, 0.4747])
    C = np.array([0.7403, 0.4740])
    E = line_intersect(A, C, B, D)

    fig, ax = plt.subplots(figsize=(5.6, 3.3))
    ax.set_aspect("equal")
    ax.axis("off")

    for P1, P2 in ((A, B), (A, D), (B, C), (A, C), (B, D)):
        ax.plot(
            [P1[0], P2[0]], [P1[1], P2[1]],
            color="black", lw=LW,
            solid_capstyle="round", solid_joinstyle="round",
        )

    # Vertex labels (math italic serif, matching printed HKEAA layout)
    lbl_fs = 12.5
    ax.text(A[0] - 0.010, A[1] + 0.004, "$A$", fontsize=lbl_fs, ha="right", va="top")
    ax.text(B[0] + 0.009, B[1] - 0.001, "$B$", fontsize=lbl_fs, ha="left", va="top")
    ax.text(D[0], D[1] + 0.012, "$D$", fontsize=lbl_fs, ha="center", va="bottom")
    ax.text(C[0], C[1] + 0.012, "$C$", fontsize=lbl_fs, ha="center", va="bottom")
    ax.text(E[0] - 0.002, E[1] + 0.016, "$E$", fontsize=lbl_fs, ha="center", va="bottom")

    draw_caption(ax, 0.495, -0.052, lang, 1)

    ax.set_xlim(-0.08, 1.08)
    ax.set_ylim(-0.145, 0.555)
    save_fig(fig, f"2024P1_{lang}_Q08")


def draw_q18(lang):
    """Q18 — Figure 2 / 圖 2."""
    P = np.array([0.0000, 0.2713])
    Q = np.array([0.1340, 0.0000])
    R = np.array([0.3001, 0.4672])
    S = np.array([1.0000, 0.1809])
    T = line_intersect(P, S, Q, R)

    fig, ax = plt.subplots(figsize=(5.8, 3.25))
    ax.set_aspect("equal")
    ax.axis("off")

    # Solid visible edges: PQ, QR, RS, QS, and front segment PT
    for P1, P2 in ((P, Q), (Q, R), (R, S), (Q, S), (P, T)):
        ax.plot(
            [P1[0], P2[0]], [P1[1], P2[1]],
            color="black", lw=LW,
            solid_capstyle="round", solid_joinstyle="round",
            zorder=3,
        )

    # Hidden dashed edge TS (measured: ~36 dashes, dash:gap ≈ 17:5)
    # Drawn with explicit vector dash segments starting with a tiny clean gap
    # just behind QR and terminating flush at S.
    vec = S - T
    L = np.linalg.norm(vec)
    u = vec / L
    n_dashes = 35
    gap_ratio = 5.0 / 17.0
    # Total units: start_gap + n_dashes * 1 + (n_dashes - 1) * gap_ratio
    start_gap_units = 0.35
    unit = L / (start_gap_units + n_dashes + (n_dashes - 1) * gap_ratio)
    pos = start_gap_units * unit
    for i in range(n_dashes):
        d_start = T + pos * u
        d_end = T + min(L, pos + unit) * u
        ax.plot(
            [d_start[0], d_end[0]], [d_start[1], d_end[1]],
            color="black", lw=LW,
            solid_capstyle="butt",
            zorder=2,
        )
        pos += unit * (1.0 + gap_ratio)

    # Vertex labels (math italic serif, matching printed HKEAA layout)
    lbl_fs = 12.5
    ax.text(P[0] - 0.004, P[1] + 0.004, "$P$", fontsize=lbl_fs, ha="right", va="bottom")
    ax.text(Q[0] - 0.004, Q[1] - 0.014, "$Q$", fontsize=lbl_fs, ha="center", va="top")
    ax.text(R[0] + 0.006, R[1] + 0.010, "$R$", fontsize=lbl_fs, ha="center", va="bottom")
    ax.text(S[0] + 0.011, S[1], "$S$", fontsize=lbl_fs, ha="left", va="center")

    draw_caption(ax, 0.515, -0.036, lang, 2)

    ax.set_xlim(-0.07, 1.08)
    ax.set_ylim(-0.135, 0.545)
    save_fig(fig, f"2024P1_{lang}_Q18")


def main():
    for lang in ("en", "zh"):
        draw_q08(lang)
        draw_q18(lang)
    print(f"done -> {OUT_DIR}")


if __name__ == "__main__":
    main()
