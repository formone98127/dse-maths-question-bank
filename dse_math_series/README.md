# DSE 數學教學系列 — EP.00 宏觀導論片

其實數學是什麼？暨 DSE 數學全景圖。

零旁白、純視覺驅動嘅導論片：底部兩行中文導引字幕推進敘事，舞台集中喺畫面
中上方，字幕膠囊固定喺畫面下方，兩區嚴禁重疊（每次 build 有機器邊界檢查）。

## 結構

```text
dse_math_series/
├── config/
│   ├── theme.py          # 配色・字體 fallback・分區邊界常數
│   └── guide_manager.py  # GuideTextManager（字幕膠囊＋sfx_markers.json）
├── scenes/
│   └── ep00_macro_map.py # EP00MacroCurriculumMap（7 幕連續動態）
├── output/               # 渲染產物（影片＋sfx_markers.json）
└── requirements.txt
```

## 環境

Manim 裝喺 **Python 3.10**：

```bash
PY=C:/Users/Administrator/AppData/Local/Programs/Python/Python310/python.exe
env -u PYTHONPATH -u PYTHONHOME "$PY" -m pip install -r requirements.txt
```

## 本機快速預覽（畫質受限版）

```bash
cd dse_math_series
env -u PYTHONPATH -u PYTHONHOME "$PY" -m manim -ql scenes/ep00_macro_map.py EP00MacroCurriculumMap --media_dir output/media
```

## 1080p 60fps 正式渲染

```bash
env -u PYTHONPATH -u PYTHONHOME "$PY" -m manim -qh scenes/ep00_macro_map.py EP00MacroCurriculumMap --media_dir output/media
```

成片：`output/media/videos/ep00_macro_map/1080p60/EP00MacroCurriculumMap.mp4`
音效時間軸：`output/sfx_markers.json`（每次字幕切換一條 marker：`t` 秒、
`sfx_tag`、兩行字幕文字；後期對音效用）。

## 驗證（交付前必做）

```bash
# 1) 片長／幀率以檔案為準
ffprobe -v error -show_entries stream=nb_frames,r_frame_rate -show_entries format=duration \
  output/media/videos/ep00_macro_map/1080p60/EP00MacroCurriculumMap.mp4

# 2) 字幕 marker 數量 ＝ guide.show 呼叫數
grep -c '"event": "guide"' output/sfx_markers.json

# 3) contact sheet 目檢（字幕有無 tofu／溢出）
ffmpeg -y -i <mp4> -vf "fps=1/10,tile=4x3" contact_sheet.png
```

舞台越界係 build-time 機器檢查（`GuideTextManager.check_stage_bounds`），
唔靠肉眼。
