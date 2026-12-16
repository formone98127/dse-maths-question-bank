#!/usr/bin/env python3
"""Build full Scope C audit corpus (corpus.jsonl) from docs/data.js + dse_src/ md + figures.

Maps every question, solution/marking scheme, and Batch 5 figure asset to its
original HKDSE PDF in dsepaper_hk/manifest.csv and resolves exact 1-based PDF
page numbers using existing structured metadata (never guessing when data exists):
  1. Batch 0 manually verified maps (batch0_config.py)
  2. dse_scan/question-bank/cleaned*/qNN.json (explicit `page` field for all P2)
  3. dse_src/m2/out/*_MS_split.md (`<!-- 頁 [N] -->` comments)
  4. dse_scan/work*/raw_p1_*, work*/ms/, m1/out_2025/, m1/qp_* per-page OCR MD
  5. dse_scan/work_all/ms_out/msYYYY_en.md (`<!-- page N of M -->` blocks)
  6. dse_scan/m1/out/_work & m2/out/_work per-page OCR text (+ _qmap.json)
  7. PyMuPDF native PDF text layer (for digital/searchable PDFs)
  8. Conservative estimated window ONLY when a scanned PDF has zero text & zero OCR

Batches follow plans/L4審核方案-v1.md §5.3:
  - Batch 1: Core P1/P2 (questions + solutions), 2023–2025
  - Batch 2: Core P1/P2 (questions + solutions), 2018–2022
  - Batch 3: Core P1/P2 (questions + solutions), 2012–2017 + PP/SP
  - Batch 4: Extended Part M1 + M2 (questions + solutions), all years + PP
  - Batch 5: Figures (all docs/ SVGs + 0-GPU edge-clipping/blank flagged PNGs)

Core rule: READ-ONLY on all question bank content files. Writes only to --out
(default C:/Users/Administrator/dse_scan/audit_l4/corpus.jsonl).
"""
from __future__ import annotations

import argparse
import html as html_lib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import (
    CLEANED_QB_DIR,
    DEFAULT_AUDIT_ROOT,
    DSE_SCAN_ROOT,
    PDF_ROOT,
    REPO_ROOT,
)
from tools.audit.batch0_config import BATCH0_PAPERS
from tools.audit.md_parser import parse_markdown_questions, sha256_text
from tools.audit.render import ManifestEntry, _import_pymupdf, load_manifest

# Root solution MDs that exist in repo root but are not imported into docs/data.js
EXTRA_ROOT_SOLUTION_MDS: tuple[dict[str, str], ...] = (
    {
        "filename": "2012_P1_解答.md",
        "paper_id": "2012_P1_ms",
        "subject": "Core",
        "year": "2012",
        "paper": "Paper 1 Model Answer",
        "pcode": "P1",
        "lang": "en",
        "doc_kind": "solution_ms",
    },
    {
        "filename": "2012_II_解答.md",
        "paper_id": "2012_P2_zh_ms",
        "subject": "Core",
        "year": "2012",
        "paper": "Paper 2",
        "pcode": "P2",
        "lang": "zh",
        "doc_kind": "solution_p2",
    },
    {
        "filename": "2013_II_解答.md",
        "paper_id": "2013_P2_zh_ms",
        "subject": "Core",
        "year": "2013",
        "paper": "Paper 2",
        "pcode": "P2",
        "lang": "zh",
        "doc_kind": "solution_p2",
    },
)

BATCH1_YEARS = {"2023", "2024", "2025"}
BATCH2_YEARS = {"2018", "2019", "2020", "2021", "2022"}
BATCH3_YEARS = {"2012", "2013", "2014", "2015", "2016", "2017", "PP", "SP"}

_BATCH0_PAPER_IDS = {spec.paper_id for spec in BATCH0_PAPERS}
_BATCH0_PAGE_MAPS = {spec.paper_id: spec.q_to_pages for spec in BATCH0_PAPERS}

_RE_COVER_MARKER = re.compile(
    r"INSTRUCTIONS|GENERAL\s+INSTRUCTIONS|考生須知|本試卷|DO\s+NOT\s+TURN\s+OVER"
    r"|請勿翻閱|All\s+markers\s+should\s+adhere|General\s+Marking\s+Instructions"
    r"|Marking\s+Scheme.*General|HONG\s+KONG\s+DIPLOMA\s+OF\s+SECONDARY\s+EDUCATION"
    r"|FORMULAS\s+FOR\s+REFERENCE|參考公式",
    re.IGNORECASE,
)
_RE_BLANK_PAGE = re.compile(
    r"^(?:\s*Answers\s+written\s+in\s+the\s+margins\s+will\s+not\s+be\s+marked\.?\s*"
    r"|\s*寫於邊界以外的答案，將不予評閱。?\s*"
    r"|\s*請在此頁答題\.?\s*"
    r"|\s*Please\s+do\s+not\s+write\s+on\s+this\s+margin\.?\s*"
    r"|\s*Go\s+on\s+to\s+the\s+next\s+page\.?\s*"
    r"|\s*續後頁\.?\s*"
    r"|\s*\d{4}-DSE-MATH[^\n]*\s*"
    r"|\s*\d+\s*)*$",
    re.IGNORECASE,
)


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def assign_batch(subject: str, year: str, doc_kind: str) -> int:
    """Assign Batch 1..5 per plans/L4審核方案-v1.md §5.3."""
    if doc_kind in ("figure_svg", "figure_png"):
        return 5
    if subject in ("M1", "M2"):
        return 4
    yr = str(year).strip().upper()
    if yr in BATCH1_YEARS:
        return 1
    if yr in BATCH2_YEARS:
        return 2
    return 3


def html_to_markdown_text(raw_html: str) -> str:
    """Convert docs/data.js HTML (e.g. <table class="ms-table">) to clean Markdown."""
    if not raw_html:
        return ""
    s = raw_html.strip()

    # Convert HTML tables into Markdown pipe tables while keeping LaTeX verbatim.
    if "<table" in s.lower():
        rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", s, flags=re.DOTALL | re.IGNORECASE)
        md_rows: list[str] = []
        for r_idx, row_html in enumerate(rows):
            cells_raw = re.findall(
                r"<t([hd])\b[^>]*>(.*?)</t[hd]>",
                row_html,
                flags=re.DOTALL | re.IGNORECASE,
            )
            if not cells_raw:
                continue
            cleaned_cells: list[str] = []
            for _, cell_html in cells_raw:
                c = re.sub(r"<br\s*/?>", " ", cell_html, flags=re.IGNORECASE)
                c = re.sub(r"<img\b[^>]*src=[\"']([^\"']+)[\"'][^>]*>", r"![img](\1)", c, flags=re.IGNORECASE)
                c = re.sub(r"<[^>]+>", "", c)
                c = html_lib.unescape(c)
                c = re.sub(r"\s+", " ", c).strip()
                c = c.replace("|", r"\|")
                cleaned_cells.append(c)
            if any(cleaned_cells):
                md_rows.append("| " + " | ".join(cleaned_cells) + " |")
                if r_idx == 0 and any(tag.lower() == "th" for tag, _ in cells_raw):
                    md_rows.append("| " + " | ".join("---" for _ in cleaned_cells) + " |")
        if md_rows:
            return "\n".join(md_rows).strip()

    # Fallback: preserve image links and strip tags cleanly.
    s = re.sub(
        r"<img\b[^>]*src=[\"']([^\"']+)[\"'][^>]*>",
        r"![img](\1)",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"</p\s*>", "\n\n", s, flags=re.IGNORECASE)
    s = re.sub(r"</li\s*>", "\n", s, flags=re.IGNORECASE)
    s = re.sub(r"<li\b[^>]*>", "- ", s, flags=re.IGNORECASE)
    s = re.sub(r"<[^>]+>", "", s)
    s = html_lib.unescape(s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def load_data_js(data_js_path: Path) -> list[dict[str, Any]]:
    """Parse window.QB = {...} from docs/data.js."""
    raw = data_js_path.read_text(encoding="utf-8")
    m = re.search(r"window\.QB\s*=\s*(\{.*\})\s*;?\s*$", raw, flags=re.DOTALL)
    if not m:
        start = raw.index("{")
        end = raw.rindex("}") + 1
        qb = json.loads(raw[start:end])
    else:
        qb = json.loads(m.group(1))
    questions = qb.get("questions")
    if not isinstance(questions, list):
        raise ValueError(f"Expected 'questions' list in {data_js_path}")
    return questions


def _infer_data_js_lang(q: dict[str, Any], md_text: str) -> str:
    """Determine canonical language ('en' | 'zh') for a docs/data.js item."""
    paper = str(q.get("paper") or "").strip()
    qtype = str(q.get("type") or "").strip()
    fname = str(q.get("file") or "").strip()
    raw_lang = str(q.get("lang") or "").strip().lower()

    if paper in ("Paper 1M", "Paper 2M"):
        return "en"

    # Question papers & P2 solutions have unambiguous filenames.
    if "英文" in fname or "_EN" in fname or "_en" in fname or "solutions_EN" in fname:
        return "en"
    if "中文" in fname or "_zh" in fname or "詳解中文" in fname:
        return "zh"

    # Paper 1 MS: some files (e.g. 2013/2015/2017_Paper1_MS.md) are tagged lang="中文"
    # in data.js even though the body is English official Model Answer!
    # Inspect actual content CJK ratio so EN MS items match the EN Model Answer PDF.
    if paper == "Paper 1" and qtype == "解答":
        cjk = len(re.findall(r"[\u4e00-\u9fff]", md_text))
        latin = len(re.findall(r"[A-Za-z]", md_text))
        if cjk > 0 and cjk * 3 >= max(latin, 1):
            return "zh"
        if latin >= 10:
            return "en"

    if raw_lang in ("en", "english", "英文"):
        return "en"
    if raw_lang in ("zh", "chinese", "中文"):
        return "zh"

    cjk = len(re.findall(r"[\u4e00-\u9fff]", md_text))
    latin = len(re.findall(r"[A-Za-z]", md_text))
    return "zh" if cjk > latin else "en"


def _paper_meta_from_data_js(q: dict[str, Any], md_text: str) -> dict[str, str]:
    year = str(q.get("year") or "").strip()
    paper = str(q.get("paper") or "").strip()
    qtype = str(q.get("type") or "").strip()
    lang = _infer_data_js_lang(q, md_text)

    if paper == "Paper 1":
        subject, pcode = "Core", "P1"
    elif paper == "Paper 2":
        subject, pcode = "Core", "P2"
    elif paper == "Paper 1M":
        subject, pcode = "M1", "M1"
    elif paper == "Paper 2M":
        subject, pcode = "M2", "M2"
    else:
        subject, pcode = "Core", re.sub(r"\W+", "", paper) or "UNK"

    if qtype == "解答":
        doc_kind = "solution_p2" if pcode == "P2" else "solution_ms"
        paper_id = f"{year}_{pcode}_{lang}_ms"
    else:
        doc_kind = "question"
        paper_id = f"{year}_{pcode}_{lang}"

    return {
        "paper_id": paper_id,
        "subject": subject,
        "year": year,
        "paper": paper,
        "pcode": pcode,
        "lang": lang,
        "doc_kind": doc_kind,
    }


# ---------------------------------------------------------------------------
# Manifest PDF Resolver
# ---------------------------------------------------------------------------

def _effective_manifest_year(entry: ManifestEntry) -> str:
    """Correct known year metadata quirks in manifest.csv using the filename."""
    p = entry.rel_path
    if "Practice Paper" in p:
        return "PP"
    if "Sample Paper" in p:
        return "SP"
    # Fix id=83 (year=2021 col, filename says Mathematics 2022 Paper 2)
    # Fix id=113 (year=2012 col, filename says Mathematics 2025 Model Answer)
    m = re.search(r"Mathematics\s+(20\d{2})\b", p)
    if m:
        return m.group(1)
    m2 = re.search(r"mathematics(?:-extended)?-(20\d{2})-", p, flags=re.IGNORECASE)
    if m2:
        return m2.group(1)
    return entry.year


class ManifestResolver:
    """Resolve (subject, year, pcode, lang, doc_kind) -> (manifest_id, pdf_path, total_pages)."""

    def __init__(
        self,
        pdf_root: Path = PDF_ROOT,
        dse_scan_root: Path = DSE_SCAN_ROOT,
    ) -> None:
        self.pdf_root = Path(pdf_root)
        self.dse_scan_root = Path(dse_scan_root)
        self.entries: list[ManifestEntry] = []
        manifest_csv = self.pdf_root / "manifest.csv"
        if manifest_csv.exists():
            self.entries = [
                e for e in load_manifest(manifest_csv)
                if e.subject in ("數學", "數學延伸部分")
            ]
        self._page_count_cache: dict[str, int] = {}
        self._pdf_text_cache: dict[str, list[str]] = {}

    def get_pdf_page_count(self, pdf_path: Path) -> int:
        key = str(pdf_path)
        if key not in self._page_count_cache:
            pymupdf = _import_pymupdf()
            with pymupdf.open(key) as doc:
                self._page_count_cache[key] = len(doc)
        return self._page_count_cache[key]

    def get_pdf_texts(self, pdf_path: Path) -> list[str]:
        """Extract 1-based page texts (index 0 = page 1) with caching."""
        key = str(pdf_path)
        if key not in self._pdf_text_cache:
            pymupdf = _import_pymupdf()
            with pymupdf.open(key) as doc:
                self._pdf_text_cache[key] = [
                    doc[i].get_text("text") or "" for i in range(len(doc))
                ]
            self._page_count_cache[key] = len(self._pdf_text_cache[key])
        return self._pdf_text_cache[key]

    def resolve(
        self,
        *,
        subject: str,
        year: str,
        pcode: str,
        lang: str,
        doc_kind: str,
    ) -> tuple[str | None, str | None, Path | None, int | None]:
        """Return (manifest_id, rel_or_abs_pdf_path, resolved_Path, total_pages)."""
        lang_zh = "中文" if lang == "zh" else "英文"
        yr = str(year).strip()

        cands: list[ManifestEntry] = []

        if subject == "Core" and pcode == "P1" and doc_kind == "question":
            for e in self.entries:
                if e.subject != "數學" or e.language != lang_zh:
                    continue
                if e.paper_type in ("模擬試卷", "單元練習"):
                    continue
                p = e.rel_path
                if _effective_manifest_year(e) != yr:
                    continue
                if "Paper 1" in p and "Model" not in p and "with answer" not in p:
                    cands.append(e)

        elif subject == "Core" and pcode == "P2" and doc_kind in ("question", "solution_p2"):
            for e in self.entries:
                if e.subject != "數學" or e.language != lang_zh:
                    continue
                if e.paper_type in ("模擬試卷", "單元練習"):
                    continue
                p = e.rel_path
                if _effective_manifest_year(e) != yr:
                    continue
                if "Paper 2" in p and "Model" not in p and "with answer" not in p:
                    cands.append(e)

        elif subject == "Core" and pcode == "P1" and doc_kind == "solution_ms":
            if lang == "en":
                for e in self.entries:
                    if e.subject != "數學" or e.language != "英文":
                        continue
                    if _effective_manifest_year(e) != yr:
                        continue
                    if "Model Answer" in e.rel_path:
                        cands.append(e)
            else:
                for e in self.entries:
                    if e.subject != "數學" or e.language != "中文":
                        continue
                    if _effective_manifest_year(e) != yr:
                        continue
                    p = e.rel_path
                    if ("Model Solutions" in p or "Model Answer" in p) and "Paper 2Model" not in p and "MC Model" not in p:
                        cands.append(e)
                # Prefer explicit Paper 1 Model Solutions (e.g. 2016 id=102 over id=101)
                cands.sort(key=lambda e: (0 if "Paper 1" in e.rel_path else 1, int(e.id)))

        elif subject in ("M1", "M2"):
            mod = subject.lower()  # m1 or m2
            if doc_kind == "question":
                # Prefer 數學延伸部分 standalone question paper
                for e in self.entries:
                    if e.subject != "數學延伸部分" or e.language != "英文":
                        continue
                    if _effective_manifest_year(e) != yr:
                        continue
                    pl = e.rel_path.lower()
                    if f"-{mod}-" in pl and "-ms-" not in pl and "-cp-" not in pl and "-sol-" not in pl and "year-dump" not in pl:
                        cands.append(e)
            else:
                for e in self.entries:
                    if e.subject != "數學延伸部分" or e.language != "英文":
                        continue
                    if _effective_manifest_year(e) != yr:
                        continue
                    pl = e.rel_path.lower()
                    if f"-{mod}-ms-" in pl:
                        cands.append(e)

            # Fallback for PP M1 (stored in dse_scan/m1/raw/pp_pp.pdf & pp_ans.pdf)
            if not cands and subject == "M1" and yr in ("PP", "SP"):
                fname = f"{yr.lower()}_{'pp' if doc_kind == 'question' else 'ans'}.pdf"
                local_pdf = self.dse_scan_root / "m1" / "raw" / fname
                if local_pdf.exists():
                    total = self.get_pdf_page_count(local_pdf)
                    return (f"local:m1/{fname}", str(local_pdf), local_pdf, total)

        if not cands:
            return (None, None, None, None)

        chosen = cands[0]
        pdf_path = chosen.resolve_path(self.pdf_root)
        if not pdf_path.exists():
            return (chosen.id, chosen.rel_path, None, None)
        total = self.get_pdf_page_count(pdf_path)
        return (chosen.id, chosen.rel_path, pdf_path, total)


# ---------------------------------------------------------------------------
# Exact Page-Mapping Engine (structured JSON + OCR + PDF text + monotonic DP)
# ---------------------------------------------------------------------------

def _extract_tokens(text: str) -> set[str]:
    """Extract distinctive math/CJK/numeric tokens for page matching."""
    if not text:
        return set()
    # Strip markdown image links and LaTeX command names that differ across OCR engines
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    s = re.sub(r"\\(?:frac|dfrac|tfrac|left|right|text|mathrm|mathbf|quad|qquad|begin|end)\b", " ", s)
    tokens: set[str] = set()
    # Numbers >= 2 digits or decimals
    for m in re.findall(r"\d+(?:\.\d+)?", s):
        if len(m) >= 2 or "." in m:
            tokens.add(f"N:{m}")
    # English words >= 4 chars (skip ultra-common exam boilerplate)
    stop_en = {
        "find", "marks", "mark", "question", "section", "paper", "figure",
        "given", "that", "with", "from", "this", "where", "which", "shown",
        "answer", "solution", "remarks", "hence", "otherwise", "value", "values",
        "total", "each", "both", "only", "correct", "following", "express",
    }
    for w in re.findall(r"[A-Za-z]{4,}", s):
        wl = w.lower()
        if wl not in stop_en:
            tokens.add(f"E:{wl}")
    # CJK bigrams
    cjk_runs = re.findall(r"[\u4e00-\u9fff]{2,}", s)
    stop_zh = {"下列", "何者", "正確", "答案", "試卷", "題目", "分數", "評卷", "參考", "圖中", "所示", "求該", "已知", "設該"}
    for run in cjk_runs:
        for i in range(len(run) - 1):
            bg = run[i : i + 2]
            if bg not in stop_zh:
                tokens.add(f"Z:{bg}")
    return tokens


def _question_anchor_score(page_text: str, qno: int, doc_kind: str) -> float:
    """Score how strongly `page_text` contains an explicit question start for `qno`."""
    if not page_text or not page_text.strip():
        return -1.0
    score = 0.0
    # Penalize obvious cover/instruction pages
    if _RE_COVER_MARKER.search(page_text) and len(page_text) < 2500:
        # Check if this is purely instructions (no math markers or high qno)
        if qno == 1 and ("INSTRUCTIONS" in page_text.upper() or "考生須知" in page_text or "all markers should adhere" in page_text.lower()):
            score -= 6.0

    # Strong line-start question heading patterns
    pats = [
        # Markdown / plain line start: `12. `, `# 12. `, `**12.** `
        rf"(?m)^\s*(?:#+\s*|\*\*)?{qno}\s*[\.\、\)]\s+\S",
        # Standalone number on a line (common in scanned P1 / M1 / M2 PDFs)
        rf"(?m)^\s*(?:\*\*)?{qno}\.?\s*(?:\*\*)?\s*$",
        # `Question 12` / `第 12 題` / `Q12`
        rf"(?mi)^\s*(?:#+\s*)?(?:Question\s+{qno}|Q\s*{qno}|第\s*{qno}\s*題)\b",
    ]
    if doc_kind == "solution_ms":
        pats.extend([
            # Markdown table cell: `| 12. |` or `| 12 |`
            rf"(?m)^\|\s*\*?\*?{qno}\.?\*?\*?\s*\|",
            # HTML table cell (ms_out): `>12.</td>` or `>12</td>`
            rf"(?i)<td\b[^>]*>\s*{qno}\.?\s*</td>",
        ])

    for idx, pat in enumerate(pats):
        if re.search(pat, page_text):
            score += 5.0 if idx in (0, 2, 3, 4) else 3.5
            break

    return score


def locate_pages_monotonic(
    page_texts: list[str],
    q_items: list[tuple[int, str]],
    *,
    doc_kind: str = "question",
    allow_page1: bool = True,
    max_pages_per_q: int = 3,
) -> dict[int, list[int]]:
    """Align sorted questions (qno, md_text) monotonically to 1-based page numbers.

    Uses Viterbi / dynamic programming combining explicit question-number anchor
    scores with distinctive content token overlap against each question's md_text.
    """
    n_pages = len(page_texts)
    if n_pages == 0 or not q_items:
        return {}

    ordered = sorted(q_items, key=lambda x: x[0])
    n_q = len(ordered)

    # Pre-tokenize pages and detect blank/margin-only pages
    page_tokens = [_extract_tokens(t) for t in page_texts]
    is_blank = [
        (not t.strip()) or bool(_RE_BLANK_PAGE.match(t.strip()))
        for t in page_texts
    ]
    is_cover_p1 = (
        (not allow_page1)
        or (
            n_pages > 2
            and bool(_RE_COVER_MARKER.search(page_texts[0]))
            and not re.search(r"(?m)^\|\s*1\.?\s*\||<td\b[^>]*>\s*1\.?\s*</td>", page_texts[0])
        )
    )
    min_start_p = 1 if is_cover_p1 and n_pages > 1 else 0  # 0-based page index

    # Build emission score matrix S[i][p] (question i starting on 0-based page p)
    scores: list[list[float]] = []
    for i, (qno, md_text) in enumerate(ordered):
        q_toks = _extract_tokens(md_text)
        row: list[float] = []
        for p in range(n_pages):
            if p < min_start_p:
                row.append(-50.0)
                continue
            if is_blank[p]:
                row.append(-15.0)
                continue
            anc = _question_anchor_score(page_texts[p], qno, doc_kind)
            # Token overlap (IDF-like normalized by sqrt(|q_toks|))
            overlap = 0.0
            if q_toks and page_tokens[p]:
                common = q_toks & page_tokens[p]
                overlap = (len(common) / math.sqrt(len(q_toks))) * 3.0
                # Cap extreme overlap so one noisy page doesn't drown anchors
                overlap = min(overlap, 12.0)
            # Mild positional prior (tie-breaker only, tiny weight)
            expected_p = min_start_p + (i / max(n_q - 1, 1)) * max(n_pages - 1 - min_start_p, 1)
            pos_prior = -0.04 * abs(p - expected_p)
            row.append(anc + overlap + pos_prior)
        scores.append(row)

    # Monotonic DP: dp[i][p] = best score placing q[0..i] with q[i] at page p (p_i >= p_{i-1})
    dp = [[-1e9] * n_pages for _ in range(n_q)]
    parent = [[-1] * n_pages for _ in range(n_q)]
    for p in range(n_pages):
        dp[0][p] = scores[0][p]

    for i in range(1, n_q):
        best_prev_val = -1e9
        best_prev_p = 0
        for p in range(n_pages):
            if dp[i - 1][p] > best_prev_val:
                best_prev_val = dp[i - 1][p]
                best_prev_p = p
            dp[i][p] = best_prev_val + scores[i][p]
            parent[i][p] = best_prev_p

    # Backtrack
    best_last_p = max(range(n_pages), key=lambda p: dp[n_q - 1][p])
    start_pages_0 = [0] * n_q
    cur_p = best_last_p
    for i in range(n_q - 1, -1, -1):
        start_pages_0[i] = cur_p
        cur_p = parent[i][cur_p]

    # Expand multi-page questions cleanly (skip blank answer pages!)
    result: dict[int, list[int]] = {}
    for i, (qno, md_text) in enumerate(ordered):
        sp = start_pages_0[i]
        next_sp = start_pages_0[i + 1] if i + 1 < n_q else n_pages
        q_toks = _extract_tokens(md_text)
        pages_1 = [sp + 1]
        # Check intermediate pages between sp and next_sp
        for cand_p in range(sp + 1, min(next_sp, sp + max_pages_per_q)):
            if is_blank[cand_p]:
                continue
            # Include continuation page if it shares tokens with md_text or has real content
            # and doesn't look like the cover/end-of-paper boilerplate
            if len(page_texts[cand_p].strip()) < 40:
                continue
            if doc_kind == "solution_ms":
                pages_1.append(cand_p + 1)
            else:
                common = q_toks & page_tokens[cand_p] if q_toks else set()
                if len(common) >= 2 or re.search(r"\([bcdef]\)|\([iv]+\)", page_texts[cand_p]):
                    pages_1.append(cand_p + 1)
        result[qno] = pages_1

    return result


def _load_cleaned_p2_pages(
    year: str,
    lang: str,
    cleaned_qb_dir: Path = CLEANED_QB_DIR,
    dse_scan_root: Path = DSE_SCAN_ROOT,
) -> tuple[dict[int, list[int]], str]:
    """Load exact page numbers from dse_scan/question-bank/cleaned{year}_p2[_zh]/qNN.json."""
    suffix = "_zh" if lang == "zh" else ""
    cdir = cleaned_qb_dir / f"cleaned{year}_p2{suffix}"
    if not cdir.is_dir():
        return {}, ""

    q_map: dict[int, list[int]] = {}
    for jf in sorted(cdir.glob("q*.json")):
        try:
            obj = json.loads(jf.read_text(encoding="utf-8"))
        except Exception:
            continue
        qno = obj.get("number")
        page = obj.get("page")
        if qno is not None and page is not None:
            q_map[int(qno)] = [int(page)]

    # If a couple of qNN.json files are missing (e.g. cleaned2020_p2_zh lacks Q38, Q39),
    # fill them from work{year}/raw{_zh}/pNN.md or monotonic neighbor bounds.
    if q_map and len(q_map) < 45:
        raw_dir = dse_scan_root / f"work{year}" / ("raw_zh" if lang == "zh" else "raw")
        if raw_dir.is_dir():
            p_files = sorted(raw_dir.glob("p*.md"))
            if p_files:
                raw_texts = [p.read_text(encoding="utf-8", errors="replace") for p in p_files]
                for missing_q in sorted(set(range(1, 46)) - set(q_map)):
                    # Search within neighbor page window
                    lo = max((q_map[q][0] for q in q_map if q < missing_q), default=1)
                    hi = min((q_map[q][0] for q in q_map if q > missing_q), default=len(raw_texts))
                    found_p = None
                    for pno in range(lo, min(hi, len(raw_texts)) + 1):
                        if re.search(rf"(?m)^\s*(?:\*\*)?{missing_q}\s*\.", raw_texts[pno - 1]):
                            found_p = pno
                            break
                    q_map[missing_q] = [found_p if found_p is not None else lo]

    return q_map, "cleaned_json"


def _load_m2_split_page_comments(md_path: Path) -> dict[int, list[int]]:
    """Extract `## 第 N 題  <!-- 頁 [2, 3]｜... -->` exact page numbers from M2 MS split MDs."""
    if not md_path.exists():
        return {}
    out: dict[int, list[int]] = {}
    pat = re.compile(r"^##\s+第\s*(\d+)\s*題.*<!--\s*頁\s*\[([0-9,\s]+)\]")
    for line in md_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = pat.match(line)
        if m:
            qno = int(m.group(1))
            pages = [int(x.strip()) for x in m.group(2).split(",") if x.strip().isdigit()]
            if pages:
                out[qno] = pages
    return out


def _load_ms_out_pages(year: str, expected_pages: int, dse_scan_root: Path) -> list[str] | None:
    """Load per-page text blocks from dse_scan/work_all/ms_out/ms{year}_en.md (or ms2025_p1.md)."""
    ms_out_dir = dse_scan_root / "work_all" / "ms_out"
    candidates = [
        ms_out_dir / f"ms{year}_en.md",
        ms_out_dir / f"ms{year}_p1.md",
    ]
    for path in candidates:
        if not path.exists():
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        parts = re.split(r"<!--\s*page\s+(\d+)\s+of\s+(\d+)\s*-->", raw)
        if len(parts) < 4:
            continue
        page_map: dict[int, str] = {}
        total_declared = 0
        # parts = [prefix, p1, total, body1, p2, total, body2, ...]
        for idx in range(1, len(parts) - 2, 3):
            pno = int(parts[idx])
            total_declared = int(parts[idx + 1])
            page_map[pno] = parts[idx + 2]
        if total_declared == expected_pages and page_map:
            return [page_map.get(p, "") for p in range(1, expected_pages + 1)]
    return None


def _load_numbered_page_files(
    directory: Path,
    pattern: str,
    expected_pages: int,
    allow_diff: int = 1,
) -> list[str] | None:
    """Load p01..pNN text/md files if count matches the PDF page count (within allow_diff)."""
    if not directory.is_dir():
        return None
    files = sorted(directory.glob(pattern))
    if not files:
        return None
    indexed: dict[int, Path] = {}
    for f in files:
        m = re.search(r"p(\d+)", f.stem)
        if m:
            indexed[int(m.group(1))] = f
    if not indexed or abs(len(indexed) - expected_pages) > allow_diff:
        return None
    return [
        indexed[p].read_text(encoding="utf-8", errors="replace") if p in indexed else ""
        for p in range(1, expected_pages + 1)
    ]


def resolve_paper_pages(
    *,
    paper_id: str,
    subject: str,
    year: str,
    pcode: str,
    lang: str,
    doc_kind: str,
    q_items: list[tuple[int, str]],
    pdf_path: Path | None,
    pdf_total_pages: int | None,
    resolver: ManifestResolver,
    repo_root: Path = REPO_ROOT,
    cleaned_qb_dir: Path = CLEANED_QB_DIR,
    dse_scan_root: Path = DSE_SCAN_ROOT,
) -> tuple[dict[int, list[int]], str]:
    """Resolve exact 1-based PDF page list for every question in a paper."""
    if pdf_path is None or not pdf_total_pages:
        return {}, "unmapped"

    # 1. Manually verified Batch 0 page maps
    if paper_id in _BATCH0_PAGE_MAPS:
        b0 = _BATCH0_PAGE_MAPS[paper_id]
        if all(1 <= p <= pdf_total_pages for ps in b0.values() for p in ps):
            return {q: list(ps) for q, ps in b0.items()}, "batch0_verified"
    if paper_id == "2012_P1_en_ms" and pdf_total_pages == 10:
        b0 = _BATCH0_PAGE_MAPS["2012_P1_ms"]
        return {q: list(ps) for q, ps in b0.items()}, "batch0_verified"

    # 2. Core P2 structured JSONs (`cleaned{year}_p2[_zh]/qNN.json`)
    if subject == "Core" and pcode == "P2":
        q_map, src = _load_cleaned_p2_pages(year, lang, cleaned_qb_dir, dse_scan_root)
        if q_map:
            min_cleaned = min(p for ps in q_map.values() for p in ps)
            max_cleaned = max(p for ps in q_map.values() for p in ps)
            # Case A: Cover-page stripped PDF (e.g. 2023 P2 en: cleaned 2..15 vs 14-page PDF)
            if max_cleaned > pdf_total_pages and (max_cleaned - pdf_total_pages) <= 2 and min_cleaned > (max_cleaned - pdf_total_pages):
                shift = max_cleaned - pdf_total_pages
                shifted = {
                    q: [max(1, min(pdf_total_pages, p - shift)) for p in ps]
                    for q, ps in q_map.items()
                }
                return shifted, "cleaned_json_shifted"
            # Case B: Genuine 2-up landscape PDF (e.g. 2014 P2 zh: 8 A3 landscape sheets = 16 A4 pages)
            if max_cleaned >= pdf_total_pages * 1.5 and math.ceil(max_cleaned / 2) <= pdf_total_pages:
                folded = {
                    q: sorted({max(1, min(pdf_total_pages, math.ceil(p / 2))) for p in ps})
                    for q, ps in q_map.items()
                }
                return folded, "cleaned_json_2up"
            valid = {
                q: [p for p in ps if 1 <= p <= pdf_total_pages]
                for q, ps in q_map.items()
            }
            if valid and all(valid.values()):
                return valid, src

    # 3. M2 MS embedded `<!-- 頁 [N] -->` comments in dse_src/m2/out/{year}_MS_split.md
    if subject == "M2" and doc_kind == "solution_ms":
        split_md = repo_root / "dse_src" / "m2" / "out" / f"{year}_MS_split.md"
        q_map = _load_m2_split_page_comments(split_md)
        if q_map:
            valid = {
                q: [p for p in ps if 1 <= p <= pdf_total_pages]
                for q, ps in q_map.items()
            }
            if len(valid) >= len(q_items) - 1 and all(valid.values()):
                return valid, "m2_split_comment"

    # 4. Per-page OCR markdowns in dse_scan/work* & m1/
    page_texts: list[str] | None = None
    page_source = ""

    if subject == "Core" and pcode == "P1" and doc_kind == "question":
        work_sub = f"raw_p1_{lang}"
        work_dir = dse_scan_root / f"work{year}" / work_sub
        page_texts = _load_numbered_page_files(work_dir, "p*.md", pdf_total_pages)
        if page_texts:
            page_source = "raw_page_md"

    elif subject == "Core" and pcode == "P1" and doc_kind == "solution_ms":
        if lang == "en":
            page_texts = _load_ms_out_pages(year, pdf_total_pages, dse_scan_root)
            if page_texts:
                page_source = "ms_out_comment"
        else:
            work_dir = dse_scan_root / f"work{year}" / "ms"
            page_texts = _load_numbered_page_files(work_dir, "p*.md", pdf_total_pages)
            if page_texts:
                page_source = "raw_page_md"

    elif subject == "M1":
        if year == "2025":
            pref = "pp_p*.md" if doc_kind == "question" else "ms_p*.md"
            page_texts = _load_numbered_page_files(dse_scan_root / "m1" / "out_2025", pref, pdf_total_pages)
            if page_texts:
                page_source = "raw_page_md"
        if page_texts is None and doc_kind == "question":
            page_texts = _load_numbered_page_files(dse_scan_root / "m1" / f"qp_{year}", "p*.md", pdf_total_pages)
            if page_texts:
                page_source = "raw_page_md"
        if page_texts is None:
            kind_tok = "pp" if doc_kind == "question" else "ans"
            page_texts = _load_numbered_page_files(
                dse_scan_root / "m1" / "out" / "_work",
                f"{year}_{kind_tok}_p*.txt",
                pdf_total_pages,
            )
            if page_texts:
                page_source = "work_txt"

    elif subject == "M2":
        kind_tok = "pp" if doc_kind == "question" else "ms"
        page_texts = _load_numbered_page_files(
            dse_scan_root / "m2" / "out" / "_work",
            f"{year}_{kind_tok}_p*.txt",
            pdf_total_pages,
        )
        if page_texts:
            page_source = "work_txt"

    if page_texts is not None:
        q_map = locate_pages_monotonic(
            page_texts,
            q_items,
            doc_kind=doc_kind,
            allow_page1=(doc_kind == "solution_ms"),
        )
        if q_map:
            return q_map, page_source

    # 5. PyMuPDF native embedded text layer
    pdf_texts = resolver.get_pdf_texts(pdf_path)
    total_chars = sum(len(t.strip()) for t in pdf_texts)
    if total_chars >= 200:
        q_map = locate_pages_monotonic(
            pdf_texts,
            q_items,
            doc_kind=doc_kind,
            allow_page1=(doc_kind == "solution_ms"),
        )
        if q_map:
            return q_map, "pdf_text"

    # 6. Last-resort fallback: conservative proportional window (clearly tagged!)
    ordered_qnos = sorted(q for q, _ in q_items)
    first_content_p = 1 if doc_kind == "solution_ms" else min(2, pdf_total_pages)
    last_content_p = max(first_content_p, pdf_total_pages - (0 if doc_kind == "solution_ms" else 1))
    span = max(last_content_p - first_content_p, 1)
    est: dict[int, list[int]] = {}
    for idx, qno in enumerate(ordered_qnos):
        p_center = first_content_p + int(round(idx * span / max(len(ordered_qnos) - 1, 1)))
        p_center = max(first_content_p, min(last_content_p, p_center))
        window = [p_center]
        if p_center + 1 <= last_content_p and pdf_total_pages > len(ordered_qnos):
            window.append(p_center + 1)
        est[qno] = window
    return est, "estimated_range"


# ---------------------------------------------------------------------------
# Root MD Line-Range Indexer (enriches docs/data.js items with exact Lstart-Lend)
# ---------------------------------------------------------------------------

def _index_repo_md_lines(repo_root: Path) -> dict[str, dict[int, tuple[int, int]]]:
    """Build {filename: {qno: (line_start, line_end)}} for root and dse_src MDs."""
    index: dict[str, dict[int, tuple[int, int]]] = {}
    for md_path in sorted(repo_root.glob("*.md")):
        name = md_path.name
        if not re.match(r"^(?:20\d{2}|PP|SP)_", name):
            continue
        try:
            units = parse_markdown_questions(
                md_path,
                paper_id="idx",
                year="0",
                paper="idx",
                lang="en",
                repo_root=repo_root,
            )
            index[name] = {u.qno: (u.line_start, u.line_end) for u in units}
        except Exception:
            continue
    return index


# ---------------------------------------------------------------------------
# Batch 5: Deterministic 0-GPU Figure Audit (45+ SVGs + Edge-Clipped PNGs)
# ---------------------------------------------------------------------------

_DARK_XLATE = bytes(1 if b < 235 else 0 for b in range(256))


def _analyze_png_ink(png_path: Path) -> dict[str, Any]:
    """Run fast C-speed deterministic 0-GPU blank & outer-2px edge-clipping ink checks."""
    pymupdf = _import_pymupdf()
    pix = pymupdf.Pixmap(str(png_path))
    if pix.n > 4:
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    if pix.alpha:
        pix = pymupdf.Pixmap(pix, 0)
    if pix.n != 1:
        pix = pymupdf.Pixmap(pymupdf.csGRAY, pix)

    w, h = pix.width, pix.height
    samples = pix.samples
    if w == 0 or h == 0 or not samples:
        return {"width": w, "height": h, "ink_ratio": 0.0, "edge_ink_max": 0.0, "flagged": True, "reason": "empty_image"}

    dark_mask = samples.translate(_DARK_XLATE)
    dark_total = dark_mask.count(1)
    ink_ratio = round(dark_total / (w * h), 5)

    border = 2
    b_h = min(border, h)
    b_w = min(border, w)
    top_dark = dark_mask[: b_h * w].count(1)
    bot_dark = dark_mask[(h - b_h) * w :].count(1)
    top_ratio = top_dark / max(b_h * w, 1)
    bot_ratio = bot_dark / max(b_h * w, 1)

    # Slice left & right b_w columns across all rows in C
    left_dark = sum(dark_mask[col::w].count(1) for col in range(b_w))
    right_dark = sum(dark_mask[w - 1 - col :: w].count(1) for col in range(b_w))
    left_ratio = left_dark / max(b_w * h, 1)
    right_ratio = right_dark / max(b_w * h, 1)

    edges = {
        "top": round(top_ratio, 4),
        "bottom": round(bot_ratio, 4),
        "left": round(left_ratio, 4),
        "right": round(right_ratio, 4),
    }
    edge_max = max(edges.values())
    reasons: list[str] = []
    if ink_ratio < 0.001:
        reasons.append("blank_image")
    if edge_max > 0.005:
        clipped_sides = [k for k, v in edges.items() if v > 0.005]
        reasons.append(f"edge_clip:{','.join(clipped_sides)}")

    return {
        "width": w,
        "height": h,
        "ink_ratio": ink_ratio,
        "edges": edges,
        "edge_ink_max": edge_max,
        "flagged": bool(reasons),
        "reason": ";".join(reasons) if reasons else "ok",
    }


def _parse_fig_dir_meta(dirname: str) -> tuple[str, str, str] | None:
    """Parse docs figure folder name -> (year, pcode, lang), e.g. '2015P2_figs_svg' -> ('2015','P2','en')."""
    d = dirname.strip()
    m = re.match(
        r"^(20\d{2}|PP|SP)_?(P[12]|M[12])(?:_(zh|en))?_figs(?:_svg)?$",
        d,
        flags=re.IGNORECASE,
    )
    if m:
        yr = m.group(1).upper()
        pcode = m.group(2).upper()
        lang = (m.group(3) or "en").lower()
        return (yr, pcode, lang)
    m2 = re.match(r"^(M[12])_(20\d{2}|PP|SP)_figs$", d, flags=re.IGNORECASE)
    if m2:
        return (m2.group(2).upper(), m2.group(1).upper(), "en")
    return None


def _build_batch5_figure_records(
    *,
    repo_root: Path,
    existing_records: list[dict[str, Any]],
    resolver: ManifestResolver,
    scan_png_edges: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Build Batch 5 figure audit records (all SVGs + edge-clipped/blank PNGs)."""
    docs_dir = repo_root / "docs"
    if not docs_dir.is_dir():
        return [], {"svgs": 0, "pngs_scanned": 0, "pngs_flagged": 0}

    # Index parent paper_id -> {qno: record} and figure-name -> qno from existing corpus text
    by_paper_q: dict[tuple[str, int], dict[str, Any]] = {}
    fig_ref_to_q: dict[tuple[str, str], int] = {}
    for rec in existing_records:
        if rec.get("doc_kind") == "question":
            by_paper_q[(rec["paper_id"], int(rec["qno"]))] = rec
            for m in re.finditer(r"!\[[^\]]*\]\(([^)]+)\)", rec.get("md_text") or ""):
                ref = m.group(1).replace("\\", "/")
                parts = ref.split("/")
                if len(parts) >= 2:
                    fig_ref_to_q[(parts[-2], Path(parts[-1]).stem.lower())] = int(rec["qno"])

    records: list[dict[str, Any]] = []
    svg_count = 0
    png_scanned = 0
    png_flagged = 0

    for sub in sorted(docs_dir.iterdir()):
        if not sub.is_dir():
            continue
        meta = _parse_fig_dir_meta(sub.name)
        if not meta:
            continue
        year, pcode, lang = meta
        subject = "Core" if pcode in ("P1", "P2") else pcode
        parent_paper_id = f"{year}_{pcode}_{lang}"
        if not any((parent_paper_id, q) in by_paper_q for q in range(1, 46)):
            # Fall back to opposite language if parent folder omitted _zh (e.g. SP_P1_zh_figs or 2012_P1_figs_svg)
            alt_lang = "zh" if lang == "en" else "en"
            alt_pid = f"{year}_{pcode}_{alt_lang}"
            if any((alt_pid, q) in by_paper_q for q in range(1, 46)):
                parent_paper_id = alt_pid
                lang = alt_lang

        # 1) All SVGs in this folder -> always included in Batch 5
        for svg_path in sorted(sub.glob("*.svg")):
            svg_count += 1
            qno = _infer_qno_from_fig_name(sub.name, svg_path.stem, fig_ref_to_q)
            parent = by_paper_q.get((parent_paper_id, qno)) if qno else None
            manifest_id, pdf_rel, _, pdf_total = (
                (parent["manifest_id"], parent["pdf_path"], None, parent["pdf_total_pages"])
                if parent
                else resolver.resolve(subject=subject, year=year, pcode=pcode, lang=lang, doc_kind="question")
            )
            pages = list(parent["pages"]) if parent and parent.get("pages") else []
            page_primary = pages[0] if pages else None
            rel_svg = svg_path.relative_to(repo_root).as_posix()
            fig_paper_id = f"fig_{sub.name}"
            stem_clean = re.sub(r"[^A-Za-z0-9_]+", "_", svg_path.stem)
            unit_id = f"{fig_paper_id}_{stem_clean}"
            md_text = (
                f"Figure SVG: `{rel_svg}` (parent `{parent_paper_id}` Q{qno or '?'})\n"
                + ((parent.get("md_text") or "")[:400] if parent else "")
            ).strip()

            records.append(
                {
                    "unit_id": unit_id,
                    "paper_id": fig_paper_id,
                    "parent_paper_id": parent_paper_id,
                    "batch": 5,
                    "is_batch0": False,
                    "subject": subject,
                    "year": year,
                    "paper": f"{pcode} Figures (SVG)",
                    "lang": lang,
                    "doc_kind": "figure_svg",
                    "qno": qno or 0,
                    "page": page_primary,
                    "pages": pages,
                    "page_source": parent["page_source"] if parent else "unmapped",
                    "manifest_id": manifest_id,
                    "pdf_path": pdf_rel,
                    "pdf_total_pages": pdf_total,
                    "md_text": md_text,
                    "md_sha256": sha256_text(svg_path.read_text(encoding="utf-8", errors="replace")),
                    "source": rel_svg,
                    "source_file": rel_svg,
                    "source_line_start": None,
                    "source_line_end": None,
                    "figure_path": rel_svg,
                    "figure_check": {"kind": "svg", "flagged": True, "reason": "svg_full_review"},
                }
            )

        # 2) All PNGs in this folder -> 0-GPU deterministic ink/edge-clip check
        if scan_png_edges and "svg" not in sub.name.lower():
            for png_path in sorted(sub.glob("*.png")):
                png_scanned += 1
                chk = _analyze_png_ink(png_path)
                if not chk["flagged"]:
                    continue
                png_flagged += 1
                qno = _infer_qno_from_fig_name(sub.name, png_path.stem, fig_ref_to_q)
                parent = by_paper_q.get((parent_paper_id, qno)) if qno else None
                manifest_id, pdf_rel, _, pdf_total = (
                    (parent["manifest_id"], parent["pdf_path"], None, parent["pdf_total_pages"])
                    if parent
                    else resolver.resolve(subject=subject, year=year, pcode=pcode, lang=lang, doc_kind="question")
                )
                pages = list(parent["pages"]) if parent and parent.get("pages") else []
                page_primary = pages[0] if pages else None
                rel_png = png_path.relative_to(repo_root).as_posix()
                fig_paper_id = f"fig_{sub.name}"
                stem_clean = re.sub(r"[^A-Za-z0-9_]+", "_", png_path.stem)
                unit_id = f"{fig_paper_id}_{stem_clean}"
                md_text = (
                    f"Figure PNG: `{rel_png}` (parent `{parent_paper_id}` Q{qno or '?'}; "
                    f"auto-check: {chk['reason']}, edge_ink_max={chk['edge_ink_max']})\n"
                    + ((parent.get("md_text") or "")[:300] if parent else "")
                ).strip()

                records.append(
                    {
                        "unit_id": unit_id,
                        "paper_id": fig_paper_id,
                        "parent_paper_id": parent_paper_id,
                        "batch": 5,
                        "is_batch0": False,
                        "subject": subject,
                        "year": year,
                        "paper": f"{pcode} Figures (PNG Edge-Alert)",
                        "lang": lang,
                        "doc_kind": "figure_png",
                        "qno": qno or 0,
                        "page": page_primary,
                        "pages": pages,
                        "page_source": parent["page_source"] if parent else "unmapped",
                        "manifest_id": manifest_id,
                        "pdf_path": pdf_rel,
                        "pdf_total_pages": pdf_total,
                        "md_text": md_text,
                        "md_sha256": sha256_text(f"{rel_png}:{png_path.stat().st_size}:{chk['reason']}"),
                        "source": rel_png,
                        "source_file": rel_png,
                        "source_line_start": None,
                        "source_line_end": None,
                        "figure_path": rel_png,
                        "figure_check": chk,
                    }
                )

    return records, {
        "svgs": svg_count,
        "pngs_scanned": png_scanned,
        "pngs_flagged": png_flagged,
    }


def _infer_qno_from_fig_name(
    dir_name: str,
    stem: str,
    fig_ref_to_q: dict[tuple[str, str], int],
) -> int | None:
    if (dir_name, stem.lower()) in fig_ref_to_q:
        return fig_ref_to_q[(dir_name, stem.lower())]
    m = re.search(r"[Qq](\d{1,2})(?!\d)", stem)
    if m:
        return int(m.group(1))
    return None


# ---------------------------------------------------------------------------
# Main Corpus Builder
# ---------------------------------------------------------------------------

def build_corpus(
    *,
    repo_root: Path = REPO_ROOT,
    pdf_root: Path = PDF_ROOT,
    dse_scan_root: Path = DSE_SCAN_ROOT,
    cleaned_qb_dir: Path = CLEANED_QB_DIR,
    include_root_extra_md: bool = True,
    include_batch5_figures: bool = True,
    scan_png_edges: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build full Scope C corpus records and summary metadata."""
    repo_root = Path(repo_root)
    data_js_path = repo_root / "docs" / "data.js"
    if not data_js_path.exists():
        raise FileNotFoundError(f"docs/data.js not found: {data_js_path}")

    resolver = ManifestResolver(pdf_root=pdf_root, dse_scan_root=dse_scan_root)
    md_line_index = _index_repo_md_lines(repo_root)

    # Raw items keyed by (paper_id, qno) to prevent duplicates across data.js & dse_src/
    items_by_key: dict[tuple[str, int], dict[str, Any]] = {}
    paper_meta_map: dict[str, dict[str, str]] = {}
    stats_sources: Counter[str] = Counter()

    # -----------------------------------------------------------------------
    # 1) Scan ALL 2,754 entries from docs/data.js
    # -----------------------------------------------------------------------
    dj_questions = load_data_js(data_js_path)
    for idx, q in enumerate(dj_questions):
        raw_text = (q.get("text") or "").strip()
        raw_html = (q.get("html") or "").strip()
        md_text = raw_text if raw_text else html_to_markdown_text(raw_html)
        if not md_text:
            md_text = str(q.get("title") or "").strip()

        meta = _paper_meta_from_data_js(q, md_text)
        pid = meta["paper_id"]
        qno = int(q["qno"])
        orig_file = str(q.get("file") or "").strip()
        line_span = md_line_index.get(orig_file, {}).get(qno)

        key = (pid, qno)
        # If there's ever a duplicate (paper_id, qno) inside data.js, disambiguate cleanly
        if key in items_by_key:
            pid = f"{pid}_alt"
            meta = dict(meta, paper_id=pid)
            key = (pid, qno)

        paper_meta_map[pid] = meta

        # Check pre-cropped MS PNG in docs/ms/{year}P1[zh]/QNN.png for reference
        precropped_img: str | None = None
        if meta["subject"] == "Core" and meta["pcode"] == "P1" and meta["doc_kind"] == "solution_ms":
            sub_dir = f"{meta['year']}P1zh" if meta["lang"] == "zh" else f"{meta['year']}P1"
            cand_png = repo_root / "docs" / "ms" / sub_dir / f"Q{qno:02d}.png"
            if cand_png.exists():
                precropped_img = cand_png.relative_to(repo_root).as_posix()

        items_by_key[key] = {
            "paper_id": pid,
            "qno": qno,
            "md_text": md_text,
            "source": f"docs/data.js#{orig_file}" if orig_file else "docs/data.js",
            "source_file": orig_file or "docs/data.js",
            "source_line_start": line_span[0] if line_span else None,
            "source_line_end": line_span[1] if line_span else None,
            "data_js_index": idx,
            "precropped_image": precrop_or_none(precropped_img),
            **meta,
        }
        stats_sources["docs/data.js"] += 1

    # -----------------------------------------------------------------------
    # 2) Scan dse_src/ markdown files (add net-new items & enrich line spans)
    # -----------------------------------------------------------------------
    dse_src_dir = repo_root / "dse_src"
    seen_dse_src_hashes: set[str] = set()
    dse_src_added = 0
    dse_src_enriched = 0
    dse_src_skipped: list[str] = []

    if dse_src_dir.is_dir():
        for md_path in sorted(dse_src_dir.rglob("*.md")):
            rel = md_path.relative_to(repo_root).as_posix()
            raw_bytes_hash = sha256_text(md_path.read_text(encoding="utf-8", errors="replace"))
            if raw_bytes_hash in seen_dse_src_hashes:
                dse_src_skipped.append(f"{rel} (duplicate content)")
                continue
            seen_dse_src_hashes.add(raw_bytes_hash)

            # Skip unsplit whole-paper table (2025_P1_解答英文卷.md already split in 2025_MS_split.md)
            if md_path.name == "2025_P1_解答英文卷.md":
                dse_src_skipped.append(f"{rel} (unsplit table; covered by 2025_MS_split.md)")
                continue

            m_yr = re.search(r"(20\d{2}|PP|SP)", md_path.name)
            if not m_yr:
                dse_src_skipped.append(f"{rel} (unrecognized year)")
                continue
            yr = m_yr.group(1)

            if "/m2/" in f"/{rel}":
                subject, pcode, paper_label = "M2", "M2", "Paper 2M"
            else:
                subject, pcode, paper_label = "M1", "M1", "Paper 1M"

            is_ms = ("MS" in md_path.name) or ("解答" in md_path.name)
            doc_kind = "solution_ms" if is_ms else "question"
            lang = "en"
            pid = f"{yr}_{pcode}_{lang}_ms" if is_ms else f"{yr}_{pcode}_{lang}"

            try:
                units = parse_markdown_questions(
                    md_path,
                    paper_id=pid,
                    year=yr,
                    paper=paper_label,
                    lang=lang,
                    doc_kind=doc_kind,
                    repo_root=repo_root,
                )
            except Exception as exc:
                dse_src_skipped.append(f"{rel} (parse skipped: {exc})")
                continue

            meta = {
                "paper_id": pid,
                "subject": subject,
                "year": yr,
                "paper": paper_label,
                "pcode": pcode,
                "lang": lang,
                "doc_kind": doc_kind,
            }
            paper_meta_map.setdefault(pid, meta)

            for u in units:
                key = (pid, u.qno)
                if key in items_by_key:
                    # Already in docs/data.js: enrich line span & dse_src path
                    existing = items_by_key[key]
                    if existing.get("source_line_start") is None:
                        existing["source_line_start"] = u.line_start
                        existing["source_line_end"] = u.line_end
                    existing["dse_src_file"] = rel
                    dse_src_enriched += 1
                else:
                    items_by_key[key] = {
                        "paper_id": pid,
                        "qno": u.qno,
                        "md_text": u.audit_text,
                        "source": rel,
                        "source_file": rel,
                        "source_line_start": u.line_start,
                        "source_line_end": u.line_end,
                        "data_js_index": None,
                        "precropped_image": None,
                        **meta,
                    }
                    dse_src_added += 1
                    stats_sources["dse_src"] += 1

    # -----------------------------------------------------------------------
    # 3) Extra root solution MDs not in docs/data.js (2012_P1_解答, 2012/13_II_解答)
    # -----------------------------------------------------------------------
    if include_root_extra_md:
        for spec in EXTRA_ROOT_SOLUTION_MDS:
            md_path = repo_root / spec["filename"]
            if not md_path.exists():
                continue
            units = parse_markdown_questions(
                md_path,
                paper_id=spec["paper_id"],
                year=spec["year"],
                paper=spec["paper"],
                lang=spec["lang"],
                doc_kind=spec["doc_kind"],
                repo_root=repo_root,
            )
            pid = spec["paper_id"]
            meta = {k: v for k, v in spec.items() if k != "filename"}
            paper_meta_map[pid] = meta
            for u in units:
                key = (pid, u.qno)
                if key in items_by_key:
                    continue
                items_by_key[key] = {
                    "paper_id": pid,
                    "qno": u.qno,
                    "md_text": u.audit_text,
                    "source": spec["filename"],
                    "source_file": spec["filename"],
                    "source_line_start": u.line_start,
                    "source_line_end": u.line_end,
                    "data_js_index": None,
                    "precropped_image": None,
                    **meta,
                }
                stats_sources["root_extra_md"] += 1

    # -----------------------------------------------------------------------
    # 4) Group by paper_id -> Resolve PDF & exact page numbers per paper
    # -----------------------------------------------------------------------
    by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for (_, _), item in sorted(items_by_key.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        by_paper[item["paper_id"]].append(item)

    corpus_records: list[dict[str, Any]] = []
    page_source_counts: Counter[str] = Counter()
    unmapped_papers: list[str] = []

    for pid in sorted(by_paper):
        items = sorted(by_paper[pid], key=lambda x: x["qno"])
        meta = paper_meta_map[pid]

        manifest_id, pdf_rel, pdf_path, pdf_total_pages = resolver.resolve(
            subject=meta["subject"],
            year=meta["year"],
            pcode=meta["pcode"],
            lang=meta["lang"],
            doc_kind=meta["doc_kind"],
        )

        q_items = [(it["qno"], it["md_text"]) for it in items]
        q_to_pages, page_source = resolve_paper_pages(
            paper_id=pid,
            subject=meta["subject"],
            year=meta["year"],
            pcode=meta["pcode"],
            lang=meta["lang"],
            doc_kind=meta["doc_kind"],
            q_items=q_items,
            pdf_path=pdf_path,
            pdf_total_pages=pdf_total_pages,
            resolver=resolver,
            repo_root=repo_root,
            cleaned_qb_dir=cleaned_qb_dir,
            dse_scan_root=dse_scan_root,
        )

        if manifest_id is None:
            unmapped_papers.append(pid)

        batch_num = assign_batch(meta["subject"], meta["year"], meta["doc_kind"])

        for it in items:
            qno = it["qno"]
            pages = q_to_pages.get(qno, [])
            page_primary = pages[0] if pages else None
            effective_page_source = page_source if pages else "unmapped"
            page_source_counts[effective_page_source] += 1

            unit_id = f"{pid}_Q{qno:02d}"
            rec: dict[str, Any] = {
                "unit_id": unit_id,
                "paper_id": pid,
                "qno": qno,
                "page": page_primary,
                "pages": pages,
                "md_text": it["md_text"],
                "source": it["source"],
                "batch": batch_num,
                "is_batch0": pid in _BATCH0_PAPER_IDS,
                "subject": meta["subject"],
                "year": meta["year"],
                "paper": meta["paper"],
                "lang": meta["lang"],
                "doc_kind": meta["doc_kind"],
                "manifest_id": manifest_id,
                "pdf_path": pdf_rel,
                "pdf_total_pages": pdf_total_pages,
                "page_source": effective_page_source,
                "source_file": it["source_file"],
                "source_line_start": it["source_line_start"],
                "source_line_end": it["source_line_end"],
                "md_sha256": sha256_text(it["md_text"]),
            }
            if it.get("precropped_image"):
                rec["precropped_image"] = it["precropped_image"]
            if it.get("data_js_index") is not None:
                rec["data_js_index"] = it["data_js_index"]
            if it.get("dse_src_file"):
                rec["dse_src_file"] = it["dse_src_file"]

            corpus_records.append(rec)

    # -----------------------------------------------------------------------
    # 5) Batch 5: Figures (SVGs + 0-GPU edge-clipped/blank PNGs)
    # -----------------------------------------------------------------------
    fig_stats = {"svgs": 0, "pngs_scanned": 0, "pngs_flagged": 0}
    if include_batch5_figures:
        fig_records, fig_stats = _build_batch5_figure_records(
            repo_root=repo_root,
            existing_records=corpus_records,
            resolver=resolver,
            scan_png_edges=scan_png_edges,
        )
        for fr in fig_records:
            page_source_counts[f"batch5:{fr['page_source']}"] += 1
        corpus_records.extend(fig_records)

    # Sort deterministically: batch -> paper_id -> qno -> unit_id
    corpus_records.sort(key=lambda r: (r["batch"], r["paper_id"], r["qno"], r["unit_id"]))

    # Build summary stats
    batch_counts: dict[int, dict[str, int]] = {}
    for b in (1, 2, 3, 4, 5):
        sub = [r for r in corpus_records if r["batch"] == b]
        batch_counts[b] = {
            "units": len(sub),
            "papers": len({r["paper_id"] for r in sub}),
            "with_pdf": sum(1 for r in sub if r.get("pdf_path")),
            "with_page": sum(1 for r in sub if r.get("page") is not None),
        }

    doc_kind_counts = dict(Counter(r["doc_kind"] for r in corpus_records))
    summary = {
        "total_units": len(corpus_records),
        "total_papers": len({r["paper_id"] for r in corpus_records}),
        "non_figure_units": sum(1 for r in corpus_records if r["batch"] != 5),
        "non_figure_papers": len({r["paper_id"] for r in corpus_records if r["batch"] != 5}),
        "sources": dict(stats_sources),
        "dse_src_added": dse_src_added,
        "dse_src_enriched": dse_src_enriched,
        "dse_src_skipped": dse_src_skipped,
        "doc_kinds": doc_kind_counts,
        "batches": batch_counts,
        "page_sources": dict(sorted(page_source_counts.items())),
        "unmapped_papers": unmapped_papers,
        "batch5_figures": fig_stats,
    }
    return corpus_records, summary


def precrop_or_none(val: str | None) -> str | None:
    return val if val else None


def write_corpus(
    records: Sequence[dict[str, Any]],
    out_path: Path,
    summary: dict[str, Any] | None = None,
) -> tuple[Path, Path | None]:
    """Write corpus.jsonl atomically and optional corpus_summary.json alongside."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    tmp_path = out_path.with_suffix(out_path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8", newline="\n") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    tmp_path.replace(out_path)

    summary_path: Path | None = None
    if summary is not None:
        summary_path = out_path.parent / "corpus_summary.json"
        summary_path.write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return out_path, summary_path


def load_corpus(corpus_path: Path) -> list[dict[str, Any]]:
    """Read all records from corpus.jsonl."""
    corpus_path = Path(corpus_path)
    if not corpus_path.exists():
        raise FileNotFoundError(
            f"corpus.jsonl not found: {corpus_path}\n"
            "Run `python tools/audit/build_corpus.py` first."
        )
    records: list[dict[str, Any]] = []
    with corpus_path.open("r", encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            s = line.strip()
            if not s:
                continue
            obj = json.loads(s)
            if not isinstance(obj, dict):
                raise ValueError(f"{corpus_path}:{lineno}: expected JSON object")
            records.append(obj)
    return records


def main(argv: Sequence[str] | None = None) -> int:
    _ensure_utf8_stdio()
    ap = argparse.ArgumentParser(
        description="Build Scope C corpus.jsonl from docs/data.js + dse_src/ md + manifest.csv."
    )
    ap.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_AUDIT_ROOT / "corpus.jsonl",
        help=f"Output corpus.jsonl path (default: {DEFAULT_AUDIT_ROOT / 'corpus.jsonl'}).",
    )
    ap.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    ap.add_argument("--pdf-root", type=Path, default=PDF_ROOT)
    ap.add_argument("--dse-scan-root", type=Path, default=DSE_SCAN_ROOT)
    ap.add_argument("--cleaned-qb-dir", type=Path, default=CLEANED_QB_DIR)
    ap.add_argument(
        "--no-root-extra-md",
        action="store_true",
        help="Exclude extra root solution MDs (2012_P1_解答, 2012/2013_II_解答) not in docs/data.js.",
    )
    ap.add_argument(
        "--no-figures",
        action="store_true",
        help="Skip Batch 5 figure scan (SVGs + edge-clipping PNGs).",
    )
    ap.add_argument(
        "--no-png-edge-scan",
        action="store_true",
        help="In Batch 5, include SVGs only and skip 0-GPU PNG edge-clipping pixel scan.",
    )
    ap.add_argument("--json", action="store_true", help="Print summary as JSON.")
    args = ap.parse_args(argv)

    records, summary = build_corpus(
        repo_root=args.repo_root,
        pdf_root=args.pdf_root,
        dse_scan_root=args.dse_scan_root,
        cleaned_qb_dir=args.cleaned_qb_dir,
        include_root_extra_md=not args.no_root_extra_md,
        include_batch5_figures=not args.no_figures,
        scan_png_edges=not args.no_png_edge_scan,
    )
    out_path, summary_path = write_corpus(records, args.out, summary)

    if args.json:
        print(json.dumps({"out": str(out_path), "summary_path": str(summary_path), **summary}, ensure_ascii=False, indent=2))
        return 0

    print(f"[build_corpus] Wrote {len(records)} records -> {out_path}")
    if summary_path:
        print(f"[build_corpus] Summary -> {summary_path}")
    print(
        f"  Papers: {summary['non_figure_papers']} Q/MS papers ({summary['non_figure_units']} units) "
        f"+ {summary['batches'][5]['papers']} figure sets ({summary['batches'][5]['units']} figures)"
    )
    print("  Batches (§5.3):")
    for b in (1, 2, 3, 4, 5):
        bs = summary["batches"][b]
        print(
            f"    Batch {b}: {bs['papers']:3d} papers | {bs['units']:4d} units "
            f"| with_pdf={bs['with_pdf']:4d} | with_page={bs['with_page']:4d}"
        )
    print("  Page sources:")
    for src, cnt in summary["page_sources"].items():
        print(f"    {src:26s}: {cnt:4d}")
    if summary["unmapped_papers"]:
        print(f"  Unmapped (no PDF in manifest): {summary['unmapped_papers']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
