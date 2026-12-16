#!/usr/bin/env python3
"""One-click runner for L4 Audit Pipeline Batch 0 Pilot (83 questions across 3 papers).

Batch 0 papers:
  1. 2025_P2_題目中文卷.md  (45 questions) -> manifest id 86
  2. 2018_P1_題目英文卷.md  (19 questions) -> manifest id 161
  3. 2012_P1_解答.md        (19 questions) -> manifest id 141

Safety gate:
  Real API calls ONLY run when environment variable RUN_BATCH0=1 is set.
  Without RUN_BATCH0=1, this script renders pages, validates inputs, shows
  checkpoint status, and exits cleanly without calling any remote API.
  Pass --mock to run an offline end-to-end simulation using synthetic responses.

Usage:
  # 1) Offline pre-flight & render check (safe, no API calls):
  python tools/audit/run_batch0.py

  # 2) Offline full-pipeline simulation with mock responses:
  python tools/audit/run_batch0.py --mock

  # 3) Live Vision API run (Kin launches when ready):
  $env:AUDIT_BASE_URL = "http://127.0.0.1:8080/v1"
  $env:AUDIT_API_KEY  = "sk-local"
  $env:RUN_BATCH0     = "1"
  python tools/audit/run_batch0.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import DEFAULT_WORK_DIR, PDF_ROOT, PROMPT_VERSION, REPO_ROOT
from tools.audit.audit_stage1 import (
    audit_unit,
    get_api_config,
    now_iso,
    probe_endpoint,
)
from tools.audit.batch0_config import BATCH0_PAPERS, PaperSpec, get_batch0_paper
from tools.audit.checkpoint import (
    append_record,
    decide_resume_action,
    load_checkpoint,
    make_resume_key,
)
from tools.audit.md_parser import QuestionUnit, parse_markdown_questions
from tools.audit.render import lookup_manifest_by_id, render_pdf_pages
from tools.audit.report import generate_reports


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _build_mock_response(unit: QuestionUnit) -> str:
    """Deterministic synthetic Vision API JSON responses for --mock offline tests."""
    if unit.unit_id == "2025_P2_zh_Q30":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.95,
                "issues": [
                    {
                        "category": "missing_or_extra_text",
                        "location": "option D",
                        "pdf_quote": "D. I、II 及 III",
                        "md_quote": "D. I、II 及 III 乙部",
                        "explanation": "選項 D 末尾黏入下一節標題「乙部」。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    if unit.unit_id == "2025_P2_zh_Q45":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.99,
                "issues": [
                    {
                        "category": "missing_or_extra_text",
                        "location": "option D",
                        "pdf_quote": "D. I、II 及 III",
                        "md_quote": "D. I、II 及 III N. 在直角三角形中，若一直角边长为3，另一直角边长为4，则斜边长为： A. $5$ B. $6$ C. $7$ D. $8$",
                        "explanation": "選項 D 後誤植一整題無關嘅簡體字直角三角形題目。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    if unit.unit_id == "2018_P1_en_Q02":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.97,
                "issues": [
                    {
                        "category": "symbol_or_exp_mismatch",
                        "location": "stem",
                        "pdf_quote": "(x^{-2}y^{3})^{4}",
                        "md_quote": "(x^{-2}y^{3})^{3}",
                        "explanation": "原卷分母括號外指數為 4，但 Markdown 轉抄為 3。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    if unit.unit_id == "2018_P1_en_Q08":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.92,
                "issues": [
                    {
                        "category": "symbol_or_exp_mismatch",
                        "location": "stem",
                        "pdf_quote": "In Figure 1, ABCDE is a circle.",
                        "md_quote": "In Figure 1, $ABCD$ is a circle.",
                        "explanation": "原卷圓形頂點為 ABCDE，Markdown 漏抄頂點 E。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    return json.dumps(
        {"verdict": "pass", "confidence": 0.96, "issues": []},
        ensure_ascii=False,
    )


def prepare_batch0_materials(
    specs: Sequence[PaperSpec],
    *,
    work_dir: Path,
    repo_root: Path = REPO_ROOT,
    pdf_root: Path = PDF_ROOT,
    dpi: int = 200,
    max_side: int = 1568,
    force_render: bool = False,
) -> list[dict[str, Any]]:
    """Render PDF pages and assemble ordered audit tasks for the selected Batch 0 papers."""
    pages_root = work_dir / "pages"
    manifest_csv = pdf_root / "manifest.csv"
    tasks: list[dict[str, Any]] = []

    for spec in specs:
        entry = lookup_manifest_by_id(spec.manifest_id, manifest_csv=manifest_csv)
        pdf_path = entry.resolve_path(pdf_root)
        out_dir = pages_root / spec.paper_id

        rendered = render_pdf_pages(
            pdf_path=pdf_path,
            out_dir=out_dir,
            pages=None,
            dpi=dpi,
            max_side=max_side,
            force=force_render,
        )
        n_cached = sum(1 for r in rendered if r.cached)
        n_new = len(rendered) - n_cached
        print(
            f"[render] {spec.paper_id}: {len(rendered)} pages "
            f"({n_new} new, {n_cached} cached) -> {out_dir}"
        )

        md_path = repo_root / spec.md_filename
        units = parse_markdown_questions(
            md_path,
            paper_id=spec.paper_id,
            year=spec.year,
            paper=spec.paper,
            lang=spec.lang,
            doc_kind=spec.doc_kind,
            repo_root=repo_root,
        )
        if len(units) != spec.expected_questions:
            raise RuntimeError(
                f"{spec.md_filename}: expected {spec.expected_questions} questions, "
                f"parsed {len(units)}"
            )

        for unit in units:
            pdf_pages = spec.q_to_pages.get(unit.qno)
            if not pdf_pages:
                raise KeyError(
                    f"Missing page mapping for {spec.paper_id} Q{unit.qno}"
                )
            image_paths = [out_dir / f"p{p:02d}.png" for p in pdf_pages]
            for ip in image_paths:
                if not ip.exists():
                    raise FileNotFoundError(f"Expected rendered PNG missing: {ip}")

            tasks.append(
                {
                    "unit": unit,
                    "pdf_id": entry.id,
                    "pdf_rel_path": entry.rel_path,
                    "pdf_pages": pdf_pages,
                    "image_paths": image_paths,
                }
            )

    return tasks


def main(argv: Sequence[str] | None = None) -> int:
    _ensure_utf8_stdio()
    ap = argparse.ArgumentParser(
        description="Run L4 Audit Pipeline Batch 0 Pilot (83 questions)."
    )
    ap.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help=f"Working directory for pages, checkpoint.jsonl, and reports (default: {DEFAULT_WORK_DIR}).",
    )
    ap.add_argument(
        "--pdf-root",
        type=Path,
        default=PDF_ROOT,
        help="Path to dsepaper_hk directory containing manifest.csv.",
    )
    ap.add_argument(
        "--paper",
        action="append",
        choices=[s.paper_id for s in BATCH0_PAPERS],
        help="Filter to specific paper_id(s); repeatable. Default: all 3 Batch 0 papers.",
    )
    ap.add_argument(
        "--qno",
        type=int,
        action="append",
        help="Filter to specific question number(s); repeatable.",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Process at most N pending questions in this run.",
    )
    ap.add_argument("--dpi", type=int, default=200, help="PDF render DPI (default 200).")
    ap.add_argument(
        "--max-side",
        type=int,
        default=1568,
        help="Cap PNG long edge in pixels (default 1568 for L4 4K ctx).",
    )
    ap.add_argument(
        "--force-render",
        action="store_true",
        help="Re-render PDF pages even if cached PNGs already exist.",
    )
    ap.add_argument(
        "--model",
        type=str,
        default=None,
        help="Override AUDIT_MODEL environment variable.",
    )
    ap.add_argument(
        "--max-retries",
        type=int,
        default=3,
        help="Max retry attempts for failed questions before marking manual_fallback (default 3).",
    )
    ap.add_argument(
        "--skip-health-check",
        action="store_true",
        help="Skip /health or /v1/models pre-flight probe before live API calls.",
    )
    ap.add_argument(
        "--mock",
        action="store_true",
        help="Run offline end-to-end simulation with deterministic mock responses (no API calls).",
    )
    ap.add_argument(
        "--report-only",
        action="store_true",
        help="Only regenerate reports from existing checkpoint.jsonl.",
    )
    args = ap.parse_args(argv)

    # Keep --mock isolated from real Batch 0 checkpoint unless caller passes --work-dir explicitly.
    if args.work_dir is not None:
        work_dir = args.work_dir
    elif args.mock:
        work_dir = DEFAULT_WORK_DIR / "mock_run"
    else:
        work_dir = DEFAULT_WORK_DIR

    checkpoint_path = work_dir / "checkpoint.jsonl"
    reports_dir = work_dir / "reports"

    if args.report_only:
        if not checkpoint_path.exists():
            print(f"[error] checkpoint not found: {checkpoint_path}", file=sys.stderr)
            return 1
        outputs = generate_reports(checkpoint_path, reports_dir)
        for name, path in outputs.items():
            print(f"[report] {name}: {path}")
        return 0

    specs = (
        tuple(get_batch0_paper(pid) for pid in args.paper)
        if args.paper
        else BATCH0_PAPERS
    )

    # Share rendered pages directory under DEFAULT_WORK_DIR/pages when running --mock with default dir.
    render_work_dir = DEFAULT_WORK_DIR if (args.mock and args.work_dir is None) else work_dir
    tasks = prepare_batch0_materials(
        specs,
        work_dir=render_work_dir,
        pdf_root=args.pdf_root,
        dpi=args.dpi,
        max_side=args.max_side,
        force_render=args.force_render,
    )

    if args.qno:
        qno_set = set(args.qno)
        tasks = [t for t in tasks if t["unit"].qno in qno_set]

    records, warnings = load_checkpoint(checkpoint_path)
    for w in warnings:
        print(f"[checkpoint warning] {w}", file=sys.stderr)

    pending: list[tuple[dict[str, Any], int]] = []
    skipped_done = 0
    skipped_fallback = 0

    for task in tasks:
        unit: QuestionUnit = task["unit"]
        key = make_resume_key(unit.unit_id, unit.md_sha256, PROMPT_VERSION)
        action, attempt = decide_resume_action(records, key, max_retries=args.max_retries)
        if action == "skip_done":
            skipped_done += 1
        elif action == "skip_manual_fallback":
            skipped_fallback += 1
        else:
            pending.append((task, attempt))

    print(
        f"[plan] total={len(tasks)} | done={skipped_done} | "
        f"manual_fallback={skipped_fallback} | pending={len(pending)} | "
        f"checkpoint={checkpoint_path}"
    )

    # Safety gate: real API calls require RUN_BATCH0=1 (unless --mock is used).
    run_live = os.environ.get("RUN_BATCH0", "").strip() == "1"
    if not args.mock and not run_live:
        print(
            "\n[SAFE STOP] Batch 0 materials are ready and verified, "
            "but RUN_BATCH0=1 is NOT set — no Vision API calls were made.\n"
            "To run offline simulation:\n"
            "  python tools/audit/run_batch0.py --mock\n"
            "To start live Vision API audit (PowerShell):\n"
            '  $env:AUDIT_BASE_URL = "http://127.0.0.1:8080/v1"\n'
            '  $env:AUDIT_API_KEY  = "sk-local"\n'
            '  $env:RUN_BATCH0     = "1"\n'
            "  python tools/audit/run_batch0.py"
        )
        return 0

    cfg = get_api_config(model=args.model)
    if not args.mock:
        if not cfg["base_url"]:
            print(
                "[error] RUN_BATCH0=1 is set, but AUDIT_BASE_URL is empty. "
                "Please set AUDIT_BASE_URL (e.g. http://127.0.0.1:8080/v1).",
                file=sys.stderr,
            )
            return 2
        if not args.skip_health_check:
            ok, msg = probe_endpoint(cfg["base_url"], cfg["api_key"])
            if not ok:
                print(
                    f"[error] Endpoint health check failed ({msg}). "
                    "Pass --skip-health-check to bypass if your server uses a custom health path.",
                    file=sys.stderr,
                )
                return 2
            print(f"[health] {msg}")

    if args.limit is not None:
        pending = pending[: max(0, args.limit)]

    if not pending:
        print("[done] All selected questions are already completed in checkpoint.")
        outputs = generate_reports(checkpoint_path, reports_dir)
        for name, path in outputs.items():
            print(f"[report] {name}: {path}")
        return 0

    mode_label = "MOCK" if args.mock else f"LIVE ({cfg['base_url']}, model={cfg['model']})"
    print(f"[start] Running {len(pending)} question(s) in {mode_label} mode...")

    completed_this_run = 0
    errors_this_run = 0
    try:
        for idx, (task, attempt) in enumerate(pending, 1):
            unit = task["unit"]
            mock_json = _build_mock_response(unit) if args.mock else None

            rec = audit_unit(
                unit,
                image_paths=task["image_paths"],
                pdf_id=task["pdf_id"],
                pdf_rel_path=task["pdf_rel_path"],
                pdf_pages=task["pdf_pages"],
                base_url=cfg["base_url"],
                api_key=cfg["api_key"],
                model=cfg["model"],
                timeout=cfg["timeout"],
                attempt=attempt,
                prompt_ver=PROMPT_VERSION,
                mock_response=mock_json,
            )

            # If this attempt failed and hit max_retries, record manual_fallback immediately.
            if rec["status"] in ("error", "timeout") and attempt >= args.max_retries:
                append_record(checkpoint_path, rec)
                fallback_rec = dict(rec)
                fallback_rec["status"] = "manual_fallback"
                fallback_rec["ts"] = now_iso()
                append_record(checkpoint_path, fallback_rec)
                records.extend([rec, fallback_rec])
                errors_this_run += 1
                print(
                    f"[{idx}/{len(pending)}] {unit.unit_id} -> manual_fallback "
                    f"(attempt {attempt}/{args.max_retries}: {rec['error']})"
                )
            else:
                append_record(checkpoint_path, rec)
                records.append(rec)
                if rec["status"] == "done":
                    completed_this_run += 1
                    print(
                        f"[{idx}/{len(pending)}] {unit.unit_id} -> {rec['verdict']} "
                        f"[{rec['severity']}] conf={rec['confidence']} "
                        f"issues={len(rec['issues'])} ({rec['latency_sec']}s)"
                    )
                else:
                    errors_this_run += 1
                    print(
                        f"[{idx}/{len(pending)}] {unit.unit_id} -> {rec['status']} "
                        f"(attempt {attempt}/{args.max_retries}: {rec['error']})"
                    )
    except KeyboardInterrupt:
        print("\n[interrupted] Progress safely flushed to checkpoint.jsonl. Generating partial reports...")

    outputs = generate_reports(checkpoint_path, reports_dir)
    print(
        f"[summary] this_run_done={completed_this_run} | this_run_errors={errors_this_run}"
    )
    for name, path in outputs.items():
        print(f"[report] {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
