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


def generate_reports(
    checkpoint_path: Path,
    out_dir: Path,
) -> dict[str, Path]:
    """Read checkpoint.jsonl and write summary.md, issues_ranked.md, audit_queue.json."""
    checkpoint_path = Path(checkpoint_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records, warnings = load_checkpoint(checkpoint_path)
    report = build_report_data(records, checkpoint_warnings=warnings)

    summary_path = out_dir / "summary.md"
    ranked_path = out_dir / "issues_ranked.md"
    queue_path = out_dir / "audit_queue.json"

    summary_path.write_text(
        render_summary_md(report, checkpoint_path), encoding="utf-8"
    )
    ranked_path.write_text(render_issues_ranked_md(report), encoding="utf-8")
    queue_path.write_text(
        json.dumps(
            {
                "generated_at": report["generated_at"],
                "checkpoint": str(checkpoint_path),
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

    return {
        "summary": summary_path,
        "issues_ranked": ranked_path,
        "audit_queue": queue_path,
    }


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Generate severity-ranked audit reports from checkpoint.jsonl."
    )
    ap.add_argument(
        "--checkpoint",
        type=Path,
        required=True,
        help="Path to checkpoint.jsonl.",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Output directory for reports (default: <checkpoint_dir>/reports).",
    )
    args = ap.parse_args(argv)

    out_dir = args.out_dir or (args.checkpoint.parent / "reports")
    outputs = generate_reports(args.checkpoint, out_dir)
    for name, path in outputs.items():
        print(f"Wrote {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
