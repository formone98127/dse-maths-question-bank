# -*- coding: utf-8 -*-
"""GuideTextManager：底部兩行字幕膠囊框管理＋音效時間軸匯出。

職責
----
1. 喺 GUIDE_Y 位置顯示半透明圓角膠囊底框＋兩行繁體中文導引文字。
2. 文字超過安全寬度自動縮放（防溢出）；切換時平滑淡入淡出＋微幅位移。
3. 每次切換記錄精確時間戳記（由本類自累計嘅時間軸計，同 render 帧一致），
   片尾 export 成 ``output/sfx_markers.json``（後期音效對齊用）。

時間軸原則：呢個 manager 係「全片唯一」推進敘事時鐘嘅地方——場景嘅動畫
一律經 ``manager.play()`` / ``manager.wait()`` 行，令 timestamp 同畫面
時間碼 1:1 對齊，唔靠肉眼估。
"""

from __future__ import annotations

import json
from typing import Iterable, Optional

from manim import (
    DOWN,
    UP,
    AnimationGroup,
    Circle,
    FadeIn,
    FadeOut,
    Group,
    RoundedRectangle,
    Text,
    VGroup,
    LaggedStart,
)

from config.theme import (
    BACKGROUND_COLOR,
    COLOR_CAPSULE_FILL,
    COLOR_CAPSULE_STROKE,
    COLOR_INK,
    FONT,
    GUIDE_CAPSULE_HEIGHT,
    GUIDE_DEFAULT_READ_TIME,
    GUIDE_ENTER_SHIFT,
    GUIDE_EXIT_SHIFT,
    GUIDE_FADE_SHIFT,
    GUIDE_FONT_SIZE,
    GUIDE_LINE_SPACING,
    GUIDE_MAX_TEXT_WIDTH,
    GUIDE_Y,
    SFX_MARKERS_PATH,
    ensure_output_dir,
)


class GuideTextManager:
    """底部兩行字幕膠囊＋音效時間軸。"""

    def __init__(self, scene, sfx_path=None) -> None:
        self.scene = scene
        self.sfx_path = sfx_path or SFX_MARKERS_PATH
        self._timeline: list[dict] = []
        self._t = 0.0            # 已排程時間（秒），＝畫面時間碼
        self._capsule: Optional[RoundedRectangle] = None
        self._text_group: Optional[VGroup] = None
        self._current: Optional[Group] = None

    # ------------------------------------------------------------------
    # 時間軸原語（場景動畫一律經過呢度，保證時間碼對齊）
    # ------------------------------------------------------------------
    def play(self, *animations, **kwargs) -> None:
        run_time = float(kwargs.pop("run_time", 1.0))
        self.scene.play(*animations, run_time=run_time, **kwargs)
        self._t += run_time

    def wait(self, duration: float) -> None:
        self.scene.wait(duration)
        self._t += duration

    @property
    def now(self) -> float:
        return round(self._t, 3)

    # ------------------------------------------------------------------
    # 字幕
    # ------------------------------------------------------------------
    def _safe_text(self, content: str) -> Text:
        txt = Text(content, font=FONT, font_size=GUIDE_FONT_SIZE, color=COLOR_INK)
        if txt.width > GUIDE_MAX_TEXT_WIDTH:
            txt.scale_to_fit_width(GUIDE_MAX_TEXT_WIDTH)
        return txt

    def _build_block(self, lines: Iterable[str]) -> Group:
        texts = VGroup(*[self._safe_text(x) for x in lines]).arrange(DOWN, buff=GUIDE_LINE_SPACING)
        pad_x = 0.55
        pad_y = 0.22
        capsule = RoundedRectangle(
            corner_radius=GUIDE_CAPSULE_HEIGHT / 2,
            width=max(texts.width + pad_x * 2, 4.6),
            height=GUIDE_CAPSULE_HEIGHT,
            stroke_color=COLOR_CAPSULE_STROKE,
            stroke_width=1.2,
            fill_color=COLOR_CAPSULE_FILL,
            fill_opacity=0.72,
        )
        capsule.move_to([0, GUIDE_Y, 0])
        # 半透明暗底之下先睇得到字：膠囊用背景同色系但提亮一級
        capsule.set_fill(COLOR_CAPSULE_FILL, opacity=0.72)
        texts.move_to(capsule.get_center())
        block = Group(capsule, texts)
        # 安全邊界：塊嘅頂底都唔可以越出 frame 下半區
        return block

    def show(
        self,
        line1: str,
        line2: str = "",
        *,
        sfx_tag: str = "guide_swish",
        read_time: float = GUIDE_DEFAULT_READ_TIME,
        fade: float = 0.45,
    ) -> None:
        """淡出舊字幕 → 淡入新字幕（微幅位移）→ 停留 read_time。

        時間戳記記喺「新字幕完全出現」嗰一刻（片頭切換點），方便後期對音效。
        """
        new_block = self._build_block([x for x in (line1, line2) if x])

        if self._current is not None:
            self.play(
                AnimationGroup(
                    FadeOut(self._current, shift=DOWN * GUIDE_EXIT_SHIFT),
                    LaggedStart(FadeIn(new_block, shift=UP * GUIDE_ENTER_SHIFT)),
                ),
                run_time=fade,
            )
            self.scene.remove(self._current)
        else:
            self.play(FadeIn(new_block, shift=UP * GUIDE_ENTER_SHIFT), run_time=fade)
        self._current = new_block

        self._timeline.append(
            {
                "t": round(self._t, 3),
                "event": "guide",
                "sfx_tag": sfx_tag,
                "line1": line1,
                "line2": line2,
            }
        )
        self.wait(max(read_time - fade, 0.05))

    def export(self, path=None) -> str:
        """寫出 sfx_markers.json（含片長），回傳路徑字串。"""
        out = path or self.sfx_path
        ensure_output_dir()
        payload = {
            "video": "EP.00 宏觀導論片：其實數學是什麼？暨 DSE 數學全景圖",
            "pixel": "1920x1080",
            "fps": 60,
            "background": BACKGROUND_COLOR,
            "total_seconds": round(self._t, 3),
            "markers": self._timeline,
        }
        with open(out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return str(out)

    # ------------------------------------------------------------------
    # 舞台安全邊界
    # ------------------------------------------------------------------
    @staticmethod
    def check_stage_bounds(mobject, limit: float) -> float:
        """舞台元素底邊唔可以低過 limit；回傳實際底邊 y（方便 assert 用）。

        呢個係機器檢查，唔靠肉眼——舞台上任何嘢越界即刻 raise。
        """
        bottom = mobject.get_bottom()[1]
        if bottom < limit:
            raise ValueError(
                f"stage element crosses bottom guide zone: bottom y={bottom:.3f} < limit {limit}"
            )
        return bottom
