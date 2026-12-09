# -*- coding: utf-8 -*-
"""EP.00 宏觀導論片：其實數學係咩？暨 DSE 數學全景圖（真人旁白＋燒錄字幕版）。

8 段視覺幕次，時間軸**逐段對齊創作者嘅旁白 SRT**（output/ep00_subs.srt）：
  A1  0.00–23.35  序幕：數學係咩？（符號・空間・數據＝語言）
  A2 23.35–45.70  DSE 全景圖：三大範疇＋延伸 M1／M2
  A3 45.70–69.75  數與代數
  A4 69.75–92.90  度量、圖形與空間
  A5 92.90–113.35 數據處理
  A6 113.35–137.90 乙部・跨課題（5** 分水嶺）
  A7 137.90–149.70 延伸部分：升級武器庫
  A8 149.70–174.0 收結：全景星圖 ＋ EP.01 預告

畫面分區（Zero Overlap）：舞台 Y≈0.55、底部重點標籤 Y=-3.15；
燒錄字幕擺喺膠囊之上（ffmpeg MarginV≈210px），三層互不重疊。

流程：manim 渲染 → ffmpeg 燒字幕（見 README）→ output/ep00_final_sub.mp4
"""

from __future__ import annotations

import numpy as np
from manim import (
    Arc,
    Axes,
    Circle,
    Create,
    DOWN,
    DashedLine,
    Dot,
    FadeIn,
    FadeOut,
    Flash,
    Group,
    LaggedStart,
    LEFT,
    Line,
    MovingCameraScene,
    MoveAlongPath,
    PI,
    Polygon,
    Rectangle,
    ReplacementTransform,
    Restore,
    RIGHT,
    Rotate,
    Square,
    Succession,
    Text,
    UP,
    VGroup,
    VMobject,
    Write,
    config,
)

from config.cue_manager import CueManager
from config.theme import (
    BACKGROUND_COLOR,
    COLOR_ALGEBRA,
    COLOR_CROSS_LINK,
    COLOR_DATA,
    COLOR_EXTENDED,
    COLOR_GEOMETRY,
    COLOR_INK,
    COLOR_MUTED,
    FONT,
    FRAME_RATE,
    PIXEL_HEIGHT,
    PIXEL_WIDTH,
    STAGE_BOTTOM_LIMIT,
    STAGE_Y,
    ensure_output_dir,
)

config.pixel_width = PIXEL_WIDTH
config.pixel_height = PIXEL_HEIGHT
config.frame_rate = FRAME_RATE
config.background_color = BACKGROUND_COLOR


# ---------------------------------------------------------------------------
# 小工具
# ---------------------------------------------------------------------------
def stage_center(x: float = 0.0, dy: float = 0.0) -> np.ndarray:
    return np.array([x, STAGE_Y + dy, 0.0])


def chip(label: str, color: str) -> Group:
    """小關鍵詞膠囊（圓角框＋字）。"""
    text = Text(label, font=FONT, font_size=26, color=color)
    box = (
        Rectangle(width=text.width + 0.5, height=text.height + 0.34)
        .set_stroke(color, 1.6)
        .set_fill(color, 0.12)
    )
    box.move_to(text.get_center())
    return Group(box, text)


def beam(start: np.ndarray, end: np.ndarray, color: str, width: float = 3.0) -> Line:
    return Line(start, end, color=color, stroke_width=width)


def pulse(mobj, cycles: int = 2, amount: float = 1.08, step: float = 0.45, cue=None) -> None:
    """呼吸脈衝微動態：放大→縮回。"""
    for _ in range(cycles):
        cue.play(mobj.animate.scale(amount), run_time=step)
        cue.play(mobj.animate.scale(1 / amount), run_time=step)


class RestoreCamera(Succession):
    """鏡頭返回 save_state() 嗰刻。"""

    def __init__(self, scene, **kwargs) -> None:
        super().__init__(Restore(scene.camera.frame), **kwargs)


class EP00MacroCurriculumMap(MovingCameraScene):
    # 每段時長（秒）＝旁白段落邊界；close_cue 會自動補足
    DUR = [22.0, 21.45, 23.15, 22.25, 19.55, 23.65, 10.9, 11.1]

    def construct(self) -> None:
        ensure_output_dir()
        self.cue = CueManager(self)

        self._a1_intro()
        self._a2_map()
        self._a3_algebra()
        self._a4_geometry()
        self._a5_data()
        self._a6_section_b()
        self._a7_extended()
        self._a8_ending()

        path = self.cue.export_markdown()
        print("[EP00] cue sheet ->", path)
        print("[EP00] total scheduled seconds:", self.cue.now)

    # ------------------------------------------------------------------
    # A1 0.00–23.35　序幕：數學係咩？
    # ------------------------------------------------------------------
    def _a1_intro(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="數學係咩？",
            label_en="What is Mathematics?",
            narration=(
                "好多同學一提起數學，腦海入面即刻浮現一大堆要死背嘅公式，"
                "同埋計極都計唔完嘅數字。但其實數學從來都唔係「背公式」咁簡單。"
                "如果用一句話講晒：數學，其實係一套用符號、空間同數據，"
                "去精準描述世界點樣運作嘅語言。"
            ),
            visual="問號呼吸脈衝 → 變形做「數學」二字 → 鏡頭聚焦 → 正弦曲線畫出，光點沿線滑行",
            sfx_tag="intro_whoosh",
        )

        q = Text("?", font=FONT, font_size=150, color=COLOR_INK).move_to(stage_center())
        self.camera.frame.save_state()
        self.cue.play(FadeIn(q, scale=0.6), run_time=1.0)
        pulse(q, cycles=3, amount=1.08, step=0.5, cue=cue)

        title = Text("數學", font=FONT, font_size=110, color=COLOR_INK).move_to(stage_center())
        ring = Circle(radius=2.05, color=COLOR_ALGEBRA, stroke_width=3.0).move_to(stage_center())
        self.cue.play(ReplacementTransform(q, title), run_time=1.2)
        self.cue.play(Create(ring), run_time=0.9)
        pulse(ring, cycles=2, amount=1.05, step=0.5, cue=cue)

        self.cue.play(self.camera.frame.animate.scale(0.9).move_to(stage_center()), run_time=1.0)
        self.cue.play(RestoreCamera(self), run_time=1.0)

        axes = Axes(
            x_range=[-3.6, 3.6, 1],
            y_range=[-1.4, 1.4, 1],
            x_length=7.2,
            y_length=2.6,
            tips=False,
            axis_config={"stroke_color": COLOR_MUTED, "stroke_width": 1.4},
        ).move_to(stage_center(0, -0.2))
        curve = axes.plot(lambda x: 0.95 * np.sin(1.6 * x), color=COLOR_ALGEBRA, stroke_width=4)
        self.cue.play(FadeOut(title), FadeOut(ring), Create(axes), run_time=0.9)
        self.cue.play(Create(curve), run_time=1.6)

        running_dot = Dot(axes.c2p(-3.6, 0), radius=0.07, color=COLOR_ALGEBRA)
        path_pts = [axes.c2p(x, 0.95 * np.sin(1.6 * x)) for x in np.linspace(-3.6, 3.6, 120)]
        path = VMobject().set_points_smoothly(path_pts)
        self.cue.play(MoveAlongPath(running_dot, path), run_time=2.2)
        pulse(running_dot, cycles=1, amount=1.5, step=0.3, cue=cue)

        bottom = cue.check_stage_bounds(axes, STAGE_BOTTOM_LIMIT)
        print("[EP00] A1 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(axes, curve, running_dot)), run_time=0.7)
        cue.close_cue(min_duration=22.0)

    # ------------------------------------------------------------------
    # A2 23.35–45.70　DSE 全景圖：三大範疇＋延伸 M1／M2
    # ------------------------------------------------------------------
    def _a2_map(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="DSE 全景圖",
            label_en="The DSE Mathematics Map",
            narration=(
                "放返落香港 DSE 課程入面，其實教育局同考評局都係圍繞住呢三個核心概念，"
                "將成個中學數學拆成「必修部分」嘅三大範疇："
                "數與代數、度量圖形與空間、仲有數據處理。"
                "另外再加外圍進階嘅延伸部分 M1 同 M2，組成一張好清晰嘅知識全景圖。"
            ),
            visual="三大範疇彩色大陸逐塊亮起 → 延伸 M1／M2 紫色衛星由外圍接入 → 整張地圖脈衝",
            sfx_tag="map_assemble",
        )

        blobs = Group(
            self._continent("數與代數", COLOR_ALGEBRA, stage_center(-3.9, 0.7)),
            self._continent("度量・空間", COLOR_GEOMETRY, stage_center(0, 0.7)),
            self._continent("數據處理", COLOR_DATA, stage_center(3.9, 0.7)),
        )
        self.cue.play(LaggedStart(*[FadeIn(b, scale=0.6) for b in blobs], lag_ratio=0.3), run_time=1.6)
        pulse(blobs[0], cycles=1, amount=1.06, step=0.4, cue=cue)
        pulse(blobs[1], cycles=1, amount=1.06, step=0.4, cue=cue)
        pulse(blobs[2], cycles=1, amount=1.06, step=0.4, cue=cue)

        m1 = Dot(stage_center(-5.6, 2.1), radius=0.26, color=COLOR_EXTENDED)
        m2 = Dot(stage_center(5.6, 2.1), radius=0.26, color=COLOR_EXTENDED)
        m1_lbl = Text("M1", font=FONT, font_size=24, color=COLOR_EXTENDED).next_to(m1, UP, buff=0.18)
        m2_lbl = Text("M2", font=FONT, font_size=24, color=COLOR_EXTENDED).next_to(m2, UP, buff=0.18)
        ext_lbl = Text("延伸部分", font=FONT, font_size=20, color=COLOR_EXTENDED).move_to(stage_center(0, 2.2))
        b1 = beam(blobs[0].get_center(), m1.get_center(), COLOR_EXTENDED, 2.5)
        b2 = beam(blobs[2].get_center(), m2.get_center(), COLOR_EXTENDED, 2.5)
        self.cue.play(
            Create(b1), Create(b2), FadeIn(m1), FadeIn(m2), Write(m1_lbl), Write(m2_lbl), Write(ext_lbl),
            run_time=1.2,
        )
        pulse(ext_lbl, cycles=1, amount=1.12, step=0.4, cue=cue)

        bottom = cue.check_stage_bounds(blobs, STAGE_BOTTOM_LIMIT)
        print("[EP00] A2 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(blobs, m1, m2, m1_lbl, m2_lbl, ext_lbl, b1, b2)), run_time=0.7)
        cue.close_cue(min_duration=21.45)

    @staticmethod
    def _continent(label: str, color: str, centre: np.ndarray) -> Group:
        blob = Circle(radius=1.5, color=color, stroke_width=3.5).move_to(centre)
        blob.set_fill(color, opacity=0.16)
        text = Text(label, font=FONT, font_size=26, color=COLOR_INK).move_to(centre)
        return Group(blob, text)

    # ------------------------------------------------------------------
    # A3 45.70–69.75　數與代數
    # ------------------------------------------------------------------
    def _a3_algebra(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="數與代數",
            label_en="Number & Algebra",
            narration=(
                "首先我哋睇第一大範疇：數與代數。由中一學解方程、聯立方程，"
                "去到高中接觸二次函數、圖像變換、Log 同埋等差等比數列。"
                "好多同學覺得好抽象，其實佢背後只係做緊一件事："
                "用代數符號去捕捉數字之間嘅變化規律同極值。"
            ),
            visual="數線起建＋光點跳步 → 拋物線寫出 → 變形成直線 → 關鍵詞膠囊彈出",
            sfx_tag="section_chime_algebra",
        )

        nline = Line(stage_center(-5.4, -0.9), stage_center(5.4, -0.9), color=COLOR_ALGEBRA, stroke_width=3)
        ticks = VGroup()
        labels = VGroup()
        for n in range(-5, 6):
            x = stage_center(-5.4, -0.9) + RIGHT * (n + 5) * (10.8 / 10)
            ticks.add(Line(x, x + 0.14 * np.array([0, 1, 0]), color=COLOR_ALGEBRA, stroke_width=2.5))
            if n in (-5, 0, 5):
                labels.add(
                    Text(str(n), font=FONT, font_size=20, color=COLOR_MUTED).next_to(x, DOWN, buff=0.18)
                )
        dot = Dot(stage_center(-5.4, -0.9), radius=0.1, color=COLOR_INK)
        self.cue.play(Create(nline), Create(ticks), FadeIn(labels), run_time=1.2)
        self.cue.play(dot.animate.move_to(stage_center(-1.08, -0.9)), run_time=0.7)
        pulse(dot, cycles=1, amount=1.6, step=0.3, cue=cue)
        self.cue.play(dot.animate.move_to(stage_center(2.16, -0.9)), run_time=0.7)

        axes = Axes(
            x_range=[-3, 3, 1],
            y_range=[-0.5, 6, 1],
            x_length=6.4,
            y_length=3.1,
            tips=False,
            axis_config={"stroke_color": COLOR_MUTED, "stroke_width": 1.4},
        ).move_to(stage_center(0, 0.55))
        parabola = axes.plot(lambda x: x ** 2, color=COLOR_ALGEBRA, stroke_width=4)
        linear = axes.plot(lambda x: 2 * x + 1, color=COLOR_INK, stroke_width=2.5)
        self.cue.play(Create(axes), run_time=0.9)
        self.cue.play(Create(parabola), run_time=1.5)
        eq = Text("f(x) = x²", font=FONT, font_size=30, color=COLOR_ALGEBRA).move_to(stage_center(4.4, 1.7))
        self.cue.play(Write(eq), run_time=0.8)
        pulse(eq, cycles=1, amount=1.1, step=0.4, cue=cue)
        self.cue.play(ReplacementTransform(parabola, linear), run_time=1.3)
        eq2 = Text("f(x) = 2x + 1", font=FONT, font_size=30, color=COLOR_ALGEBRA).move_to(eq)
        self.cue.play(ReplacementTransform(eq, eq2), run_time=0.6)

        chips = Group(
            chip("二次函數", COLOR_ALGEBRA),
            chip("Log", COLOR_ALGEBRA),
            chip("等差等比", COLOR_ALGEBRA),
        ).arrange(RIGHT, buff=0.5).move_to(stage_center(-3.7, -1.35))
        self.cue.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in chips], lag_ratio=0.25), run_time=1.0)

        bottom = cue.check_stage_bounds(Group(nline, labels, axes, chips), STAGE_BOTTOM_LIMIT)
        print("[EP00] A3 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(nline, ticks, labels, dot, axes, linear, eq2, chips)), run_time=0.7)
        cue.close_cue(min_duration=23.15)

    # ------------------------------------------------------------------
    # A4 69.75–92.90　度量、圖形與空間
    # ------------------------------------------------------------------
    def _a4_geometry(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="度量・圖形・空間",
            label_en="Measures, Shape & Space",
            narration=(
                "跟住第二個範疇，就係度量、圖形與空間。包括大家最常見嘅圓嘅性質、"
                "平面幾何證明，仲有考起好多人嘅 3D 立體三角學同坐標幾何。"
                "呢部分訓練緊我哋點樣將立體空間拆解，"
                "再用嚴謹嘅邏輯一步步推導出角度同距離。"
            ),
            visual="圓旋轉 → 變形做三角形 → 畢氏小圖＋公式 → 角度弧張開",
            sfx_tag="section_chime_geometry",
        )

        circle = Circle(radius=1.6, color=COLOR_GEOMETRY, stroke_width=5).move_to(stage_center(0, 0.5))
        self.cue.play(Create(circle), run_time=1.2)
        self.cue.play(Rotate(circle, angle=PI / 3), run_time=0.9)

        tri = Polygon(
            stage_center(-1.8, -0.55), stage_center(1.8, -0.55), stage_center(0, 1.6),
            stroke_color=COLOR_GEOMETRY, stroke_width=5, fill_color=COLOR_GEOMETRY, fill_opacity=0.10,
        )
        self.cue.play(ReplacementTransform(circle, tri), run_time=1.2)
        pulse(tri, cycles=1, amount=1.05, step=0.5, cue=cue)

        right_tri = Polygon(
            stage_center(-4.9, -0.4), stage_center(-2.9, -0.4), stage_center(-4.9, 1.0),
            stroke_color=COLOR_GEOMETRY, stroke_width=3.5, fill_color=COLOR_GEOMETRY, fill_opacity=0.16,
        )
        sq_a = (
            Square(side_length=1.9)
            .set_stroke(COLOR_GEOMETRY, 2)
            .set_fill(COLOR_GEOMETRY, 0.12)
            .move_to(stage_center(-3.9, -1.35))
        )
        sq_b = (
            Square(side_length=1.4)
            .rotate(PI / 2)
            .set_stroke(COLOR_GEOMETRY, 2)
            .set_fill(COLOR_GEOMETRY, 0.12)
            .move_to(stage_center(-5.75, 0.3))
        )
        pyth = Text("a² + b² = c²", font=FONT, font_size=30, color=COLOR_GEOMETRY).move_to(
            stage_center(-3.9, 1.55)
        )
        self.cue.play(FadeIn(right_tri), Create(sq_a), Create(sq_b), Write(pyth), run_time=1.4)

        angle = Arc(
            radius=1.1, start_angle=0, angle=PI / 2, color=COLOR_GEOMETRY, stroke_width=4,
            arc_center=stage_center(3.1, -0.4),
        )
        ray = Line(stage_center(3.1, -0.4), stage_center(4.6, -0.4), color=COLOR_MUTED, stroke_width=2.5)
        self.cue.play(Create(ray), Create(angle), run_time=1.0)
        self.cue.play(Rotate(angle, about_point=stage_center(3.1, -0.4), angle=PI / 2), run_time=1.0)

        chips = Group(
            chip("圓嘅性質", COLOR_GEOMETRY),
            chip("3D 三角學", COLOR_GEOMETRY),
            chip("坐標幾何", COLOR_GEOMETRY),
        ).arrange(RIGHT, buff=0.5).move_to(stage_center(3.3, 1.9))
        self.cue.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in chips], lag_ratio=0.25), run_time=1.0)

        bottom = cue.check_stage_bounds(Group(tri, right_tri, sq_a, sq_b, pyth, ray, chips), STAGE_BOTTOM_LIMIT)
        print("[EP00] A4 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(tri, right_tri, sq_a, sq_b, pyth, ray, angle, chips)), run_time=0.7)
        cue.close_cue(min_duration=22.25)

    # ------------------------------------------------------------------
    # A5 92.90–113.35　數據處理
    # ------------------------------------------------------------------
    def _a5_data(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="數據處理",
            label_en="Data Handling",
            narration=(
                "第三個範疇係數據處理，亦都係同現實生活最貼近嘅部分。"
                "無論係排列組合 nCr、nPr，定係概率、標準差同常態分佈，"
                "全部都係教我哋點樣喺充滿唔確定性嘅世界入面，"
                "從數據睇出趨勢，做最理性嘅判斷。"
            ),
            visual="柱狀圖逐支長起 → 變形成鐘形曲線 → 平均數 μ 虛線出現並脈衝",
            sfx_tag="section_chime_data",
        )

        base_y = stage_center(0, -1.05)
        heights = [0.5, 1.0, 1.6, 2.3, 1.9, 1.1, 0.6]
        bars = VGroup()
        n = len(heights)
        for i, h in enumerate(heights):
            x = -4.2 + i * (8.4 / (n - 1))
            bar = (
                Rectangle(width=0.62, height=h)
                .set_stroke(COLOR_DATA, 2)
                .set_fill(COLOR_DATA, 0.35)
            )
            bar.align_to(base_y, DOWN).shift(RIGHT * x)
            bars.add(bar)
        floor = Line(stage_center(-4.8, -1.05), stage_center(4.8, -1.05), color=COLOR_MUTED, stroke_width=2)

        self.cue.play(Create(floor), run_time=0.6)
        self.cue.play(LaggedStart(*[FadeIn(b, shift=UP * 0.3) for b in bars], lag_ratio=0.18), run_time=1.4)

        axes = Axes(
            x_range=[-3.4, 3.4, 1],
            y_range=[0, 2.6, 1],
            x_length=8.4,
            y_length=2.9,
            tips=False,
            axis_config={"stroke_color": COLOR_MUTED, "stroke_width": 1.4},
        ).move_to(stage_center(0, 0.35))
        bell = axes.plot(lambda x: 2.2 * np.exp(-((x ** 2) / 1.6)), color=COLOR_DATA, stroke_width=4.5)
        mean_line = DashedLine(axes.c2p(0, 0), axes.c2p(0, 2.3), color=COLOR_INK, stroke_width=2)
        mean_lbl = Text("標準差 σ・平均數 μ", font=FONT, font_size=24, color=COLOR_INK).next_to(
            axes.c2p(0, 2.3), UP, buff=0.16
        )

        self.cue.play(ReplacementTransform(bars, bell), FadeOut(floor), run_time=1.7)
        self.cue.play(Create(mean_line), Write(mean_lbl), run_time=0.9)
        pulse(mean_lbl, cycles=1, amount=1.12, step=0.4, cue=cue)

        chips = Group(
            chip("nCr・nPr", COLOR_DATA),
            chip("概率", COLOR_DATA),
            chip("常態分佈", COLOR_DATA),
        ).arrange(RIGHT, buff=0.5).move_to(stage_center(-4.0, -1.35))
        self.cue.play(LaggedStart(*[FadeIn(c, shift=UP * 0.2) for c in chips], lag_ratio=0.25), run_time=1.0)

        bottom = cue.check_stage_bounds(Group(axes, mean_lbl, chips), STAGE_BOTTOM_LIMIT)
        print("[EP00] A5 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(axes, bell, mean_line, mean_lbl, chips)), run_time=0.7)
        cue.close_cue(min_duration=19.55)

    # ------------------------------------------------------------------
    # A6 113.35–137.90　乙部・跨課題（5** 分水嶺）
    # ------------------------------------------------------------------
    def _a6_section_b(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="乙部・跨課題",
            label_en="Section B · Cross-Topic",
            narration=(
                "講到 DSE 數學想拎 5* 甚至 5**，最大嘅分水嶺一定係卷一乙部 Section B。"
                "考評局好少只係單獨考一個課題，而係會將三大範疇撈埋一齊考："
                "例如用坐標幾何結合二次函數極值，"
                "又或者將概率同等比數列無限項求和連埋一齊。"
                "只要你睇穿呢張全景圖嘅脈絡，見到長題目就唔會再覺得無從入手。"
            ),
            visual="三色節點亮起 → 珊瑚紅光束交匯 → 兩條跨課題例題膠囊彈出 → 星點脈衝",
            sfx_tag="cross_pulse",
        )

        a = Dot(stage_center(-4.3, 1.4), radius=0.3, color=COLOR_ALGEBRA)
        g = Dot(stage_center(4.3, 1.4), radius=0.3, color=COLOR_GEOMETRY)
        d = Dot(stage_center(0, -0.6), radius=0.3, color=COLOR_DATA)
        centre = stage_center(0, 0.9)
        star = Dot(centre, radius=0.22, color=COLOR_CROSS_LINK)
        lbl = Text("Section B・5** 分水嶺", font=FONT, font_size=26, color=COLOR_CROSS_LINK).next_to(
            star, UP, buff=0.3
        )

        self.cue.play(FadeIn(a), FadeIn(g), FadeIn(d), run_time=0.8)
        self.cue.play(
            Create(beam(a.get_center(), centre, COLOR_CROSS_LINK, 3)),
            Create(beam(g.get_center(), centre, COLOR_CROSS_LINK, 3)),
            Create(beam(d.get_center(), centre, COLOR_CROSS_LINK, 3)),
            run_time=1.3,
        )
        self.cue.play(FadeIn(star), Write(lbl), run_time=0.8)
        self.cue.play(Flash(star, color=COLOR_CROSS_LINK), run_time=0.6)
        pulse(star, cycles=1, amount=1.3, step=0.5, cue=cue)

        ex = Group(
            chip("坐標幾何 × 二次極值", COLOR_CROSS_LINK),
            chip("概率 × 等比級數求和", COLOR_CROSS_LINK),
        ).arrange(DOWN, buff=0.25).move_to(stage_center(4.1, -0.5))
        self.cue.play(LaggedStart(*[FadeIn(c, shift=LEFT * 0.3) for c in ex], lag_ratio=0.3), run_time=1.0)

        bottom = cue.check_stage_bounds(Group(d, lbl, star, ex), STAGE_BOTTOM_LIMIT)
        print("[EP00] A6 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(a, g, d, star, lbl, ex)), run_time=0.7)
        cue.close_cue(min_duration=23.65)

    # ------------------------------------------------------------------
    # A7 137.90–149.70　延伸部分：升級武器庫
    # ------------------------------------------------------------------
    def _a7_extended(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="延伸 M1／M2",
            label_en="Extended Modules M1 / M2",
            narration=(
                "至於有修讀 M1 或者 M2 嘅同學，延伸部分就好似幫你升級武器庫："
                "用微積分、矩陣同進階統計去處理更複雜嘅變化率同模型。"
            ),
            visual="M1／M2 紫色節點亮起 → 微積分／矩陣／進階統計武器卡逐一裝上",
            sfx_tag="extend_rise",
        )

        m1 = Dot(stage_center(-2.6, 0.8), radius=0.3, color=COLOR_EXTENDED)
        m2 = Dot(stage_center(2.6, 0.8), radius=0.3, color=COLOR_EXTENDED)
        m1_lbl = Text("M1 微積分與統計", font=FONT, font_size=24, color=COLOR_EXTENDED).next_to(m1, UP, buff=0.24)
        m2_lbl = Text("M2 代數與微積分", font=FONT, font_size=24, color=COLOR_EXTENDED).next_to(m2, UP, buff=0.24)
        self.cue.play(FadeIn(m1), FadeIn(m2), Write(m1_lbl), Write(m2_lbl), run_time=0.9)

        arsenal = Group(
            chip("微積分", COLOR_EXTENDED),
            chip("矩陣", COLOR_EXTENDED),
            chip("進階統計", COLOR_EXTENDED),
        ).arrange(RIGHT, buff=0.55).move_to(stage_center(0, -0.8))
        self.cue.play(LaggedStart(*[FadeIn(c, scale=0.7) for c in arsenal], lag_ratio=0.3), run_time=1.1)
        pulse(arsenal, cycles=1, amount=1.05, step=0.5, cue=cue)
        self.cue.play(Flash(m1, color=COLOR_EXTENDED), Flash(m2, color=COLOR_EXTENDED), run_time=0.6)

        bottom = cue.check_stage_bounds(Group(m1, m2, m1_lbl, m2_lbl, arsenal), STAGE_BOTTOM_LIMIT)
        print("[EP00] A7 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(m1, m2, m1_lbl, m2_lbl, arsenal)), run_time=0.6)
        cue.close_cue(min_duration=10.9)

    # ------------------------------------------------------------------
    # A8 149.70–174.0　收結：全景星圖 ＋ EP.01 預告
    # ------------------------------------------------------------------
    def _a8_ending(self) -> None:
        cue = self.cue
        cue.open_cue(
            label_zh="EP.01 預告",
            label_en="Next: Number & Algebra",
            narration=(
                "喺呢個教學系列，我哋會由淺入深逐個板塊拆解。準備好未？"
                "下一集 EP.01，我哋正式由「數與代數」出發！"
            ),
            visual="全景星圖節點依次亮起 → 星座連線 → 系列標題 → EP.01 字卡＋鏡頭聚焦收結",
            sfx_tag="outro_chime",
        )

        nodes = VGroup(
            Dot(stage_center(-4.6, 1.5), radius=0.24, color=COLOR_ALGEBRA),
            Dot(stage_center(-1.9, 1.9), radius=0.24, color=COLOR_ALGEBRA),
            Dot(stage_center(0.9, 1.75), radius=0.24, color=COLOR_GEOMETRY),
            Dot(stage_center(3.7, 1.45), radius=0.24, color=COLOR_GEOMETRY),
            Dot(stage_center(4.9, 0.55), radius=0.24, color=COLOR_DATA),
            Dot(stage_center(2.4, -0.15), radius=0.24, color=COLOR_DATA),
            Dot(stage_center(-0.9, -0.05), radius=0.24, color=COLOR_EXTENDED),
            Dot(stage_center(-3.6, -0.2), radius=0.24, color=COLOR_EXTENDED),
        )
        links = VGroup()
        for i in range(len(nodes) - 1):
            links.add(beam(nodes[i].get_center(), nodes[i + 1].get_center(), COLOR_MUTED, 1.6))
        links.add(beam(nodes[0].get_center(), nodes[-1].get_center(), COLOR_CROSS_LINK, 1.8))

        self.cue.play(LaggedStart(*[FadeIn(nd, scale=0.5) for nd in nodes], lag_ratio=0.15), run_time=1.5)
        self.cue.play(LaggedStart(*[Create(ln) for ln in links], lag_ratio=0.15), run_time=1.7)

        title = Text("DSE 數學全景圖", font=FONT, font_size=54, color=COLOR_INK).move_to(stage_center(0, -0.95))
        sub = Text("EP.01　數與代數・即將出發", font=FONT, font_size=28, color=COLOR_ALGEBRA).next_to(
            title, DOWN, buff=0.28
        )
        self.cue.play(Write(title), FadeIn(sub, shift=UP * 0.2), run_time=1.3)
        pulse(sub, cycles=1, amount=1.08, step=0.5, cue=cue)

        self.cue.play(self.camera.frame.animate.scale(0.92).move_to(stage_center(0, 0.1)), run_time=1.2)
        self.cue.wait(1.0)
        self.cue.play(self.camera.frame.animate.scale(1 / 0.92).move_to(np.array([0, 0, 0])), run_time=1.2)

        bottom = cue.check_stage_bounds(Group(nodes, title, sub), STAGE_BOTTOM_LIMIT)
        print("[EP00] A8 stage bottom y =", round(bottom, 3))
        self.cue.play(FadeOut(Group(nodes, links, title, sub)), run_time=0.9)
        cue.close_cue(min_duration=11.1)
