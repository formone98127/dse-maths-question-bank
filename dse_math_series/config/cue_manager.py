# -*- coding: utf-8 -*-
"""CueManager：旁白驅動版嘅底部重點標籤＋錄音提詞對齊表。

同靜音版（guide_manager.py）嘅分別
----------------------------------
1. 底部只出**極簡核心概念金句**：一行中文重點標題＋一行英文關鍵詞副標，
   唔會長篇大論，避免同真人旁白搶注意力。
2. 每個視覺段落記錄一條 cue：精確時間戳（MM:SS.ms）、段落時長（秒）、
   畫面動態提示、同對應嘅**香港廣東話自然口語旁白講稿**。
3. 渲染完成 export ``output/voiceover_cue_sheet.md``（Markdown 提詞表），
   俾創作者錄音同剪輯對齊。

時間軸原則不變：全片動畫一律經 ``cue.play()`` / ``cue.wait()`` 行，
時間碼同畫面 1:1 對齊。
"""

from __future__ import annotations

from typing import Optional

from manim import (
    DOWN,
    UP,
    FadeIn,
    FadeOut,
    Group,
    RoundedRectangle,
    Text,
    VGroup,
)

from config.theme import (
    COLOR_CAPSULE_FILL,
    COLOR_CAPSULE_STROKE,
    COLOR_INK,
    COLOR_MUTED,
    FONT,
    GUIDE_CAPSULE_HEIGHT,
    GUIDE_ENTER_SHIFT,
    GUIDE_EXIT_SHIFT,
    GUIDE_MAX_TEXT_WIDTH,
    GUIDE_Y,
    SFX_MARKERS_PATH,
    ensure_output_dir,
)

CUE_SHEET_PATH = None  # 由 theme 匯入時延遲設定（避免循環）


def _cue_sheet_path() -> str:
    from pathlib import Path

    from config.theme import PROJECT_ROOT

    return str(PROJECT_ROOT / "output" / "voiceover_cue_sheet.md")


def _fmt_ts(seconds: float) -> str:
    """秒 → MM:SS.ms（提詞表用）。"""
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:05.2f}"


class CueManager:
    """底部重點標籤＋旁白 cue 時間軸。"""

    def __init__(self, scene, sheet_path: Optional[str] = None) -> None:
        self.scene = scene
        self.sheet_path = sheet_path or _cue_sheet_path()
        self.sfx_path = SFX_MARKERS_PATH
        self._cues: list[dict] = []
        self._t = 0.0
        self._current: Optional[Group] = None
        self._label_index = 0

    # ------------------------------------------------------------------
    # 時間軸原語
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
    # 底部重點標籤（1 行中文＋1 行英文關鍵詞）
    # ------------------------------------------------------------------
    def _safe_text(self, content: str, size: float, color) -> Text:
        txt = Text(content, font=FONT, font_size=size, color=color)
        if txt.width > GUIDE_MAX_TEXT_WIDTH:
            txt.scale_to_fit_width(GUIDE_MAX_TEXT_WIDTH)
        return txt

    def _build_label(self, zh: str, en: str) -> Group:
        zh_txt = self._safe_text(zh, 32, COLOR_INK)
        en_txt = self._safe_text(en, 19, COLOR_MUTED)
        block = VGroup(zh_txt, en_txt).arrange(DOWN, buff=0.13)
        capsule = RoundedRectangle(
            corner_radius=GUIDE_CAPSULE_HEIGHT / 2,
            width=max(block.width + 1.0, 5.2),
            height=GUIDE_CAPSULE_HEIGHT + 0.1,
            stroke_color=COLOR_CAPSULE_STROKE,
            stroke_width=1.2,
        )
        capsule.set_fill(COLOR_CAPSULE_FILL, opacity=0.78)
        capsule.move_to([0, GUIDE_Y, 0])
        block.move_to(capsule.get_center())
        return Group(capsule, block)

    def set_label(self, zh: str, en: str, *, fade: float = 0.45) -> None:
        """切換底部重點標籤（淡出舊→淡入新，微幅位移）。"""
        new_block = self._build_label(zh, en)
        if self._current is not None:
            self.play(
                FadeOut(self._current, shift=DOWN * GUIDE_EXIT_SHIFT), run_time=fade
            )
            self.scene.remove(self._current)
        self.play(FadeIn(new_block, shift=UP * GUIDE_ENTER_SHIFT), run_time=fade)
        self._current = new_block

    # ------------------------------------------------------------------
    # Cue 記錄
    # ------------------------------------------------------------------
    def open_cue(
        self,
        *,
        label_zh: str,
        label_en: str,
        narration: str,
        visual: str,
        sfx_tag: str = "",
    ) -> None:
        """開新一條 cue：切標籤＋記錄起點。段落時長喺 close_cue() 結算。"""
        self._label_index += 1
        self.set_label(label_zh, label_en)
        self._open = {
            "index": self._label_index,
            "start": self._t,
            "label_zh": label_zh,
            "label_en": label_en,
            "narration": narration,
            "visual": visual,
            "sfx_tag": sfx_tag,
        }

    def close_cue(self, min_duration: float = 0.0) -> float:
        """結束目前 cue；唔夠 min_duration 就用靜止呼吸位補足。回傳時長（秒）。"""
        if self._t - self._open["start"] < min_duration:
            self.wait(min_duration - (self._t - self._open["start"]))
        dur = round(self._t - self._open["start"], 2)
        entry = dict(self._open)
        entry["duration"] = dur
        entry["start_ts"] = _fmt_ts(entry["start"])
        self._cues.append(entry)
        return dur

    def cue(
        self,
        *,
        label_zh: str,
        label_en: str,
        narration: str,
        visual: str,
        sfx_tag: str = "",
        min_duration: float = 0.0,
    ) -> float:
        """一個段落 = 開 cue（切標籤）→ 旁白解說期（剩餘時間留空俾動畫呼吸）。

        呢個方法喺段落動畫播完之後先叫；min_duration 保證旁白有足夠語速停留。
        """
        self.open_cue(
            label_zh=label_zh,
            label_en=label_en,
            narration=narration,
            visual=visual,
            sfx_tag=sfx_tag,
        )
        if self._t - self._open["start"] < min_duration:
            self.wait(min_duration - (self._t - self._open["start"]))
        return self.close_cue()

    # ------------------------------------------------------------------
    # 匯出提詞表
    # ------------------------------------------------------------------
    def export_markdown(self, path: Optional[str] = None) -> str:
        out = path or self.sheet_path
        ensure_output_dir()
        lines = [
            "# EP.00 宏觀導論片 — 錄音提詞對齊表（廣東話）",
            "",
            "| # | 開始 (MM:SS.ms) | 時長 (s) | 重點標籤 | 畫面動態 | 旁白講稿（廣東話） | SFX |",
            "|---|---|---|---|---|---|---|",
        ]
        for c in self._cues:
            label = f"{c['label_zh']} / {c['label_en']}"
            lines.append(
                f"| {c['index']} | {c['start_ts']} | {c['duration']:.1f} | {label} "
                f"| {c['visual']} | {c['narration']} | {c['sfx_tag'] or '—'} |"
            )
        lines += [
            "",
            f"- 全片排程總長：**{_fmt_ts(self._t)}**（{self._t:.2f}s）",
            f"- Cue 數：{len(self._cues)}",
            "",
            "## 錄音提示",
            "",
            "- 每格 cue 嘅「時長」係畫面段落實際長度：旁白讀完唔使急住收，",
            "  剪接時以畫面段落為錨點，旁白起口對準「開始」時間碼。",
            "- 廣東話講稿係自然口語，錄音時可以照自己節奏微調助語詞",
            "  （例如「咦」「好喇」），唔使逐字硬讀。",
        ]
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return str(out)

    # ------------------------------------------------------------------
    # 舞台安全邊界
    # ------------------------------------------------------------------
    @staticmethod
    def check_stage_bounds(mobject, limit: float) -> float:
        bottom = mobject.get_bottom()[1]
        if bottom < limit:
            raise ValueError(
                f"stage element crosses bottom label zone: bottom y={bottom:.3f} < limit {limit}"
            )
        return bottom
