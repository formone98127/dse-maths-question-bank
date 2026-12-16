# L4 視覺模型審核管線 — Batch 0 Pilot 操作指南

> **核心鐵律**：本管線只負責「發現＋雙邊舉證（原卷截句 vs MD 截句）＋嚴重度分級（P0–P3）」，**一律唔會自動修改任何 `.md` 或 `docs/data.js`**。所有標記問題須經人工校對確認後先落地修正。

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
