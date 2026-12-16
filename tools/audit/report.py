#!/usr/bin/env python3
"""Generate severity-ranked audit reports from checkpoint.jsonl.

Outputs:
- summary.md        : Dashboard by severity & paper + Batch 0 calibration recall check
- issues_ranked.md  : Evidence list sorted P0 -> P1 -> P2 -> P3 (+ execution errors)
- audit_queue.json  : Machine-readable P0/P1 queue for proof_desk / qrev_pager review

Usage:
  python tools/audit/report.py --checkpoint C:/Users/Administrator/dse_scan/audit_l4/batch0/checkpoint.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit.batch0_config import KNOWN_BATCH0_DEFECTS
from tools.audit.checkpoint import latest_by_unit_id, load_checkpoint

PROOF_DESK_CHOICES: list[list[str]] = [
    ["A", "無問題（模型誤報 FP）"],
    ["B", "文字／公式／選項確有錯（必改）"],
    ["C", "圖有問題／切邊"],
    ["D", "漏／多餘內容"],
    ["E", "唔確定待查"],
]

SEVERITY_ORDER = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "ERROR": 4, "NONE": 5}
SEVERITY_TITLES = {
    "P0": "P0 — Critical（必看必修：數字／符號／指數／選項實質錯）",
    "P1": "P1 — High（高機率實質錯：公式結構／漏字／多餘黏貼）",
    "P2": "P2 — Medium（格式與其他問題）",
    "P3": "P3 — Low / Uncertain（低信心或需人工覆核）",
    "ERROR": "Execution Errors（API／解析失敗或達重試上限）",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _effective_severity(rec: dict[str, Any]) -> str:
    if rec.get("status") != "done":
        return "ERROR"
    sev = str(rec.get("severity") or "NONE").upper()
    if sev not in SEVERITY_ORDER:
        return "P3"
    return sev


def _sort_key(rec: dict[str, Any]) -> tuple[int, float, str, int]:
    sev = _effective_severity(rec)
    conf = float(rec.get("confidence") or 0.0)
    return (
        SEVERITY_ORDER.get(sev, 9),
        -conf,
        str(rec.get("paper_id") or ""),
        int(rec.get("qno") or 0),
    )


def _inline_code(text: str) -> str:
    s = (text or "").replace("\r\n", "\n").replace("\n", " ↵ ").strip()
    if not s:
        return "*(empty)*"
    if "`" in s:
        return f"`` {s} ``"
    return f"`{s}`"


def build_report_data(
    records: list[dict[str, Any]],
    *,
    checkpoint_warnings: list[str] | None = None,
) -> dict[str, Any]:
    """Aggregate deduplicated latest records per unit_id into report structures."""
    latest_map = latest_by_unit_id(records)
    items = sorted(latest_map.values(), key=_sort_key)

    sev_counts: Counter[str] = Counter()
    verdict_counts: Counter[str] = Counter()
    paper_stats: dict[str, Counter[str]] = defaultdict(Counter)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    total_tokens_in = 0
    total_tokens_out = 0
    total_auto_filtered = 0
    latencies: list[float] = []

    for rec in items:
        sev = _effective_severity(rec)
        verdict = str(rec.get("verdict") or ("error" if rec.get("status") != "done" else "unknown"))
        pid = str(rec.get("paper_id") or "unknown")

        sev_counts[sev] += 1
        verdict_counts[verdict] += 1
        paper_stats[pid]["total"] += 1
        paper_stats[pid][sev] += 1
        paper_stats[pid][f"v_{verdict}"] += 1

        if sev != "NONE":
            grouped[sev].append(rec)

        if isinstance(rec.get("tokens_in"), (int, float)):
            total_tokens_in += int(rec["tokens_in"])
        if isinstance(rec.get("tokens_out"), (int, float)):
            total_tokens_out += int(rec["tokens_out"])
        if isinstance(rec.get("auto_filtered_count"), int):
            total_auto_filtered += rec["auto_filtered_count"]
        if rec.get("status") == "done" and isinstance(rec.get("latency_sec"), (int, float)):
            latencies.append(float(rec["latency_sec"]))

    # Known Batch 0 calibration check (only if matching unit_ids appear in records)
    calibration_rows: list[dict[str, Any]] = []
    for uid, desc in KNOWN_BATCH0_DEFECTS.items():
        rec = latest_map.get(uid)
        if rec is None:
            continue
        caught = rec.get("status") == "done" and rec.get("verdict") == "flag"
        calibration_rows.append(
            {
                "unit_id": uid,
                "expected_defect": desc,
                "status": rec.get("status"),
                "verdict": rec.get("verdict"),
                "severity": _effective_severity(rec),
                "confidence": rec.get("confidence"),
                "caught": caught,
            }
        )

    queue_items = [
        {
            "unit_id": rec.get("unit_id"),
            "paper_id": rec.get("paper_id"),
            "qno": rec.get("qno"),
            "doc_kind": rec.get("doc_kind"),
            "severity": _effective_severity(rec),
            "verdict": rec.get("verdict"),
            "confidence": rec.get("confidence"),
            "source_file": rec.get("source_file"),
            "source_line_start": rec.get("source_line_start"),
            "source_line_end": rec.get("source_line_end"),
            "pdf_pages": rec.get("pdf_pages", []),
            "images_used": rec.get("images_used", []),
            "issues": rec.get("issues", []),
            "model": rec.get("model"),
            "prompt_ver": rec.get("prompt_ver"),
        }
        for rec in items
        if _effective_severity(rec) in ("P0", "P1")
    ]

    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0

    return {
        "generated_at": _now_iso(),
        "total_units": len(items),
        "raw_records": len(records),
        "checkpoint_warnings": list(checkpoint_warnings or []),
        "severity_counts": dict(sev_counts),
        "verdict_counts": dict(verdict_counts),
        "paper_stats": {k: dict(v) for k, v in sorted(paper_stats.items())},
        "grouped": dict(grouped),
        "calibration_rows": calibration_rows,
        "queue_items": queue_items,
        "stats": {
            "total_tokens_in": total_tokens_in,
            "total_tokens_out": total_tokens_out,
            "total_auto_filtered": total_auto_filtered,
            "avg_latency_sec": avg_latency,
        },
    }


def render_summary_md(report: dict[str, Any], checkpoint_path: Path) -> str:
    sc = report["severity_counts"]
    vc = report["verdict_counts"]
    st = report["stats"]
    total = report["total_units"]
    flagged_total = sc.get("P0", 0) + sc.get("P1", 0) + sc.get("P2", 0) + sc.get("P3", 0)

    lines = [
        "# L4 Stage 1 Audit Summary",
        "",
        f"- **Generated at**: {report['generated_at']}",
        f"- **Checkpoint**: `{checkpoint_path}` ({report['raw_records']} raw lines -> {total} unique units)",
        f"- **Verdicts**: pass `{vc.get('pass', 0)}` | flag `{vc.get('flag', 0)}` | uncertain `{vc.get('uncertain', 0)}` | error `{sc.get('ERROR', 0)}`",
        f"- **Flagged / Reviewable (P0–P3)**: `{flagged_total}` (Priority queue P0+P1: `{len(report['queue_items'])}`)",
        f"- **Cosmetic auto-filtered issues**: `{st['total_auto_filtered']}`",
        f"- **Avg latency**: `{st['avg_latency_sec']}s` | **Total tokens**: in `{st['total_tokens_in']}` / out `{st['total_tokens_out']}`",
        "",
        "## Severity Breakdown",
        "",
        "| Severity | Count | Meaning |",
        "|---|---:|---|",
        f"| **P0** | {sc.get('P0', 0)} | Critical: number / sign / symbol / exponent / option mismatch (conf >= 0.75) |",
        f"| **P1** | {sc.get('P1', 0)} | High: math structure error or missing / extra text leak (conf >= 0.75) |",
        f"| **P2** | {sc.get('P2', 0)} | Medium: format or other discrepancy (conf >= 0.75) |",
        f"| **P3** | {sc.get('P3', 0)} | Low / Uncertain: conf < 0.75, uncertain verdict, or missing quote diff |",
        f"| **ERROR** | {sc.get('ERROR', 0)} | API / parse error or manual_fallback |",
        f"| **NONE (pass)** | {sc.get('NONE', 0)} | Passed transcription audit |",
        "",
        "## Breakdown by Paper",
        "",
        "| Paper | Audited | Pass | P0 | P1 | P2 | P3 | Error |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for pid, ps in report["paper_stats"].items():
        lines.append(
            f"| `{pid}` | {ps.get('total', 0)} | {ps.get('NONE', 0)} | "
            f"{ps.get('P0', 0)} | {ps.get('P1', 0)} | {ps.get('P2', 0)} | "
            f"{ps.get('P3', 0)} | {ps.get('ERROR', 0)} |"
        )

    cal = report["calibration_rows"]
    if cal:
        caught_n = sum(1 for row in cal if row["caught"])
        recall_pct = round(100.0 * caught_n / len(cal), 1)
        lines += [
            "",
            f"## Batch 0 Known-Defect Recall Check ({caught_n}/{len(cal)} = {recall_pct}%)",
            "",
            "| Unit | Known Defect | Verdict | Severity | Conf | Caught? |",
            "|---|---|---|---|---:|---|",
        ]
        for row in cal:
            mark = "YES" if row["caught"] else "NO"
            lines.append(
                f"| `{row['unit_id']}` | {row['expected_defect']} | "
                f"`{row['verdict']}` | `{row['severity']}` | {row['confidence']} | **{mark}** |"
            )

    if report["checkpoint_warnings"]:
        lines += ["", "## Checkpoint Warnings", ""]
        for w in report["checkpoint_warnings"]:
            lines.append(f"- {w}")

    lines.append("")
    return "\n".join(lines)


def render_issues_ranked_md(report: dict[str, Any]) -> str:
    lines = [
        "# L4 Stage 1 Ranked Issues Report",
        "",
        f"> Generated at {report['generated_at']} | Total unique units: {report['total_units']}",
        "> Reminder: Models ONLY discover and cite evidence. Do NOT auto-edit `.md` files; verify manually in `proof_desk`.",
        "",
    ]

    any_issue = False
    for sev in ("P0", "P1", "P2", "P3", "ERROR"):
        bucket = report["grouped"].get(sev, [])
        lines.append(f"## {SEVERITY_TITLES[sev]} ({len(bucket)})")
        lines.append("")
        if not bucket:
            lines.append("_None._")
            lines.append("")
            continue

        any_issue = True
        for rec in bucket:
            uid = rec.get("unit_id", "unknown")
            src = rec.get("source_file", "")
            l1 = rec.get("source_line_start", "?")
            l2 = rec.get("source_line_end", "?")
            pages = ", ".join(str(p) for p in rec.get("pdf_pages", [])) or "?"
            imgs = ", ".join(f"`{p}`" for p in rec.get("images_used", [])) or "n/a"
            conf = rec.get("confidence", 0.0)
            verdict = rec.get("verdict")

            lines.append(f"### `{uid}` — `{sev}` (verdict: `{verdict}`, conf: `{conf}`)")
            lines.append(f"- **Source**: `{src}` (L{l1}–L{l2}) | **PDF page(s)**: {pages}")
            lines.append(f"- **Image(s)**: {imgs}")

            if rec.get("status") != "done":
                lines.append(f"- **Status**: `{rec.get('status')}` (attempt {rec.get('attempt', '?')})")
                lines.append(f"- **Error**: {_inline_code(str(rec.get('error') or 'unknown error'))}")
            else:
                issues = rec.get("issues") or []
                if not issues:
                    lines.append("- _(No individual issue quotes returned; flagged/uncertain overall.)_")
                for idx, iss in enumerate(issues, 1):
                    cat = iss.get("category", "unknown")
                    loc = iss.get("location", "unspecified")
                    lines.append(f"- **Issue {idx}** (`{cat}` @ `{loc}`):")
                    lines.append(f"  - Original PDF: {_inline_code(iss.get('pdf_quote', ''))}")
                    lines.append(f"  - Candidate MD: {_inline_code(iss.get('md_quote', ''))}")
                    if iss.get("explanation"):
                        lines.append(f"  - Note: {iss['explanation']}")
            lines.append("")

    if not any_issue:
        lines.append("_All audited units passed with zero flagged issues._")
        lines.append("")

    return "\n".join(lines)


def _infer_desk_route_and_kind(rec: dict[str, Any]) -> tuple[str, str]:
    """Map an audit record to (proof_desk kind, desk_route) per L4 plan §4.4."""
    doc_kind = str(rec.get("doc_kind") or "question")
    if doc_kind in ("figure_svg", "figure_png"):
        return ("fig", "proof_desk_server")
    if doc_kind in ("solution_ms", "solution_p2"):
        return ("ms", "ms_desk")
    return ("text", "qrev_pager")


def _infer_suggested_choice(rec: dict[str, Any], kind: str) -> str:
    """Suggest initial A-E tap label for human review based on detected categories."""
    if kind == "fig":
        return "C"
    verdict = str(rec.get("verdict") or "")
    if verdict == "uncertain" or rec.get("status") != "done":
        return "E"
    cats = {str(iss.get("category") or "") for iss in (rec.get("issues") or [])}
    if cats & {"number_mismatch", "sign_or_op_mismatch", "symbol_or_exp_mismatch", "option_mismatch", "math_structure_error"}:
        return "B"
    if "missing_or_extra_text" in cats:
        return "D"
    return "E"


def _make_ytok(rec: dict[str, Any]) -> str:
    """Build proof_desk_server-compatible year/lang token (e.g. '2025_zh', '2018')."""
    year = str(rec.get("year") or "").strip()
    lang = str(rec.get("lang") or "").strip().lower()
    pid = str(rec.get("paper_id") or "")
    if not year:
        parts = pid.split("_")
        year = parts[0] if parts else pid
    if lang == "zh" or "_zh" in pid:
        return f"{year}_zh"
    return year


def build_proof_desk_card(rec: dict[str, Any]) -> dict[str, Any]:
    """Convert an audit checkpoint record into a proof_desk / qrev_pager / ms_desk card."""
    kind, desk_route = _infer_desk_route_and_kind(rec)
    sev = _effective_severity(rec)
    pid = str(rec.get("paper_id") or "unknown")
    qno = int(rec.get("qno") or 0)
    pages = list(rec.get("pdf_pages") or [])
    page_primary = pages[0] if pages else 0
    ytok = _make_ytok(rec)

    prefix = {"fig": "f", "ms": "m", "text": "t"}[kind]
    local_id = f"{prefix}{qno:02d}"
    card_id = f"{pid}:{local_id}"

    lang_lbl = "中文" if str(rec.get("lang") or "").lower() == "zh" else "英文"
    paper_lbl = str(rec.get("paper") or pid)
    title = f"{pid} ({paper_lbl} {lang_lbl}) Q{qno} [{sev}]"

    figure_rel = rec.get("figure_path") or (rec.get("source_file") if kind == "fig" else None)

    return {
        "id": card_id,
        "local_id": local_id,
        "unit_id": rec.get("unit_id"),
        "paper_id": pid,
        "parent_paper_id": rec.get("parent_paper_id") or pid,
        "batch": rec.get("batch"),
        "kind": kind,
        "desk_route": desk_route,
        "qno": qno,
        "page": page_primary,
        "pages": pages,
        "title": title,
        "severity": sev,
        "verdict": rec.get("verdict"),
        "confidence": rec.get("confidence", 0.0),
        "src": rec.get("md_text") or "",
        "options": [],
        "figure": figure_rel,
        "rect_key": None,
        "ytok": ytok,
        "source": rec.get("source") or rec.get("source_file"),
        "source_file": rec.get("source_file"),
        "source_line_start": rec.get("source_line_start"),
        "source_line_end": rec.get("source_line_end"),
        "pdf_id": rec.get("pdf_id"),
        "pdf_path": rec.get("pdf_path"),
        "images_used": list(rec.get("images_used") or []),
        "precropped_image": rec.get("precropped_image"),
        "issues": list(rec.get("issues") or []),
        "suggested_choice": _infer_suggested_choice(rec, kind),
        "choices": PROOF_DESK_CHOICES,
        "model": rec.get("model"),
        "prompt_ver": rec.get("prompt_ver"),
    }


def build_proof_desk_payload(
    report: dict[str, Any],
    *,
    include_severities: tuple[str, ...] = ("P0", "P1"),
    source_label: str = "",
) -> dict[str, Any]:
    """Assemble unified proof_desk-consumable JSON payload."""
    sev_set = set(include_severities)
    cards: list[dict[str, Any]] = []
    for sev in ("P0", "P1", "P2", "P3", "ERROR"):
        if sev not in sev_set:
            continue
        for rec in report["grouped"].get(sev, []):
            cards.append(build_proof_desk_card(rec))

    by_route: dict[str, list[dict[str, Any]]] = {
        "qrev_pager": [],
        "ms_desk": [],
        "proof_desk_server": [],
    }
    by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    review_all_compat: dict[str, dict[str, Any]] = {}

    for card in cards:
        by_route.setdefault(card["desk_route"], []).append(card)
        by_paper[card["paper_id"]].append(card)
        review_all_compat[card["id"]] = {
            "severity": card["severity"],
            "suggested_choice": card["suggested_choice"],
            "qno": card["qno"],
            "page": card["page"],
            "issue_count": len(card["issues"]),
            "summary": (card["issues"][0].get("explanation", "") if card["issues"] else ""),
        }

    return {
        "schema": "dse_audit_proof_desk_v1",
        "generated_at": report["generated_at"],
        "source": source_label,
        "total_units_audited": report["total_units"],
        "card_count": len(cards),
        "severity_counts": report["severity_counts"],
        "route_counts": {k: len(v) for k, v in by_route.items()},
        "choices": PROOF_DESK_CHOICES,
        "cards": cards,
        "by_route": by_route,
        "by_paper": dict(sorted(by_paper.items())),
        "review_all_compat": review_all_compat,
    }


def generate_reports(
    checkpoint_path: Path,
    out_dir: Path,
) -> dict[str, Path]:
    """Read checkpoint.jsonl and write summary.md, issues_ranked.md, audit_queue.json, proof_desk_cards.json."""
    checkpoint_path = Path(checkpoint_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records, warnings = load_checkpoint(checkpoint_path)
    return write_report_bundle(
        records,
        out_dir=out_dir,
        source_label=str(checkpoint_path),
        checkpoint_warnings=warnings,
    )


def write_report_bundle(
    records: list[dict[str, Any]],
    *,
    out_dir: Path,
    source_label: str,
    checkpoint_warnings: list[str] | None = None,
    batch_progress: dict[int, dict[str, int]] | None = None,
) -> dict[str, Path]:
    """Write summary.md, issues_ranked.md, audit_queue.json, and proof_desk_cards.json."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    report = build_report_data(records, checkpoint_warnings=checkpoint_warnings)

    summary_path = out_dir / "summary.md"
    ranked_path = out_dir / "issues_ranked.md"
    queue_path = out_dir / "audit_queue.json"
    desk_path = out_dir / "proof_desk_cards.json"

    summary_md = render_summary_md(report, Path(source_label))
    if batch_progress:
        extra = ["", "## Progress by Batch (§5.3)", "", "| Batch | Corpus Units | Audited | Pass | P0 | P1 | P2 | P3 | Error |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for b in sorted(batch_progress):
            bp = batch_progress[b]
            extra.append(
                f"| Batch {b} | {bp.get('corpus_units', 0)} | {bp.get('audited', 0)} | "
                f"{bp.get('NONE', 0)} | {bp.get('P0', 0)} | {bp.get('P1', 0)} | "
                f"{bp.get('P2', 0)} | {bp.get('P3', 0)} | {bp.get('ERROR', 0)} |"
            )
        extra.append("")
        summary_md = summary_md.rstrip() + "\n" + "\n".join(extra)

    summary_path.write_text(summary_md, encoding="utf-8")
    ranked_path.write_text(render_issues_ranked_md(report), encoding="utf-8")
    queue_path.write_text(
        json.dumps(
            {
                "generated_at": report["generated_at"],
                "checkpoint": source_label,
                "total_units": report["total_units"],
                "priority_count": len(report["queue_items"]),
                "severity_counts": report["severity_counts"],
                "items": report["queue_items"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    desk_payload = build_proof_desk_payload(report, source_label=source_label)
    desk_path.write_text(
        json.dumps(desk_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return {
        "summary": summary_path,
        "issues_ranked": ranked_path,
        "audit_queue": queue_path,
        "proof_desk_cards": desk_path,
    }


def generate_corpus_reports(
    work_dir: Path,
    *,
    corpus_records: Sequence[dict[str, Any]] | None = None,
    paper_ids: Sequence[str] | None = None,
) -> dict[str, Path]:
    """Generate per-paper reports under papers/<id>/reports/ and aggregated proof_desk reports under reports/."""
    work_dir = Path(work_dir)
    papers_root = work_dir / "papers"
    reports_root = work_dir / "reports"
    reports_root.mkdir(parents=True, exist_ok=True)

    # Optional corpus lookup for batch numbers & total corpus counts
    unit_to_batch: dict[str, int] = {}
    corpus_batch_totals: Counter[int] = Counter()
    if corpus_records:
        for cr in corpus_records:
            b = int(cr.get("batch") or 0)
            if b:
                unit_to_batch[str(cr["unit_id"])] = b
                corpus_batch_totals[b] += 1

    all_records: list[dict[str, Any]] = []
    all_warnings: list[str] = []
    by_batch: dict[int, list[dict[str, Any]]] = defaultdict(list)
    per_paper_index: list[dict[str, Any]] = []

    target_set = set(paper_ids) if paper_ids else None
    if papers_root.is_dir():
        for pdir in sorted(papers_root.iterdir()):
            if not pdir.is_dir():
                continue
            pid = pdir.name
            cp = pdir / "checkpoint.jsonl"
            if not cp.exists():
                continue
            recs, warns = load_checkpoint(cp)
            if not recs and not warns:
                continue

            # Backfill batch number from corpus if missing on legacy records
            for r in recs:
                if r.get("batch") is None and str(r.get("unit_id")) in unit_to_batch:
                    r["batch"] = unit_to_batch[str(r["unit_id"])]

            # Write per-paper report (if no paper filter or paper is in filter)
            if target_set is None or pid in target_set:
                p_out = write_report_bundle(
                    recs,
                    out_dir=pdir / "reports",
                    source_label=str(cp),
                    checkpoint_warnings=warns,
                )
            else:
                p_out = {
                    "summary": pdir / "reports" / "summary.md",
                    "issues_ranked": pdir / "reports" / "issues_ranked.md",
                    "audit_queue": pdir / "reports" / "audit_queue.json",
                    "proof_desk_cards": pdir / "reports" / "proof_desk_cards.json",
                }

            all_records.extend(recs)
            all_warnings.extend(f"{pid}: {w}" for w in warns)

            p_latest = latest_by_unit_id(recs)
            p_sev: Counter[str] = Counter(_effective_severity(r) for r in p_latest.values())
            paper_batch = next((int(r["batch"]) for r in p_latest.values() if r.get("batch")), None)
            if paper_batch is not None:
                by_batch[paper_batch].extend(recs)

            per_paper_index.append(
                {
                    "paper_id": pid,
                    "batch": paper_batch,
                    "audited": len(p_latest),
                    "pass": p_sev.get("NONE", 0),
                    "P0": p_sev.get("P0", 0),
                    "P1": p_sev.get("P1", 0),
                    "P2": p_sev.get("P2", 0),
                    "P3": p_sev.get("P3", 0),
                    "ERROR": p_sev.get("ERROR", 0),
                    "reports": {k: str(v) for k, v in p_out.items()},
                }
            )

    # Per-batch aggregated reports (reports/batch<N>/)
    for b_num, b_recs in sorted(by_batch.items()):
        write_report_bundle(
            b_recs,
            out_dir=reports_root / f"batch{b_num}",
            source_label=f"{work_dir} (Batch {b_num})",
        )

    # Compute batch progress table
    batch_progress: dict[int, dict[str, int]] = {}
    all_latest = latest_by_unit_id(all_records)
    for b_num in sorted(set(corpus_batch_totals.keys()) | set(by_batch.keys())):
        b_items = [r for r in all_latest.values() if r.get("batch") == b_num]
        sc = Counter(_effective_severity(r) for r in b_items)
        batch_progress[b_num] = {
            "corpus_units": corpus_batch_totals.get(b_num, 0),
            "audited": len(b_items),
            "NONE": sc.get("NONE", 0),
            "P0": sc.get("P0", 0),
            "P1": sc.get("P1", 0),
            "P2": sc.get("P2", 0),
            "P3": sc.get("P3", 0),
            "ERROR": sc.get("ERROR", 0),
        }

    # Global aggregated report bundle
    global_out = write_report_bundle(
        all_records,
        out_dir=reports_root,
        source_label=str(papers_root),
        checkpoint_warnings=all_warnings,
        batch_progress=batch_progress or None,
    )

    # Unified proof_desk_queue.json alias at reports/proof_desk_queue.json
    proof_desk_queue_path = reports_root / "proof_desk_queue.json"
    proof_desk_queue_path.write_text(
        global_out["proof_desk_cards"].read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    # Per-paper index JSON
    index_path = reports_root / "per_paper_index.json"
    index_path.write_text(
        json.dumps(
            {
                "generated_at": _now_iso(),
                "work_dir": str(work_dir),
                "paper_count": len(per_paper_index),
                "papers": per_paper_index,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    global_out["proof_desk_queue"] = proof_desk_queue_path
    global_out["per_paper_index"] = index_path
    return global_out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Generate severity-ranked audit & proof_desk reports."
    )
    grp = ap.add_mutually_exclusive_group(required=True)
    grp.add_argument(
        "--checkpoint",
        type=Path,
        help="Path to a single checkpoint.jsonl (Batch 0 / single-paper mode).",
    )
    grp.add_argument(
        "--work-dir",
        type=Path,
        help="Scope C root audit dir containing papers/<paper_id>/checkpoint.jsonl.",
    )
    ap.add_argument(
        "--corpus",
        type=Path,
        default=None,
        help="Optional corpus.jsonl path for Batch 1-5 progress totals in --work-dir mode.",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory for --checkpoint mode (default: <checkpoint_dir>/reports).",
    )
    args = ap.parse_args(argv)

    if args.checkpoint is not None:
        out_dir = args.out_dir or (args.checkpoint.parent / "reports")
        outputs = generate_reports(args.checkpoint, out_dir)
    else:
        corpus_recs = None
        corpus_path = args.corpus or (args.work_dir / "corpus.jsonl")
        if corpus_path.exists():
            from tools.audit.build_corpus import load_corpus

            corpus_recs = load_corpus(corpus_path)
        outputs = generate_corpus_reports(args.work_dir, corpus_records=corpus_recs)

    for name, path in outputs.items():
        print(f"Wrote {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
