# 2013 經濟 P1 ENG — 圖核對表

**2026-12-29 逐題核對／純向量重繪**：來源英文 `Paper 1.pdf`（14 頁，40 題 MC，230 dpi 逐頁目測核對）；全部 7 張舊自動描圖 SVG（尤以 Q29 嚴重錯亂、Q11 標籤重疊、Q14/Q19/Q36 雜訊）已改以純向量 `<svg>`（零 `<image>`、零 `base64`）精確重繪並以 headless Chrome 2× 輸出 PNG，再經 `add_dse_hub_watermark.py` 加上 `hkdse.exampaper.cloud` 水印（已目測確認水印唔會掂到任何軸／箭咀／文字；隱藏 `.dsehubwm` 副檔數 = 0）。

| 題號 | 頁 | 圖尺寸 (SVG viewBox) | 純向量 (`<image>`/`base64`) | 水印 | 狀態 |
|---|---|---|---:|---|---|
| Q11 | p04 | `0 0 760 610` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪對稱 45° 供求網格 $S_0/S_1/S_2$、$D_0/D_1/D_2$ 及 $E_0$–$E_4$ 圓點標籤，修舊版重疊與缺口）；MD 有 embed |
| Q14 | p05 | `0 0 720 480` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪垂直 $S$、$D$、$P_1/P_2/Q_1/Q_2$ 虛線與標籤，修舊版 `P 1` 疊 y 軸）；MD 有 embed |
| Q19 | p07 | `0 0 720 520` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪加粗配額折線 $S_1$、$S_0$、$D_0$ 與 $Q_1$ 虛線，修舊版標籤重疊）；MD 有 embed |
| Q24 | p09 | `0 0 720 480` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪 AD–AS 模型 $LRAS/SRAS/AD$ 及 $E_0$ 圓點虛線）；MD 有 embed |
| Q27 | p10 | `0 0 720 440` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪貨幣需求右移 $D_1 \to D_2$ 及箭咀）；MD 有 embed |
| Q29 | p11 | `0 0 780 620` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（完全重繪 A–D 四格 AD–AS 圖，修舊版嚴重扭曲線條、巨型 `B.` 及缺線；Panel D 單一 `AD` 精確通過兩交點）；MD 有 embed |
| Q36 | p13 | `0 0 760 500` | 0 / 0 | 已加 (`hkdse.exampaper.cloud`) | **過關**（重繪新舊薪俸稅率結構折線及標籤，修舊版虛線雜訊）；MD 有 embed |

- MD 檔頭：**7/7 已嵌圖**（`2013_P1_images/fig_2013P1_q*.png`，同 2015 Econ 慣例）。
- 同步複本：全部 7 對 `.svg`／`.png` 已複製至 `docs/2013_P1_images/`。
- 其餘 33 題（Q1–10、Q12–13、Q15–18、Q20–23、Q25–26、Q28、Q30–35、Q37–40）原卷純文字／表格 MC，無圖。
