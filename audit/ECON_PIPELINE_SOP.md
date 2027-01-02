# DSE Hub 經濟科（ECON）電子化管線操作指南（SOP）

> **適用範圍**：HKDSE 經濟科歷屆試題 Paper 1（英文卷優先；**唔用中文 `卷一.pdf`**）自動化掃描與骨架建檔管線，以及後續人手嵌圖／向量重繪交接流程。  
> **建立日期**：2027-01-01（對應 2014 P1 ENG BO0 試產＋2013 非破壞基準驗證）  
> **格式基準**：沿用 `題庫/經濟/` 現行經濟科格式（2015／2017／2020／2013 `QU(ENG).md`、`page_map.md`、`fig_audit.md`、`images/` 及 `docs/econ/<year>/`），**唔用數學 SOP 格式**。  
> **核心鐵律**：已完成的年份（`2012`、`2013`、`2015`、`2017`、`2020`）預設受保護，**唔准覆蓋任何已完成檔案**（`econ_year.py` 內置 `PROTECTED_YEARS` 安全閘門，未加 `--force` 或 `--staging-dir` 會直接報錯退出）。

---

## 1. 現行經濟科完整工作流程（7 步）

| 階段 | 步驟 | 執行工具／位置 | 產出位置 | 自動化程度 |
|---|---|---|---|---|
| ① 揀源 | 定位英文 `Paper 1.pdf`（排除 `卷一.pdf`、`樣本卷`、`練習卷`、`Marking Scheme`、`Candidate's Performance`） | `tools/econ_year.py` (`find_econ_pdf`) | `dsepaper_hk\經濟\<year>\…Paper 1.pdf` | 全自動 |
| ② 渲染 | PyMuPDF 300 DPI 逐頁輸出（2024 橫向 A3 跨頁自動左右拆頁） | `tools/econ_year.py` (`render_pdf_pages`) | `_work_econ_ocr\<year>_P1_ENG_pages_300\p01.png..pNN.png`（不上 git） | 全自動（有快取） |
| ③ OCR Boxes | GPU PaddleOCR (`lang="en"`, `enable_mkldnn=False`) 抽行文字與四邊座標 `(x, y, x2, y2)` | `tools/econ_year.py` (`run_paddle_boxes`) | `_work_econ_ocr\<year>_P1_ENG_paddle\p01.json..pNN.json`（不上 git） | 全自動（有快取，~0.9s/頁） |
| ④ 切題＋建檔 | 解析頁碼、跳過封面指示頁、補回漏認題號、自動轉義填空底線 `\_\_\_`、偵測含圖候選題與表格候選題、套用經濟課題標籤規則 | `tools/econ_year.py` (`parse_p1_boxes_to_qb` + generators) | `_work_econ_ocr\<year>_P1_ENG_qb.json`<br>`題庫/經濟/<year>_P1_QU(ENG).md`<br>`題庫/經濟/<year>_P1_images/.gitkeep`<br>`題庫/經濟/<year>_P1_page_map.md`（圖位標 TBD）<br>`題庫/經濟/<year>_P1_fig_audit.md`（空表待填） | 全自動 |
| ⑤ 網站骨架 | 按 `docs/econ/2012/` & `2013/` 格式生成年份頁與卷一索引頁骨架（JSON-LD 完整） | `tools/econ_year.py` (`render_site_*_html`) | `docs/econ/<year>/index.html`<br>`docs/econ/<year>/paper-1-en/index.html` | 全自動 |
| ⑥ 人工覆核與嵌圖 | 1. 跑 `qa_md_format.py` 對頁核實粗體強調詞（如 `NOT`/`INCORRECT`）、跨欄 HTML `colspan` 表格、公式 LaTeX<br>2. 對照 `page_map.md` 逐頁確認含圖題，做 1:1 純向量 `<svg>`＋PNG 重繪（零 `<image>`/`base64`）<br>3. 過 §9.4 雙向像素檢驗或目測核對 → 加水印 → 存入 `<year>_P1_images/` 並填寫 `fig_audit.md` 及嵌入 `QU(ENG).md` | `qa_md_format.py`＋`add_dse_hub_watermark.py`＋人工校對 | `題庫/經濟/<year>_P1_images/fig_<year>P1_q*.{svg,png}`<br>更新 `QU(ENG).md`、`page_map.md`、`fig_audit.md` | 人工覆核（主力工時） |
| ⑦ 正式上線 | 將已收貨年份加入 `build_index.py` `SOURCES`（連答案／答對率）→ 重跑 `build_index.py`＋`build_seo.py` → 同步圖片到 `docs/<year>_P1_images/` → commit & push | `build_index.py`、`build_seo.py` | `docs/data.js`、`docs/<year>_P1_images/`、`docs/econ/index.html`、課題頁、sitemap | 驗收後執行 |

> **註：Paper 2（長題／資料回應題）**  
> 現行輔助工具為 `~/projects/dse-scan-pipeline/tools/econ_p2.py`（按每題原卷裁圖存 `qimg/QNN.png` 並保留 OCR 文字作搜尋），待全部年份 Paper 1 英文卷完成後再統籌啟動。

---

## 2. 環境與工具位置

- **掃描工具 Repo**：`C:\Users\Administrator\projects\dse-scan-pipeline\tools\`（同時 junction 映射至 `C:\Users\Administrator\dse_scan\tools\`）
  - `econ_year.py`：單年份一鍵管線主程式
  - `test_econ_year.py`：離線自測套件（免 OCR 模型）
  - `econ_scan.py`：舊版 Paper 1 MCQ 掃描參考工具（保留不動）
  - `econ_p2.py`：Paper 2 每題裁圖工具（保留不動）
- **Python 虛擬環境**（已裝 `pymupdf`、`Pillow`、`paddleocr 3.7.0`、`paddle 3.3.1 CUDA`）：
  ```powershell
  $py = "C:\Users\Administrator\venv-pvl\Scripts\python.exe"
  ```
- **工作目錄（不上 Git）**：`C:\Users\Administrator\Documents\DSE_Maths\_work_econ_ocr\`
  - `<year>_P1_ENG_pages_300\p01.png..pNN.png`
  - `<year>_P1_ENG_paddle\p01.json..pNN.json`
  - `<year>_P1_ENG_qb.json`

---

## 3. 常用指令

### 3.1 離線自測（唔需要真 OCR 模型）

自動驗證：英文原卷搜尋（拒絕中文卷一）、PyMuPDF 300dpi 渲染與 A3 跨頁拆頁、已完成年份安全閘門、合成 PaddleOCR boxes 端到端產出（QB JSON／MD／page_map／fig_audit／images 骨架／HTML 骨架）、以及 `qa_md_format.py` 相容性：

```powershell
$py = "C:\Users\Administrator\venv-pvl\Scripts\python.exe"
& $py C:\Users\Administrator\projects\dse-scan-pipeline\tools\test_econ_year.py -v
```

### 3.2 預檢單一年份（Dry-run，唔寫任何檔案）

```powershell
& $py C:\Users\Administrator\projects\dse-scan-pipeline\tools\econ_year.py --year 2016 --dry-run
```

### 3.3 一鍵跑單一年份（完整 300dpi 渲染 → GPU PaddleOCR → 全部交付骨架）

```powershell
& $py C:\Users\Administrator\projects\dse-scan-pipeline\tools\econ_year.py --year 2016
```

### 3.4 僅重跑解析／格式生成（重用已快取 PNG 同 PaddleOCR boxes，需時 < 1 秒）

```powershell
& $py C:\Users\Administrator\projects\dse-scan-pipeline\tools\econ_year.py --year 2016 --skip-render --skip-ocr
```

### 3.5 非破壞性基準測試（輸出到獨立暫存目錄，唔影響 repo 任何檔案）

```powershell
& $py C:\Users\Administrator\projects\dse-scan-pipeline\tools\econ_year.py `
  --year 2013 --skip-render `
  --staging-dir C:\Users\Administrator\Documents\DSE_Maths\_work_econ_ocr\2013_verify_staging
```

### 3.6 交貨前格式閘門檢查

```powershell
& $py C:\Users\Administrator\projects\dse-maths-question-bank\qa_md_format.py 題庫\經濟\2014_P1_QU(ENG).md
```

### 常用 CLI 參數一覽

| 參數 | 預設值 | 說明 |
|---|---|---|
| `--year` | （必填） | 考試年份（例如 `2014`、`2016`） |
| `--paper` | `1` | 卷別（目前主打 Paper 1） |
| `--dpi` | `300` | PDF 渲染解析度（經濟科慣例 300dpi） |
| `--nq` | `0`（自動） | 題數；`0` 會自動由首頁／第二頁 `There are NN questions` 偵測，否則 `<=2013` 用 40、`>=2014` 用 45 |
| `--no-split-spread` | `False` | 預設自動偵測寬大於高 1.25× 嘅跨頁（如 2024 A3 雙頁）並左右切頁；加此 flag 可停用 |
| `--skip-render` | `False` | 跳過 PDF 轉 PNG（重用現有 `pages_300`） |
| `--skip-ocr` | `False` | 跳過 PaddleOCR（重用現有 `paddle/*.json`） |
| `--no-site` | `False` | 唔生成 `docs/econ/<year>/` 網站頁骨架 |
| `--staging-dir` | 無 | 寫入暫存目錄而唔寫入正式 repo |
| `--force` | `False` | 強制重算快取，並解除已完成年份覆蓋保護（**慎用**） |

---

## 4. BO0 試產與基準驗證紀錄（2027-01-01）

1. **2013 P1 ENG 狀態說明**：執行 `git pull --rebase` 對齊 `origin/main` 後，commit `dd7827ad`（2026-12-30）已完整完成 2013 P1 ENG（含 `2013_P1_QU(ENG).md`、7/7 純向量水印圖、`2013_P1_fig_audit.md`、`docs/econ/2013/` 及 `docs/data.js`）。遵守「唔改任何已完成年份檔案」硬規則，今次 **完全不動 2013 正式檔案**，改由 **2014 P1 ENG**（實際最早未電子化年份，純掃描 16 頁、45 題制式同 2015 完全一致）執行正式 BO0 試產。
2. **2014 P1 ENG（正式 BO0 試產）實測結果**：
   - 渲染：`16/16` 頁 300dpi PNG（`_work_econ_ocr\2014_P1_ENG_pages_300\p01.png..p16.png`）
   - 真 PaddleOCR（GPU RTX 3080）：16 頁約 16 秒（均速 ~0.95s/頁），全部 JSON boxes 有料
   - 切題：**45/45 題完整定位**（`missing_qnos=[]`，自動補回 Paddle 漏認 `"9."` 嘅 Q9），**45/45 題齊 A–D 四選項**
   - 圖題候選：自動偵測 8 題（`Q10, Q14, Q15, Q24, Q27, Q29, Q39, Q45`），全部喺 `2014_P1_page_map.md` 對齊頁碼並標 TBD
   - 格式檢驗：`qa_md_format.py` 0 項底線／合併格錯誤（僅標 2 處待對頁覆核全大楷粗體 `Q2 'NOT'`、`Q45 'INCORRECT'`）；`build_index.parse_question_file()` 45/45 題通過；`docs/econ/2014/` 兩頁 HTML JSON-LD 驗證通過
3. **2013 P1 ENG（非破壞 staging 基準驗證）實測結果**：
   - 真 PaddleOCR 跑齊 14 頁（`_work_econ_ocr\2013_P1_ENG_paddle\`，約 13 秒），輸出至 `_work_econ_ocr\2013_verify_staging\`（repo 零改動）
   - 切題：**40/40 題完整定位**（`missing_qnos=[]`），**40/40 題齊 A–D 四選項**
   - 對照已知真值（`2013_P1_fig_audit.md` 7 張圖：`Q11/Q14/Q19/Q24/Q27/Q29/Q36`）：**頁碼對齊 7/7 = 100%**，**含圖題 Recall 7/7 = 100.0%**（額外保守標示 2 題供覆核）

---

## 5. 剩餘年份待辦清單與特殊注意事項

| 年份 | Paper 1 英文原卷頁數／特徵 | 目前狀態 | 特殊注意 |
|---|---|---|---|
| **2012** | 40 題（已上線 `docs/data.js`＋`docs/econ/2012/`） | 已上線（P1＋P2） | 唔動 |
| **2013** | 14 頁、40 題（`dd7827ad` 已完成 7/7 向量圖） | 已完成 | 唔動（僅欠可選 `page_map.md`） |
| **2014** | 16 頁、45 題、純掃描 | **BO0 自動骨架已完成** | 待人手覆核 8 題 TBD 圖＋文字表格精修＋向量重繪＋上 `build_index` |
| **2015** | 15 頁、45 題（6/6 圖已完成） | 已完成 | 唔動 |
| **2016** | 15 頁、45 題、掃描為主（少量文字層） | 待跑 `econ_year.py --year 2016` | 標準 A4（589×836pt） |
| **2017** | 15 頁、45 題（2/10 圖已嵌，其餘待重繪） | 題庫已完成（圖待補） | 唔動既有文字檔；日後另補剩餘圖 |
| **2018** | 15 頁、45 題、純掃描 | 待跑 `econ_year.py --year 2018` | 標準 A4（595×842pt） |
| **2019** | 17 頁、45 題、純掃描 | 待跑 `econ_year.py --year 2019` | 標準 A4（595×841pt） |
| **2020** | 17 頁、45 題（12/12 圖已完成） | 已完成 | 唔動 |
| **2021** | 18 頁、45 題、純掃描 | 待跑 `econ_year.py --year 2021` | 略高掃描版面（612×903pt），DPI 比例自動適配 |
| **2022** | 17 頁、45 題、純掃描 | 待跑 `econ_year.py --year 2022` | 標準 A4（595×841pt） |
| **2023** | 18 頁、45 題、純掃描（0 文字層） | 待跑 `econ_year.py --year 2023` | 標準 A4（595×842pt） |
| **2024** | **9 頁橫向 A3（1191×842pt）2-up 跨頁掃描** | 待跑 `econ_year.py --year 2024` | `econ_year.py` 預設會自動左右切頁成 18 張單頁；跑完後需確認首尾頁序 |
| **2025** | **19 頁較小尺寸（373×554pt）拍照／掃描** | 待跑 `econ_year.py --year 2025` | 建議跑完 spot-check 300dpi 清晰度，必要時可設 `--dpi 400` |

### 每卷預估人手工時（以 1 份 45 題 Paper 1 英文卷計）

| 工序 | 自動步驟耗時 | 人手工時預估 | 備註 |
|---|---:|---:|---|
| 執行 `econ_year.py`（render＋PaddleOCR＋建檔） | ~30–45 秒 | ~2 分鐘 | 含跑 `qa_md_format.py` 與檢查缺題數 |
| 逐頁文字＋表格＋粗體／LaTeX 校對（45 題） | — | **30–45 分鐘** | 主要是 5–10 題資料表格還原（含跨欄 `colspan`）及個別 OCR 錯字 |
| 含圖題確認＋向量 SVG 重繪＋§9.4／目測＋水印（每卷約 6–12 張圖） | — | **1.5–3.0 小時** | 簡單單圖（供求／AD–AS）約 10–15 分鐘/張；四格 A–D 圖選項約 25–35 分鐘/張 |
| 寫入 `fig_audit.md`、`build_index.py`＋`build_seo.py` 上線驗收 | ~1 分鐘 | **10–15 分鐘** | 需連同 Marking Scheme 核對答案與答對率 |
| **單卷合計（全精修第 3 層）** | **~1 分鐘** | **約 2.5–4.0 小時／卷** | 若先以第 2 層（文字＋暫時 crop 覆核）上線，每卷人手可壓縮至 **~45–60 分鐘** |
