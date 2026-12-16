#!/usr/bin/env python3
"""Parse HKDSE Mathematics Markdown files into per-question QuestionUnit objects.

Supports all major formats used in the question bank:
- Paper 2 MC:          `**1.** ...` .. `**45.** ...`
- Paper 1 English:     `## Question 1` .. `## Question 19`
- Model Answer / MS:   `## Q1 ...` .. `## Q19 ...`
- Paper 1 Chinese:     `## 第1題` .. `## 第19題`
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from tools.audit import REPO_ROOT

_RE_P2_Q = re.compile(r"^\*\*(\d{1,2})\.\*\*\s*")
_RE_P1_EN_Q = re.compile(r"^##\s+Question\s+(\d{1,2})\b")
_RE_MS_Q = re.compile(r"^##\s+Q(\d{1,2})(?:\b|[\s\u3000])")
_RE_P1_ZH_Q = re.compile(r"^##\s+第\s*(\d{1,2})\s*題\b")
_RE_SECTION_H2 = re.compile(r"^##\s+")
_RE_FOOTER = re.compile(
    r"^\*(?:End of paper|試卷完)\.\*$|^>\s*Built by DSE Visual Tutor:",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class QuestionUnit:
    unit_id: str
    paper_id: str
    year: str
    paper: str
    lang: str
    doc_kind: str  # "question" | "solution_ms"
    qno: int
    source_file: str
    line_start: int  # 1-based inclusive
    line_end: int  # 1-based inclusive
    raw_md: str
    audit_text: str
    md_sha256: str


def sha256_text(text: str) -> str:
    """Compute stable SHA-256 over LF-normalized UTF-8 text."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _detect_style(lines: list[str]) -> str:
    """Detect question heading format of a Markdown file."""
    counts = {
        "p2_bold": sum(1 for ln in lines if _RE_P2_Q.match(ln)),
        "p1_en": sum(1 for ln in lines if _RE_P1_EN_Q.match(ln)),
        "ms_q": sum(1 for ln in lines if _RE_MS_Q.match(ln)),
        "p1_zh": sum(1 for ln in lines if _RE_P1_ZH_Q.match(ln)),
    }
    best_style, best_count = max(counts.items(), key=lambda kv: kv[1])
    if best_count == 0:
        raise ValueError("Could not detect any question headings in Markdown file.")
    return best_style


def _clean_audit_text(raw_block: str, style: str) -> str:
    """Strip repo-only metadata/footers while preserving all exam content verbatim."""
    lines = raw_block.replace("\r\n", "\n").replace("\r", "\n").splitlines()

    # For P1 EN/ZH files that wrap each item with `【建議標籤】 ... 【題目內容】`,
    # keep only content after `【題目內容】` so VLM does not flag repo tags.
    if style in ("p1_en", "p1_zh"):
        content_idx = None
        for idx, ln in enumerate(lines):
            if ln.strip() == "【題目內容】":
                content_idx = idx + 1
                break
        if content_idx is not None:
            lines = lines[content_idx:]

    # Trim trailing horizontal rules (`---`) and repo footer lines.
    while lines:
        tail = lines[-1].strip()
        if tail == "" or tail == "---" or _RE_FOOTER.match(tail):
            lines.pop()
        else:
            break

    # Trim leading blank lines.
    while lines and lines[0].strip() == "":
        lines.pop(0)

    return "\n".join(lines).strip()


def parse_markdown_questions(
    md_path: Path,
    *,
    paper_id: str,
    year: str,
    paper: str,
    lang: str,
    doc_kind: str = "question",
    repo_root: Path = REPO_ROOT,
) -> list[QuestionUnit]:
    """Parse a DSE Markdown file into ordered QuestionUnit objects."""
    md_path = Path(md_path)
    if not md_path.exists():
        raise FileNotFoundError(f"Markdown file not found: {md_path}")

    text = md_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    style = _detect_style(lines)

    pattern_map = {
        "p2_bold": _RE_P2_Q,
        "p1_en": _RE_P1_EN_Q,
        "ms_q": _RE_MS_Q,
        "p1_zh": _RE_P1_ZH_Q,
    }
    q_pat = pattern_map[style]

    # Locate start indices of each question.
    starts: list[tuple[int, int]] = []  # (0-based line idx, qno)
    for idx, ln in enumerate(lines):
        m = q_pat.match(ln)
        if m:
            starts.append((idx, int(m.group(1))))

    if not starts:
        raise ValueError(f"No questions found in {md_path}")

    try:
        rel_source = md_path.resolve().relative_to(repo_root.resolve()).as_posix()
    except ValueError:
        rel_source = md_path.name

    units: list[QuestionUnit] = []
    for pos, (start_idx, qno) in enumerate(starts):
        next_start = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
        end_idx = next_start  # exclusive 0-based

        # For P2 bold style, stop before any `## Paper 2 乙部` section header.
        if style == "p2_bold":
            for j in range(start_idx + 1, end_idx):
                if _RE_SECTION_H2.match(lines[j]):
                    end_idx = j
                    break

        # Trim trailing blank lines / separator rules / footer lines for clean line_end.
        trim_end = end_idx
        while trim_end > start_idx + 1:
            t = lines[trim_end - 1].strip()
            if t == "" or t == "---" or _RE_FOOTER.match(t):
                trim_end -= 1
            else:
                break

        raw_block = "\n".join(lines[start_idx:trim_end])
        audit_text = _clean_audit_text(raw_block, style)
        unit_id = f"{paper_id}_Q{qno:02d}"

        units.append(
            QuestionUnit(
                unit_id=unit_id,
                paper_id=paper_id,
                year=year,
                paper=paper,
                lang=lang,
                doc_kind=doc_kind,
                qno=qno,
                source_file=rel_source,
                line_start=start_idx + 1,
                line_end=trim_end,
                raw_md=raw_block,
                audit_text=audit_text,
                md_sha256=sha256_text(audit_text),
            )
        )

    return units
