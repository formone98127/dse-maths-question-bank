# L4 視覺模型審核管線 — Batch 0 校準與口徑 C 全量操作指南

> **核心鐵律**：本管線只負責「發現＋雙邊舉證（原卷截句 vs MD 截句）＋嚴重度分級（P0–P3）」，**一律唔會自動修改任何 `.md` 或 `docs/data.js`**。所有標記問題須經 `proof_desk` 人工校對確認後先落地修正。
>
> **Batch 0 校準結果（2026-12-16 實測達標）**：`max_side=3000px`、`enable_thinking=False`（no-think）、83 題 0 錯誤、均速 **9.86 秒/題**、已知缺陷 **Recall 4/4 = 100.0%**（檢出 13 題 P0/P1、自動濾走 3 條等價 LaTeX 噪點）。口徑 C 全量預設沿用此校準規格。

---

## 1. Batch 0 Pilot 範圍（3 份卷，共 83 題）

| `paper_id` | 題庫／解答檔案 | 題數 | 原卷 PDF（`dsepaper_hk/manifest.csv`） | 已渲染頁數（長邊 ≤ 1568px） |
|---|---|---:|---|---:|
| `2025_P2_zh` | `2025_P2_題目中文卷.md` | 45 | `id=86` (`數學\2025\...Paper 2.pdf`) | 16 頁（Q1–Q45 對應 p02–p15） |
| `2018_P1_en` | `2018_P1_題目英文卷.md` | 19 | `id=161` (`數學\2018\...Paper 1_1.pdf`) | 24 頁（Q1–Q19 對應 p02–p22） |
| `2012_P1_ms` | `2012_P1_解答.md` | 19 | `id=141` (`數學\2012\...Model Answer.pdf`) | 10 頁（Q1–Q19 對應 p01–p09） |

### 內置校準基準（已知真實缺陷）

`report.py` 會自動檢查以下 4 個已知缺陷嘅檢出率（Batch 0 目標：Recall ≥ 90%、FPR ≤ 15%、L4 VRAM 無 OOM）：

1. `2025_P2_zh_Q30`：選項 D 末尾黏入下一節標題「乙部」
2. `2025_P2_zh_Q45`：選項 D 後誤植簡體字直角三角形題目
3. `2018_P1_en_Q02`：分母括號外指數原卷為 `4`，MD 抄錯為 `3`
4. `2018_P1_en_Q08`：原卷為圓 `ABCDE`，MD 漏寫頂點 `E`（寫成 `ABCD`）

---

## 2. 檔案與工作目錄結構

### Repo 內程式碼（`tools/audit/`）

- `tools/audit/render.py`：以 PyMuPDF 將原卷 PDF 頁渲染為 PNG（預設 200 DPI、長邊鎖定 ≤ 1568px 防 L4 4K ctx OOM），支援 `manifest.csv` 查詢與快取跳過。
- `tools/audit/md_parser.py`：解析 P2（`**N.**`）、P1（`## Question N` / `## 第N題`）及解答（`## QN`），剝離 repo 標籤避免誤報，保留精確行號與 `md_sha256`。
- `tools/audit/audit_stage1.py`：呼叫 OpenAI-compatible Vision API（`/v1/chat/completions`），送入原卷頁 PNG base64＋單題 MD 文字，解析 JSON verdict（`pass` / `flag` / `uncertain`＋雙邊證據），自動剝離 `<think>` 區塊與等價 LaTeX 排版噪點並分級（P0–P3）。
- `tools/audit/checkpoint.py`：append-only JSONL 斷點續傳，每題即時 `flush + fsync`，容忍崩潰殘行。
- `tools/audit/report.py`：按 `P0 → P1 → P2 → P3 → ERROR` 產出 `summary.md`、`issues_ranked.md`、`audit_queue.json`。
- `tools/audit/batch0_config.py`：Batch 0 三份卷設定、manifest ID 與已驗證頁碼映射。
- `tools/audit/run_batch0.py`：一鍵啟動 Batch 0 Pilot（每題獨立 call、邊跑邊寫 checkpoint）。
- `tools/audit/test_offline.py`：全離線自我驗證測試（免 API）。

### Repo 外運行產物目錄（唔污染 Git）

預設路徑：`C:\Users\Administrator\dse_scan\audit_l4\batch0\`（可用 `--work-dir` 或環境變數 `AUDIT_WORK_DIR` 覆寫）：

```text
C:\Users\Administrator\dse_scan\audit_l4\batch0\
├── pages\
│   ├── 2025_P2_zh\   # p01.png .. p16.png
│   ├── 2018_P1_en\   # p01.png .. p24.png
│   └── 2012_P1_ms\   # p01.png .. p10.png
├── checkpoint.jsonl  # 每完成 1 題即時 append + fsync
└── reports\
    ├── summary.md        # 全盤儀表板＋已知缺陷 Recall 校準表
    ├── issues_ranked.md  # 按 P0→P1→P2→P3 排序嘅證據清單
    └── audit_queue.json  # P0+P1 優先隊列（供 proof_desk 接入）
```

---

## 3. 環境要求

請使用已安裝 PyMuPDF（`pymupdf` / `fitz`）同 `requests` 的 Python 虛擬環境（**唔需要安裝 `openai` SDK**）：

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
```

---

## 4. 離線驗證（唔使開 API）

### 4.1 跑完整離線測試套件

測試 render、manifest 查詢、MD 解析（83 題）、prompt＋base64 組裝、假 response 解析（含 `<think>`、cosmetic 濾噪、嚴重度分級）、checkpoint 斷點續傳＋損毀行復原＋`md_sha256` 失效重審、報告排序及安全閘門：

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
& $py tools\audit\test_offline.py -v
```

### 4.2 安全預檢（檢查 render 快取＋進度，唔會發 API 請求）

未設 `RUN_BATCH0=1` 時直接執行，會確認 50 頁 PNG 及 83 題材料齊備並顯示目前 checkpoint 狀態，然後安全退出：

```powershell
& $py tools\audit\run_batch0.py
```

### 4.3 離線假回應全流程演練（`--mock`）

用預設假回應跑晒全部 83 題並生成示範報告（預設寫入獨立的 `batch0\mock_run\`，**唔會污染正式 `checkpoint.jsonl`**）：

```powershell
& $py tools\audit\run_batch0.py --mock
```

---

## 5. 正式啟動真 Vision API（由 Kin 啟動）

### 5.1 必設環境變數

| 環境變數 | 必填 | 說明 | 範例 |
|---|---|---|---|
| `AUDIT_BASE_URL` | 是 | OpenAI-compatible API 位址（自動補齊 `/v1/chat/completions`） | `http://127.0.0.1:8080/v1` |
| `AUDIT_API_KEY` | 視伺服器 | Bearer Token（本地 `llama-server` 可留空或填 `sk-local`） | `sk-...` |
| `RUN_BATCH0` | 是 | 安全閘門：**必須為 `1`** 先會發出真 API 請求 | `1` |
| `AUDIT_MODEL` | 否 | 請求中填寫嘅 `model` 名稱（預設 `Qwen3.8-27B`） | `Qwen3.8-27B` |
| `AUDIT_TIMEOUT` | 否 | 單題 HTTP timeout 秒數（預設 `180`） | `240` |

### 5.2 第一步：先點火測試 1 題已知缺陷（強烈建議）

先測 `2018_P1_en` Q2（已知指數 `4` 抄錯成 `3`），確認 Colab L4 / Vision 伺服器連線、VRAM、延遲同 JSON 輸出完全正常：

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
$env:AUDIT_BASE_URL = "http://127.0.0.1:8080/v1"
$env:AUDIT_API_KEY  = "sk-local"
$env:AUDIT_MODEL    = "Qwen3.8-27B"
$env:RUN_BATCH0     = "1"

& $py tools\audit\run_batch0.py --paper 2018_P1_en --qno 2
```

### 5.3 第二步：一鍵跑完整個 Batch 0（83 題）

確認單題正常後，直接跑全量（已跑過嘅 `2018_P1_en_Q02` 會自動從 `checkpoint.jsonl` 跳過，唔重複計費／耗時）：

```powershell
& $py tools\audit\run_batch0.py
```

若想分批試跑（例如先跑 10 題睇 VRAM 同誤報率）：

```powershell
& $py tools\audit\run_batch0.py --limit 10
```

---

## 6. 斷點續傳與常見操作

### 中斷／Colab VM 收返後續跑

每審完 1 題即刻 append 一行去 `checkpoint.jsonl` 並執行 `os.fsync()`。無論係 `Ctrl+C` 定 Colab 斷線，重起 Vision server 後**直接再跑同一條指令**即可自動續跑：

- `(unit_id, md_sha256, prompt_ver)` 已有 `status == "done"` → **自動跳過**。
- `status == "error"` 或 `"timeout"` → **自動重試**（預設上限 `--max-retries 3`，超過則標 `manual_fallback` 避免卡死）。
- 日後人工修正某題 `.md` 後，該題 `md_sha256` 會變 → 重跑時**只會精準覆審改過嗰幾題**。

### 單獨重新生成報告

任何時候（即使只跑咗一半）都可以由現有 `checkpoint.jsonl` 重新輸出最新報告：

```powershell
& $py tools\audit\report.py --checkpoint C:\Users\Administrator\dse_scan\audit_l4\batch0\checkpoint.jsonl
# 或
& $py tools\audit\run_batch0.py --report-only
```

### 單獨重新渲染某一 PDF

```powershell
& $py tools\audit\render.py --manifest-id 86 --out-dir C:\Users\Administrator\dse_scan\audit_l4\batch0\pages\2025_P2_zh --dpi 200 --max-side 1568 --force
```

### `run_batch0.py` 常用參數

| 參數 | 說明 |
|---|---|
| `--paper <id>` | 只跑指定卷（可重複）：`2025_P2_zh`、`2018_P1_en`、`2012_P1_ms` |
| `--qno <N>` | 只跑指定題號（可重複），例如 `--qno 30 --qno 45` |
| `--limit <N>` | 本次最多跑 N 題未完成題目 |
| `--work-dir <dir>` | 自訂輸出工作目錄（pages / checkpoint / reports） |
| `--model <name>` | 覆蓋 `AUDIT_MODEL` |
| `--max-side <px>` | 調整 PNG 長邊上限（預設 `1568`；若 VRAM 吃緊可降至 `1280`） |
| `--max-retries <N>` | 失敗重試上限（預設 `3`） |
| `--skip-health-check` | 若伺服器無 `/health` 或 `/v1/models` 端點時跳過開跑前探測 |
| `--mock` | 離線假回應模擬（不呼 API） |
| `--report-only` | 只由現有 checkpoint 重新生成報告 |

---

## 7. 嚴重度分級說明（對應 `plans/L4審核方案-v1.md` §4.3）

| 級別 | 觸發條件 | 後續處理 |
|---|---|---|
| **P0** | `verdict=flag`、`conf ≥ 0.75`、有具體雙邊 quote diff，且屬 `number_mismatch` / `sign_or_op_mismatch` / `symbol_or_exp_mismatch` / `option_mismatch` | **置頂必看**，進入 `audit_queue.json` |
| **P1** | `verdict=flag`、`conf ≥ 0.75`、有具體 quote diff，且屬 `math_structure_error` / `missing_or_extra_text` | **高優先必看**，進入 `audit_queue.json` |
| **P2** | `verdict=flag`、`conf ≥ 0.75`、格式或其他次要差異 | 列入 `issues_ranked.md` 批次核對 |
| **P3** | `verdict=uncertain`、`conf < 0.75`，或無具體雙邊 quote diff | 低優先留檔，不塞爆第一輪校對台 |
| **ERROR** | API 逾時／HTTP 錯誤／非 JSON 回應或達 `manual_fallback` | 列於報告末段，修好連線後重跑自動續審 |

---

## 8. 口徑 C 全量審核指南（Batch 1–5，對齊 `plans/L4審核方案-v1.md` §5.3）

Batch 0 校準達標後，管線已擴展至口徑 C 全量（預設 **3000px、no-think、每卷獨立子目錄、按卷輸出＋`proof_desk` 統一隊列**）。

### 8.1 新增模組一覽（`tools/audit/`）

| 檔案 | 用途 |
|---|---|
| `tools/audit/build_corpus.py` | 掃描 `docs/data.js` 全部 2,754 條＋`dse_src/` `.md`＋根目錄未入庫解答（`2012_P1_解答.md`、`2012/2013_II_解答.md`）＋Batch 5 圖形（45 張 SVG＋PNG 切邊預警），對應 `dsepaper_hk/manifest.csv` 原卷 PDF，輸出 `corpus.jsonl`（每行含 `paper_id`、`qno`、`page`、`pages`、`md_text`、`source`、`batch` 等）。頁碼優先讀取 `dse_scan/question-bank/cleaned*` 既有 JSON `page` 欄位、各卷逐頁 OCR 與 PDF 文字層，毋須靠估。 |
| `tools/audit/run_audit.py` | 通用版 `run_batch0.py`：支援 `--batch 1..5`、斷點續傳、3000px、no-think、每卷獨立子目錄；遇到 Colab VM 斷線（HTTP 530 / 404 / 502 / 503 / 504 或連線中斷）時**唔消耗重試次數、唔寫假 `manual_fallback`**，直接以 exit code `75` 安全暫停。 |
| `tools/audit/auto_loop.py` | 無限 unattended runner：按序跑 Batch 1 → 5；跑完現有 batch 後進入待命輪詢（預設每 5 分鐘重檢 `corpus.jsonl` 與 checkpoint，日後改 `.md` 或加卷自動續審）；偵測到 Colab VM 斷線（API 530 / 404）自動等 **15 分鐘（900s）** 後重試，並支援 `--url-file` 熱重載新 tunnel URL，完全免人工看守。 |
| `tools/audit/report.py` | 支援 `--work-dir` 全庫匯總：按卷輸出 `papers/<paper_id>/reports/`，並於 `reports/` 產出按批次報告及 `proof_desk_queue.json`（自動分流 `qrev_pager` / `ms_desk` / `proof_desk_server`）。 |

### 8.2 分批總覽（對應方案 §5.3，實測 `corpus.jsonl` 統計）

| 批次 | 涵蓋範圍 | 卷數／圖組 | 單元數 | 有 PDF＋頁碼 |
|---|---|---:|---:|---:|
| **Batch 1** | 近 3 年 Core（2023–2025：P1/P2 中英題目＋解答/MS） | 15 卷 | 465 | 465 / 465 (100%) |
| **Batch 2** | 中期 Core（2018–2022：P1/P2 中英題目＋解答/MS） | 27 卷 | 735 | 735 / 735 (100%) |
| **Batch 3** | 早期 Core（2012–2017＋PP/SP：P1/P2 題目＋解答/MS） | 37 卷 | 1,093 | 1,074 / 1,093（僅 `PP_P1_en` 19 題無 PDF） |
| **Batch 4** | 延伸部分 M1＋M2 全年份（2012–2025＋PP，含 `dse_src/` 2012 M2） | 49 卷 | 581 | 581 / 581 (100%) |
| **Batch 5** | 圖形收尾（45 張 SVG 全量＋0-GPU 切邊/空白預警 PNG 子集） | 46 圖組 | 178 | 178 / 178 (100%) |
| **合計** | — | **174 組** | **3,052** | **3,033 / 3,052**（其中 98.0% 為結構化/OCR/文字層精確頁碼） |

### 8.3 口徑 C 目錄結構（Repo 外，唔污染 Git）

```text
C:\Users\Administrator\dse_scan\audit_l4\
├── corpus.jsonl                  # build_corpus.py 生成之全量清單
├── corpus_summary.json           # 分批與頁碼來源統計
├── api_url.txt                   # （選用）auto_loop.py --url-file 熱更新 tunnel URL
├── auto_loop.log                 # 無限 runner 運行日誌
├── auto_loop_status.json         # 無限 runner 即時狀態 JSON
├── papers\                       # 每卷獨立子目錄
│   ├── 2025_P2_zh\
│   │   ├── pages\                # 3000px 渲染頁 PNG（按需渲染＋快取）
│   │   ├── checkpoint.jsonl      # 該卷專屬 append-only checkpoint (fsync)
│   │   └── reports\
│   │       ├── summary.md
│   │       ├── issues_ranked.md
│   │       ├── audit_queue.json
│   │       └── proof_desk_cards.json
│   └── ...
└── reports\                      # 全庫＆按批次匯總報告
    ├── batch1\ .. batch5\        # 各批次獨立匯總
    ├── summary.md                # 全盤儀表板（含 Batch 1–5 進度表）
    ├── issues_ranked.md          # 全庫 P0→P1→P2→P3→ERROR 排序清單
    ├── audit_queue.json          # 全庫 P0+P1 優先隊列
    ├── proof_desk_queue.json     # proof_desk 統一可食格式（含 by_route / by_paper / review_all_compat）
    └── per_paper_index.json      # 按卷進度與報告路徑索引
```

### 8.4 操作步驟

#### 第一步：生成／刷新全量 `corpus.jsonl`（本機 0 GPU，約 25 秒）

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
& $py tools\audit\build_corpus.py
```

#### 第二步：離線自測（免 API，安全無副作用）

```powershell
# 1) 跑完整離線測試套件（涵蓋 Batch 0 + 口徑 C + 530/404 自動重試模擬）
& $py tools\audit\test_offline.py -v

# 2) 小樣本 dry-run（驗證 3000px 渲染＋no-think payload，不呼叫 API、不寫 checkpoint）
& $py tools\audit\run_audit.py --batch 1 --limit 5 --dry-run
& $py tools\audit\run_audit.py --batch 4 --limit 3 --dry-run
& $py tools\audit\run_audit.py --batch 5 --limit 3 --dry-run

# 3) 離線 mock 模擬（預設寫入獨立的 audit_l4\mock_run\，不污染正式進度）
& $py tools\audit\run_audit.py --batch 1 --limit 10 --mock
```

#### 第三步：手動按批次啟動真 Vision API（由 Kin 啟動）

> **安全閘門**：必須設定 `RUN_AUDIT=1`（或 `RUN_BATCH0=1`）先會發出真 API 請求。

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
$env:AUDIT_BASE_URL = "https://<your-tunnel>.trycloudflare.com/v1"
$env:AUDIT_API_KEY  = "sk-local"
$env:AUDIT_MODEL    = "default"
$env:RUN_AUDIT      = "1"

# 單批執行（預設 3000px、no-think、每卷獨立斷點續傳）
& $py tools\audit\run_audit.py --batch 1

# 或指定卷別／題號點火驗證
& $py tools\audit\run_audit.py --paper 2024_P2_zh --qno 1 --qno 2
```

#### 第四步：無人值守無限 Runner（`auto_loop.py`，建議長跑用）

```powershell
$py = "C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
$env:AUDIT_API_KEY = "sk-local"
$env:AUDIT_MODEL   = "default"
$env:RUN_AUDIT     = "1"

# 建議把 trycloudflare URL 寫入 api_url.txt；Colab 重啟後只需更新此檔，auto_loop 會自動熱重載
"https://<your-tunnel>.trycloudflare.com/v1" | Set-Content C:\Users\Administrator\dse_scan\audit_l4\api_url.txt

# 依序自動跑 Batch 1 -> 5；Colab VM 530/404 斷線自動等 15 分鐘（900s）重試；
# 全部跑完後每 5 分鐘（300s）待命重檢，無需人工干預
& $py tools\audit\auto_loop.py --batches 1,2,3,4,5 --url-file C:\Users\Administrator\dse_scan\audit_l4\api_url.txt
```

`auto_loop.py` 常用參數：

| 參數 | 預設值 | 說明 |
|---|---|---|
| `--batches` | `1,2,3,4,5` | 按序執行的批次清單（亦支援 `1-3` 等寫法） |
| `--url-file` | 無 | 每次重試前動態讀取 API URL（Colab 重起換 tunnel URL 免重啟腳本） |
| `--vm-retry-wait` | `900` | 偵測到 HTTP 530 / 404 / 502 / 503 / 504 或連線中斷時等待秒數（預設 15 分鐘） |
| `--idle-wait` | `300` | 全部批次完成後待命重檢間隔秒數（預設 5 分鐘） |
| `--batch-pause` | `30` | 單一 batch 完成後切換下一 batch 前停頓秒數 |
| `--chunk-limit` | 無 | 選填：每次最多跑 N 題就更新匯總報告再進入下一輪 |
| `--max-cycles` | `0` | 迴圈上限（`0`＝無限執行；測試可設 `2`） |

#### 第五步：隨時重新生成按卷報告與 `proof_desk` 隊列

```powershell
& $py tools\audit\report.py --work-dir C:\Users\Administrator\dse_scan\audit_l4
```

`reports\proof_desk_queue.json`（及各卷 `papers\<paper_id>\reports\proof_desk_cards.json`）採用與 `proof_desk_server.py` / `qrev_pager.py` / `ms_desk.py` 兼容的卡片格式（`schema: "dse_audit_proof_desk_v1"`）：
- `cards`：按 `P0 → P1` 排序，每張卡含 `id`、`unit_id`、`paper_id`、`kind`（`text`/`ms`/`fig`）、`desk_route`、`qno`、`page`、`src`、`figure`、`images_used`、`issues`（原圖 vs MD 雙邊截句）及 `suggested_choice`（A–E 建議鍵）。
- `by_route`：已按方案 §4.4 分好 `qrev_pager`（題目轉抄）、`ms_desk`（解答/MS）、`proof_desk_server`（圖形）。
- `by_paper` 與 `review_all_compat`：方便按卷或跨年直接載入校對台。
