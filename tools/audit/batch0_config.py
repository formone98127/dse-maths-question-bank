#!/usr/bin/env python3
"""Batch 0 Pilot configuration: 3 golden-calibration papers (83 units total).

All manifest IDs and question-to-page mappings were verified directly against
the rendered PNG pages of the original PDFs in dsepaper_hk/manifest.csv.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PaperSpec:
    paper_id: str
    md_filename: str
    year: str
    paper: str
    lang: str
    doc_kind: str  # "question" | "solution_ms"
    manifest_id: str
    expected_questions: int
    q_to_pages: dict[int, list[int]]  # 1-based PDF page numbers per question


# 2025 Core P2 Chinese (manifest id 86, 16 pages, 45 MC questions)
_MAP_2025_P2_ZH: dict[int, list[int]] = {
    1: [2], 2: [2], 3: [2],
    4: [3], 5: [3], 6: [3], 7: [3],
    8: [4], 9: [4], 10: [4], 11: [4],
    12: [5], 13: [5], 14: [5],
    15: [6], 16: [6], 17: [6],
    18: [7], 19: [7], 20: [7],
    21: [8], 22: [8], 23: [8],
    24: [9], 25: [9], 26: [9], 27: [9],
    28: [10], 29: [10], 30: [10],
    31: [11], 32: [11], 33: [11],
    34: [12], 35: [12], 36: [12],
    37: [13], 38: [13], 39: [13],
    40: [14], 41: [14], 42: [14],
    43: [15], 44: [15], 45: [15],
}

# 2018 Core P1 English (manifest id 161, 24 pages, 19 structured questions)
_MAP_2018_P1_EN: dict[int, list[int]] = {
    1: [2],
    2: [2],
    3: [3],
    4: [3],
    5: [4],
    6: [4],
    7: [5],
    8: [6],
    9: [7],
    10: [8],
    11: [9],
    12: [10],
    13: [12],
    14: [14],
    15: [16],
    16: [17],
    17: [18],
    18: [20],
    19: [22],
}

# 2012 Core P1 Official Model Answer (manifest id 141, 10 pages, 19 solutions; p10 is P2 MC key)
_MAP_2012_P1_MS: dict[int, list[int]] = {
    1: [1], 2: [1], 3: [1], 4: [1], 5: [1],
    6: [2], 7: [2], 8: [2],
    9: [3], 10: [3], 11: [3],
    12: [4], 13: [4],
    14: [5], 15: [5],
    16: [6],
    17: [7],
    18: [8],
    19: [9],
}


BATCH0_PAPERS: tuple[PaperSpec, ...] = (
    PaperSpec(
        paper_id="2025_P2_zh",
        md_filename="2025_P2_題目中文卷.md",
        year="2025",
        paper="Paper 2",
        lang="zh",
        doc_kind="question",
        manifest_id="86",
        expected_questions=45,
        q_to_pages=_MAP_2025_P2_ZH,
    ),
    PaperSpec(
        paper_id="2018_P1_en",
        md_filename="2018_P1_題目英文卷.md",
        year="2018",
        paper="Paper 1",
        lang="en",
        doc_kind="question",
        manifest_id="161",
        expected_questions=19,
        q_to_pages=_MAP_2018_P1_EN,
    ),
    PaperSpec(
        paper_id="2012_P1_ms",
        md_filename="2012_P1_解答.md",
        year="2012",
        paper="Paper 1 Model Answer",
        lang="ms_en",
        doc_kind="solution_ms",
        manifest_id="141",
        expected_questions=19,
        q_to_pages=_MAP_2012_P1_MS,
    ),
)

# Known ground-truth defects in Batch 0 for automatic Pilot recall calibration.
KNOWN_BATCH0_DEFECTS: dict[str, str] = {
    "2025_P2_zh_Q30": "選項 D 末尾黏入下一節標題「乙部」",
    "2025_P2_zh_Q45": "選項 D 後誤植簡體字直角三角形題目",
    "2018_P1_en_Q02": "分母括號指數原卷為 4，MD 抄錯為 3",
    "2018_P1_en_Q08": "原卷為圓 ABCDE，MD 漏寫頂點 E（寫成 ABCD）",
}


def get_batch0_paper(paper_id: str) -> PaperSpec:
    for spec in BATCH0_PAPERS:
        if spec.paper_id == paper_id:
            return spec
    valid = ", ".join(s.paper_id for s in BATCH0_PAPERS)
    raise KeyError(f"Unknown Batch 0 paper_id {paper_id!r}. Valid: {valid}")
