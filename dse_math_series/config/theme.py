# -*- coding: utf-8 -*-
"""全局主題常數：配色、字體、畫面分區邊界。

EP.00 宏觀導論片（DSE 數學教學系列）
所有場景一律由呢度取常數，唔准散住寫 magic number。
"""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# 畫布
# ---------------------------------------------------------------------------
import os

# 預覽模式（環境變數 DSE_PREVIEW=1）：640x360@15，畫面比例與分區同正式版一致
if os.environ.get("DSE_PREVIEW") == "1":
    PIXEL_WIDTH, PIXEL_HEIGHT, FRAME_RATE = 640, 360, 15
else:
    PIXEL_WIDTH, PIXEL_HEIGHT, FRAME_RATE = 1920, 1080, 60
BACKGROUND_COLOR = "#0D1117"  # 深空暗色

# ---------------------------------------------------------------------------
# 畫面分區（Zero Overlap）
# ---------------------------------------------------------------------------
# 主動畫舞台：中上方，元素重心貼 STAGE_Y，所有舞台元素底邊唔可以低過 STAGE_BOTTOM_LIMIT
STAGE_Y = 0.55
STAGE_BOTTOM_LIMIT = -2.55   # 舞台元素最低可去到嘅 y（再低就會撞字幕區）

# 底部重點標籤區（Bottom Key-Point Zone）
GUIDE_Y = -3.15              # 膠囊框中心 y
GUIDE_CAPSULE_HEIGHT = 0.95  # 膠囊框高
GUIDE_MAX_TEXT_WIDTH = 11.0  # 文字安全寬度（超過就自動縮放防溢出）
GUIDE_LINE_SPACING = 0.14    # 兩行字幕行距
GUIDE_FONT_SIZE = 30
GUIDE_FADE_SHIFT = 0.18 * 0  # 佔位（實際用 DOWN * GUIDE_ENTER_SHIFT）

GUIDE_ENTER_SHIFT = 0.22     # 淡入時微幅上移距離
GUIDE_EXIT_SHIFT = 0.12      # 淡出時微幅下移距離
GUIDE_DEFAULT_READ_TIME = 2.2

# ---------------------------------------------------------------------------
# EDB 三大學習範疇色票 ＋ 延伸／交匯
# ---------------------------------------------------------------------------
COLOR_ALGEBRA = "#38BDF8"     # 青藍：數與代數 Number & Algebra
COLOR_GEOMETRY = "#FBBF24"    # 琥珀黃：度量、圖形與空間 Measures, Shape & Space
COLOR_DATA = "#34D399"        # 翠綠：數據處理 Data Handling
COLOR_EXTENDED = "#C084FC"    # 霓虹紫：延伸部分 M1 / M2
COLOR_CROSS_LINK = "#F43F5E"  # 珊瑚紅：DSE 乙部跨課題交匯光束

COLOR_INK = "#E6EDF3"         # 主文字（近白）
COLOR_MUTED = "#8B949E"       # 次文字（灰）
COLOR_CAPSULE_FILL = "#1C2431"  # 膠囊底框填充
COLOR_CAPSULE_STROKE = "#30363D"

# ---------------------------------------------------------------------------
# 字體（Noto Sans CJK HK 為主，附 fallback 探測）
# ---------------------------------------------------------------------------
FONT_PREFERRED = "Noto Sans CJK HK"
FONT_FALLBACKS = [
    "Noto Sans CJK HK",
    "Noto Sans HK",
    "Noto Sans TC",
    "Microsoft JhengHei",   # Windows 必有
    "PingFang HK",
]


def resolve_cjk_font() -> str:
    """探測機上第一個可用嘅 CJK 字體，回傳字體名。

    用 matplotlib 嘅 fontManager 掃系統字體；全都搵唔到就用 fallback 首選
    （Pango 會自行 fallback，起碼唔會爆 tofu 都唔會 raise）。
    """
    try:
        from matplotlib import font_manager

        installed = {f.name for f in font_manager.fontManager.ttflist}
        for name in FONT_FALLBACKS:
            if name in installed:
                return name
    except Exception:
        pass
    return FONT_FALLBACKS[0]


FONT = resolve_cjk_font()

# ---------------------------------------------------------------------------
# 輸出
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
SFX_MARKERS_PATH = OUTPUT_DIR / "sfx_markers.json"


def ensure_output_dir() -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR
