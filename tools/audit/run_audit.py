#!/usr/bin/env python3
"""Universal Scope C L4 Vision Audit Runner (Batches 1–5, per-paper dirs, 3000px, no-think).

Generalizes tools/audit/run_batch0.py to the full Scope C corpus built by
tools/audit/build_corpus.py:
  - Batch 1: Core P1/P2 (questions + solutions), 2023–2025
  - Batch 2: Core P1/P2 (questions + solutions), 2018–2022
  - Batch 3: Core P1/P2 (questions + solutions), 2012–2017 + PP/SP
  - Batch 4: Extended M1 + M2 (questions + solutions), all years + PP
  - Batch 5: Figures (45 SVGs + edge-clipping/blank PNG alerts)

Calibrated Batch 0 defaults:
  - PDF render: 200 DPI, max_side=3000px
  - Chat payload: enable_thinking=False (no-think), max_tokens=3000, temp=0.0
  - Per-paper isolated directories: <work_dir>/papers/<paper_id>/{pages,checkpoint.jsonl,reports}
  - Aggregated & proof_desk reports: <work_dir>/reports/{summary.md,issues_ranked.md,audit_queue.json,proof_desk_queue.json}

Exit codes:
  - 0              : Completed selected tasks (or SAFE STOP / dry-run)
  - 75 (VM_DOWN)   : Colab VM / Cloudflare tunnel down (HTTP 530/404/502/503/504 or connection lost)
  - 1 / 2          : Config or usage error

Safety gate:
  Live API calls ONLY execute when RUN_AUDIT=1 (or RUN_BATCH0=1) is set.
  Never auto-edits any question bank .md or docs/data.js file.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import (
    DEFAULT_AUDIT_ROOT,
    DEFAULT_DPI,
    DEFAULT_MAX_SIDE,
    EXIT_VM_DOWN,
    PDF_ROOT,
    PROMPT_VERSION,
    REPO_ROOT,
    STAGE3_PROMPT_VERSION,
)
from tools.audit.audit_stage1 import (
    audit_unit,
    build_chat_payload,
    build_stage1_messages,
    get_api_config,
    now_iso,
    probe_endpoint_detailed,
)
from tools.audit.build_corpus import load_corpus
from tools.audit.checkpoint import (
    append_record,
    decide_resume_action,
    load_checkpoint,
    make_resume_key,
)
from tools.audit.md_parser import QuestionUnit
from tools.audit.render import render_pdf_pages, render_svg_to_png
from tools.audit.report import generate_corpus_reports, write_report_bundle


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def prompt_version_for_record(rec: dict[str, Any]) -> str:
    if rec.get("doc_kind") in ("figure_svg", "figure_png"):
        return STAGE3_PROMPT_VERSION
    return PROMPT_VERSION


def resolve_record_pdf_path(rec: dict[str, Any], pdf_root: Path = PDF_ROOT) -> Path | None:
    raw = rec.get("pdf_path")
    if not raw:
        return None
    p = Path(str(raw))
    if p.is_absolute():
        return p if p.exists() else None
    candidate = Path(pdf_root) / Path(str(raw).replace("\\", "/"))
    return candidate if candidate.exists() else None


def record_to_question_unit(rec: dict[str, Any]) -> QuestionUnit:
    md_text = str(rec.get("md_text") or "")
    l1 = rec.get("source_line_start")
    l2 = rec.get("source_line_end")
    return QuestionUnit(
        unit_id=str(rec["unit_id"]),
        paper_id=str(rec["paper_id"]),
        year=str(rec.get("year") or ""),
        paper=str(rec.get("paper") or ""),
        lang=str(rec.get("lang") or "en"),
        doc_kind=str(rec.get("doc_kind") or "question"),
        qno=int(rec.get("qno") or 0),
        source_file=str(rec.get("source_file") or rec.get("source") or ""),
        line_start=int(l1) if l1 is not None else 1,
        line_end=int(l2) if l2 is not None else max(1, len(md_text.splitlines())),
        raw_md=md_text,
        audit_text=md_text,
        md_sha256=str(rec["md_sha256"]),
    )


def build_mock_response_for_record(rec: dict[str, Any]) -> str:
    """Deterministic offline mock Vision API response (flags known defects & sample items)."""
    uid = str(rec.get("unit_id") or "")
    if uid == "2025_P2_zh_Q30":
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
    if uid == "2025_P2_zh_Q45":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.99,
                "issues": [
                    {
                        "category": "missing_or_extra_text",
                        "location": "option D",
                        "pdf_quote": "D. I、II 及 III",
                        "md_quote": "D. I、II 及 III N. 在直角三角形中...",
                        "explanation": "選項 D 後誤植簡體字題目。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    if uid == "2018_P1_en_Q02":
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
                        "explanation": "分母括號外指數原卷為 4，MD 抄錯為 3。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    if uid == "2018_P1_en_Q08":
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
    if rec.get("doc_kind") == "figure_png":
        chk = rec.get("figure_check") or {}
        if chk.get("flagged"):
            return json.dumps(
                {
                    "verdict": "flag",
                    "confidence": 0.88,
                    "issues": [
                        {
                            "category": "missing_or_extra_text",
                            "location": "border crop",
                            "pdf_quote": "Original axis/vertex label intact",
                            "md_quote": f"Candidate PNG edge alert ({chk.get('reason')})",
                            "explanation": "候選裁圖邊界有墨跡觸邊，疑似切走標籤。",
                        }
                    ],
                },
                ensure_ascii=False,
            )
    if rec.get("doc_kind") == "solution_ms" and int(rec.get("qno") or 0) == 14 and rec.get("year") == "2021":
        return json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.99,
                "issues": [
                    {
                        "category": "missing_or_extra_text",
                        "location": "stem",
                        "pdf_quote": "Official Paper 1 Q14 marking scheme",
                        "md_quote": "14. D (37) 14. A(52) 39. A(31)...",
                        "explanation": "Paper 2 MC 答案鍵誤植入 Paper 1 Q14 評卷參考。",
                    }
                ],
            },
            ensure_ascii=False,
        )
    return json.dumps(
        {"verdict": "pass", "confidence": 0.96, "issues": []},
        ensure_ascii=False,
    )


def filter_corpus_records(
    records: Sequence[dict[str, Any]],
    *,
    batches: Sequence[int] | None = None,
    papers: Sequence[str] | None = None,
    qnos: Sequence[int] | None = None,
) -> list[dict[str, Any]]:
    out = list(records)
    if batches:
        bset = {int(b) for b in batches}
        out = [r for r in out if int(r.get("batch") or 0) in bset]
    if papers:
        pset = set(papers)
        out = [r for r in out if str(r.get("paper_id") or "") in pset]
    if qnos:
        qset = {int(q) for q in qnos}
        out = [r for r in out if int(r.get("qno") or 0) in qset]
    return out


def inspect_batch_progress(
    corpus_records: Sequence[dict[str, Any]],
    *,
    work_dir: Path,
    max_retries: int = 3,
    pdf_root: Path = PDF_ROOT,
) -> dict[int, dict[str, int]]:
    """Compute done/pending/fallback/unmapped counts for each batch 1..5."""
    work_dir = Path(work_dir)
    papers_root = work_dir / "papers"
    cp_cache: dict[str, list[dict[str, Any]]] = {}

    stats: dict[int, dict[str, int]] = {}
    for b in (1, 2, 3, 4, 5):
        stats[b] = {"total": 0, "done": 0, "pending": 0, "manual_fallback": 0, "unmapped": 0}

    for rec in corpus_records:
        b = int(rec.get("batch") or 0)
        if b not in stats:
            continue
        stats[b]["total"] += 1

        pages = rec.get("pages") or ([rec["page"]] if rec.get("page") else [])
        pdf_p = resolve_record_pdf_path(rec, pdf_root=pdf_root)
        if pdf_p is None or not pages:
            stats[b]["unmapped"] += 1
            continue

        pid = str(rec["paper_id"])
        if pid not in cp_cache:
            cp_recs, _ = load_checkpoint(papers_root / pid / "checkpoint.jsonl")
            cp_cache[pid] = cp_recs

        key = make_resume_key(
            str(rec["unit_id"]),
            str(rec["md_sha256"]),
            prompt_version_for_record(rec),
        )
        action, _ = decide_resume_action(cp_cache[pid], key, max_retries=max_retries)
        if action == "skip_done":
            stats[b]["done"] += 1
        elif action == "skip_manual_fallback":
            stats[b]["manual_fallback"] += 1
        else:
            stats[b]["pending"] += 1

    return stats


def _prepare_images_for_paper(
    paper_id: str,
    paper_pending: list[tuple[dict[str, Any], int]],
    *,
    pages_root_dir: Path,
    pdf_root: Path,
    repo_root: Path,
    dpi: int,
    max_side: int,
    force_render: bool,
) -> dict[str, list[Path]]:
    """Render ONLY the PDF pages (and optional SVGs) required by pending items of one paper."""
    needed_pdf_pages: dict[tuple[Path, Path], set[int]] = defaultdict(set)
    unit_image_plan: dict[str, list[Path]] = {}

    for rec, _ in paper_pending:
        pdf_path = resolve_record_pdf_path(rec, pdf_root=pdf_root)
        pages = list(rec.get("pages") or ([rec["page"]] if rec.get("page") else []))
        if pdf_path is None or not pages:
            continue

        # For Batch 5 figures, share rendered original exam pages under parent_paper_id/pages
        render_pid = str(rec.get("parent_paper_id") or paper_id)
        out_pages_dir = pages_root_dir / render_pid / "pages"
        needed_pdf_pages[(pdf_path, out_pages_dir)].update(int(p) for p in pages)

        imgs: list[Path] = [out_pages_dir / f"p{int(p):02d}.png" for p in pages]

        # Attach candidate figure image for Batch 5 (rendering SVG -> PNG via PyMuPDF)
        if rec.get("doc_kind") in ("figure_svg", "figure_png") and rec.get("figure_path"):
            fig_abs = Path(repo_root) / str(rec["figure_path"])
            if rec["doc_kind"] == "figure_svg":
                fig_out = pages_root_dir / paper_id / "pages" / f"fig_{Path(fig_abs).stem}.png"
                render_svg_to_png(fig_abs, fig_out, max_side=min(max_side, 1600), force=force_render)
                imgs.append(fig_out)
            else:
                imgs.append(fig_abs)

        unit_image_plan[str(rec["unit_id"])] = imgs

    for (pdf_path, out_pages_dir), page_set in needed_pdf_pages.items():
        rendered = render_pdf_pages(
            pdf_path=pdf_path,
            out_dir=out_pages_dir,
            pages=sorted(page_set),
            dpi=dpi,
            max_side=max_side,
            force=force_render,
        )
        n_cached = sum(1 for r in rendered if r.cached)
        n_new = len(rendered) - n_cached
        print(
            f"[render] {paper_id}: {len(rendered)} page(s) "
            f"({n_new} new, {n_cached} cached, max_side={max_side}px) -> {out_pages_dir}"
        )

    return unit_image_plan


def run_audit_once(
    *,
    corpus_path: Path,
    work_dir: Path,
    pdf_root: Path = PDF_ROOT,
    repo_root: Path = REPO_ROOT,
    batches: Sequence[int] | None = None,
    papers: Sequence[str] | None = None,
    qnos: Sequence[int] | None = None,
    limit: int | None = None,
    dpi: int = DEFAULT_DPI,
    max_side: int = DEFAULT_MAX_SIDE,
    force_render: bool = False,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    timeout: float | None = None,
    enable_thinking: bool = False,
    max_retries: int = 3,
    vm_fail_threshold: int = 2,
    skip_health_check: bool = False,
    mock: bool = False,
    dry_run: bool = False,
    report_only: bool = False,
    audit_fn: Callable[..., dict[str, Any]] = audit_unit,
    probe_fn: Callable[..., dict[str, Any]] = probe_endpoint_detailed,
) -> int:
    """Execute one audit pass. Returns 0 on success, EXIT_VM_DOWN (75) if Colab VM is down."""
    work_dir = Path(work_dir)
    papers_root = work_dir / "papers"

    all_corpus = load_corpus(corpus_path) if corpus_path.exists() else []

    if report_only:
        if not papers_root.is_dir():
            print(f"[error] No per-paper checkpoints found under {papers_root}", file=sys.stderr)
            return 1
        outputs = generate_corpus_reports(work_dir, corpus_records=all_corpus or None)
        for name, path in outputs.items():
            print(f"[report] {name}: {path}")
        return 0

    if not all_corpus:
        print(
            f"[error] corpus.jsonl not found or empty: {corpus_path}\n"
            "Run `python tools/audit/build_corpus.py` first.",
            file=sys.stderr,
        )
        return 1

    selected = filter_corpus_records(all_corpus, batches=batches, papers=papers, qnos=qnos)
    if not selected:
        print("[done] No corpus records matched the requested filters.")
        return 0

    # Group selected records by paper_id (preserving batch order)
    by_paper: dict[str, list[dict[str, Any]]] = defaultdict(list)
    paper_order: list[str] = []
    for rec in selected:
        pid = str(rec["paper_id"])
        if pid not in by_paper:
            paper_order.append(pid)
        by_paper[pid].append(rec)

    # Plan pending work across per-paper checkpoints
    pending_by_paper: dict[str, list[tuple[dict[str, Any], int]]] = {}
    cp_records_by_paper: dict[str, list[dict[str, Any]]] = {}
    total_selected = len(selected)
    skipped_done = 0
    skipped_fallback = 0
    skipped_unmapped = 0
    total_pending = 0

    for pid in paper_order:
        cp_path = papers_root / pid / "checkpoint.jsonl"
        cp_recs, warns = load_checkpoint(cp_path)
        for w in warns:
            print(f"[checkpoint warning] {pid}: {w}", file=sys.stderr)
        cp_records_by_paper[pid] = cp_recs

        p_pending: list[tuple[dict[str, Any], int]] = []
        for rec in by_paper[pid]:
            pages = rec.get("pages") or ([rec["page"]] if rec.get("page") else [])
            pdf_p = resolve_record_pdf_path(rec, pdf_root=pdf_root)
            if pdf_p is None or not pages:
                skipped_unmapped += 1
                continue
            key = make_resume_key(
                str(rec["unit_id"]),
                str(rec["md_sha256"]),
                prompt_version_for_record(rec),
            )
            action, attempt = decide_resume_action(cp_recs, key, max_retries=max_retries)
            if action == "skip_done":
                skipped_done += 1
            elif action == "skip_manual_fallback":
                skipped_fallback += 1
            else:
                p_pending.append((rec, attempt))
                total_pending += 1

        if p_pending:
            pending_by_paper[pid] = p_pending

    batch_lbl = ",".join(str(b) for b in batches) if batches else "1-5"
    print(
        f"[plan] batch={batch_lbl} | papers={len(paper_order)} | total={total_selected} "
        f"| done={skipped_done} | manual_fallback={skipped_fallback} "
        f"| unmapped={skipped_unmapped} | pending={total_pending} | work_dir={work_dir}"
    )

    # Apply global --limit across papers cleanly
    if limit is not None:
        remaining = max(0, limit)
        limited_map: dict[str, list[tuple[dict[str, Any], int]]] = {}
        for pid in paper_order:
            if pid not in pending_by_paper or remaining <= 0:
                continue
            chunk = pending_by_paper[pid][:remaining]
            if chunk:
                limited_map[pid] = chunk
                remaining -= len(chunk)
        pending_by_paper = limited_map
        total_pending = sum(len(v) for v in pending_by_paper.values())

    # Dry-run mode: render pages for selected pending items, validate payload assembly, ZERO API calls
    if dry_run:
        if not pending_by_paper:
            print("[dry-run] 0 pending items to inspect.")
            return 0
        cfg = get_api_config(base_url=base_url, api_key=api_key, model=model, timeout=timeout)
        checked = 0
        for pid, p_pending in pending_by_paper.items():
            img_map = _prepare_images_for_paper(
                pid,
                p_pending,
                pages_root_dir=papers_root,
                pdf_root=pdf_root,
                repo_root=repo_root,
                dpi=dpi,
                max_side=max_side,
                force_render=force_render,
            )
            for rec, _ in p_pending:
                uid = str(rec["unit_id"])
                imgs = img_map[uid]
                unit = record_to_question_unit(rec)
                msgs = build_stage1_messages(unit, image_paths=imgs, pdf_pages=rec.get("pages") or [])
                payload = build_chat_payload(
                    msgs,
                    model=cfg["model"],
                    enable_thinking=enable_thinking,
                )
                img_blocks = [c for c in msgs[1]["content"] if c["type"] == "image_url"]
                checked += 1
                print(
                    f"[dry-run] {uid} (batch={rec['batch']}, page={rec['pages']}, "
                    f"imgs={len(img_blocks)}, no_think={not payload['chat_template_kwargs']['enable_thinking']}, "
                    f"max_tokens={payload['max_tokens']}, md_chars={len(unit.audit_text)})"
                )
        print(f"[dry-run] Verified {checked} unit(s) cleanly with ZERO API calls.")
        return 0

    # Safety gate for live API calls
    run_live = (
        os.environ.get("RUN_AUDIT", "").strip() == "1"
        or os.environ.get("RUN_BATCH0", "").strip() == "1"
    )
    if not mock and not run_live:
        print(
            "\n[SAFE STOP] Corpus & checkpoints verified, "
            "but RUN_AUDIT=1 is NOT set — no Vision API calls were made.\n"
            "To run offline dry-run:\n"
            "  python tools/audit/run_audit.py --batch 1 --limit 5 --dry-run\n"
            "To run offline mock simulation:\n"
            "  python tools/audit/run_audit.py --batch 1 --limit 10 --mock\n"
            "To start live Vision API audit (PowerShell):\n"
            '  $env:AUDIT_BASE_URL = "https://<your-tunnel>.trycloudflare.com/v1"\n'
            '  $env:AUDIT_API_KEY  = "sk-local"\n'
            '  $env:RUN_AUDIT      = "1"\n'
            "  python tools/audit/run_audit.py --batch 1"
        )
        return 0

    if not pending_by_paper:
        print("[done] All selected units are already completed in per-paper checkpoints.")
        if papers_root.is_dir():
            outputs = generate_corpus_reports(work_dir, corpus_records=all_corpus)
            for name, path in outputs.items():
                print(f"[report] {name}: {path}")
        return 0

    cfg = get_api_config(base_url=base_url, api_key=api_key, model=model, timeout=timeout)
    if not mock:
        if not cfg["base_url"]:
            print(
                "[error] RUN_AUDIT=1 is set, but AUDIT_BASE_URL is empty.",
                file=sys.stderr,
            )
            return 2
        if not skip_health_check:
            probe = probe_fn(cfg["base_url"], cfg["api_key"])
            if not probe["ok"]:
                if probe.get("is_vm_down"):
                    print(
                        f"[vm-down] Endpoint health probe detected VM/tunnel down ({probe['message']}). "
                        f"Exiting with code {EXIT_VM_DOWN} so auto_loop can wait and retry.",
                        file=sys.stderr,
                    )
                    return EXIT_VM_DOWN
                print(
                    f"[error] Endpoint health check failed ({probe['message']}). "
                    "Pass --skip-health-check to bypass.",
                    file=sys.stderr,
                )
                return 2
            print(f"[health] {probe['message']}")

    mode_label = (
        "MOCK"
        if mock
        else f"LIVE ({cfg['base_url']}, model={cfg['model']}, max_side={max_side}px, no_think={not enable_thinking})"
    )
    print(f"[start] Running {total_pending} unit(s) across {len(pending_by_paper)} paper(s) in {mode_label} mode...")

    completed_this_run = 0
    errors_this_run = 0
    consecutive_vm_down = 0
    vm_down_triggered = False
    touched_papers: list[str] = []
    global_idx = 0

    try:
        for pid, p_pending in pending_by_paper.items():
            img_map = _prepare_images_for_paper(
                pid,
                p_pending,
                pages_root_dir=papers_root,
                pdf_root=pdf_root,
                repo_root=repo_root,
                dpi=dpi,
                max_side=max_side,
                force_render=force_render,
            )

            paper_dir = papers_root / pid
            cp_path = paper_dir / "checkpoint.jsonl"
            cp_recs = cp_records_by_paper[pid]
            paper_touched = False

            for rec, attempt in p_pending:
                global_idx += 1
                uid = str(rec["unit_id"])
                unit = record_to_question_unit(rec)
                imgs = img_map[uid]
                p_ver = prompt_version_for_record(rec)
                mock_json = build_mock_response_for_record(rec) if mock else None

                extra_meta: dict[str, Any] = {
                    "page_source": rec.get("page_source"),
                    "parent_paper_id": rec.get("parent_paper_id"),
                }
                if rec.get("precropped_image"):
                    extra_meta["precropped_image"] = rec["precropped_image"]
                if rec.get("figure_path"):
                    extra_meta["figure_path"] = rec["figure_path"]
                if rec.get("figure_check"):
                    extra_meta["figure_check"] = rec["figure_check"]

                result = audit_fn(
                    unit,
                    image_paths=imgs,
                    pdf_id=str(rec.get("manifest_id") or ""),
                    pdf_rel_path=str(rec.get("pdf_path") or ""),
                    pdf_pages=list(rec.get("pages") or []),
                    base_url=cfg["base_url"],
                    api_key=cfg["api_key"],
                    model=cfg["model"],
                    timeout=cfg["timeout"],
                    attempt=attempt,
                    prompt_ver=p_ver,
                    enable_thinking=enable_thinking,
                    batch=int(rec["batch"]),
                    source=str(rec.get("source") or ""),
                    extra_meta=extra_meta,
                    mock_response=mock_json,
                )

                # Colab VM / tunnel down (HTTP 530/404/etc.): do NOT burn retries or write manual_fallback!
                if result.get("is_vm_down") or result.get("status") == "vm_down":
                    consecutive_vm_down += 1
                    print(
                        f"[{global_idx}/{total_pending}] {uid} -> VM_DOWN "
                        f"(http={result.get('http_status')}, consecutive={consecutive_vm_down}: {result.get('error')})",
                        file=sys.stderr,
                    )
                    if result.get("http_status") in (404, 530) or consecutive_vm_down >= vm_fail_threshold:
                        vm_down_triggered = True
                        break
                    continue

                consecutive_vm_down = 0
                paper_touched = True

                if result["status"] in ("error", "timeout") and attempt >= max_retries:
                    append_record(cp_path, result)
                    fallback_rec = dict(result)
                    fallback_rec["status"] = "manual_fallback"
                    fallback_rec["ts"] = now_iso()
                    append_record(cp_path, fallback_rec)
                    cp_recs.extend([result, fallback_rec])
                    errors_this_run += 1
                    print(
                        f"[{global_idx}/{total_pending}] {uid} -> manual_fallback "
                        f"(attempt {attempt}/{max_retries}: {result['error']})"
                    )
                else:
                    append_record(cp_path, result)
                    cp_recs.append(result)
                    if result["status"] == "done":
                        completed_this_run += 1
                        print(
                            f"[{global_idx}/{total_pending}] {uid} -> {result['verdict']} "
                            f"[{result['severity']}] conf={result['confidence']} "
                            f"issues={len(result['issues'])} ({result['latency_sec']}s)"
                        )
                    else:
                        errors_this_run += 1
                        print(
                            f"[{global_idx}/{total_pending}] {uid} -> {result['status']} "
                            f"(attempt {attempt}/{max_retries}: {result['error']})"
                        )

            # Immediately refresh this paper's per-paper reports once done (or partially done)
            if paper_touched:
                touched_papers.append(pid)
                write_report_bundle(
                    cp_recs,
                    out_dir=paper_dir / "reports",
                    source_label=str(cp_path),
                )

            if vm_down_triggered:
                break
    except KeyboardInterrupt:
        print("\n[interrupted] Progress safely flushed to per-paper checkpoint.jsonl. Updating reports...")

    if touched_papers or papers_root.is_dir():
        outputs = generate_corpus_reports(
            work_dir,
            corpus_records=all_corpus,
            paper_ids=touched_papers if touched_papers else None,
        )
        print(
            f"[summary] this_run_done={completed_this_run} | this_run_errors={errors_this_run} "
            f"| papers_updated={len(touched_papers)}"
        )
        for name in ("summary", "issues_ranked", "audit_queue", "proof_desk_queue", "per_paper_index"):
            if name in outputs:
                print(f"[report] {name}: {outputs[name]}")

    if vm_down_triggered:
        print(
            f"[vm-down] Pausing run with exit code {EXIT_VM_DOWN} so auto_loop can wait and resume cleanly.",
            file=sys.stderr,
        )
        return EXIT_VM_DOWN

    return 0


def main(argv: Sequence[str] | None = None) -> int:
    _ensure_utf8_stdio()
    ap = argparse.ArgumentParser(
        description="Universal Scope C L4 Vision Audit Runner (Batches 1-5, 3000px, no-think)."
    )
    ap.add_argument(
        "--corpus",
        type=Path,
        default=None,
        help=f"Path to corpus.jsonl (default: <work_dir>/corpus.jsonl or {DEFAULT_AUDIT_ROOT / 'corpus.jsonl'}).",
    )
    ap.add_argument(
        "--work-dir",
        type=Path,
        default=None,
        help=f"Root audit workspace (default: {DEFAULT_AUDIT_ROOT}; mock defaults to <root>/mock_run).",
    )
    ap.add_argument("--pdf-root", type=Path, default=PDF_ROOT)
    ap.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    ap.add_argument(
        "--batch",
        type=int,
        action="append",
        choices=(1, 2, 3, 4, 5),
        help="Batch number 1..5 per L4 plan §5.3 (repeatable). Default: all batches.",
    )
    ap.add_argument(
        "--paper",
        type=str,
        action="append",
        help="Filter to specific paper_id(s); repeatable.",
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
        help="Process at most N pending units in this run.",
    )
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI, help=f"PDF render DPI (default {DEFAULT_DPI}).")
    ap.add_argument(
        "--max-side",
        type=int,
        default=DEFAULT_MAX_SIDE,
        help=f"Cap PNG long edge in px (default {DEFAULT_MAX_SIDE} per Batch 0 calibration).",
    )
    ap.add_argument("--force-render", action="store_true", help="Re-render cached page PNGs.")
    ap.add_argument("--model", type=str, default=None, help="Override AUDIT_MODEL.")
    ap.add_argument("--base-url", type=str, default=None, help="Override AUDIT_BASE_URL.")
    ap.add_argument("--api-key", type=str, default=None, help="Override AUDIT_API_KEY.")
    ap.add_argument("--timeout", type=float, default=None, help="Override AUDIT_TIMEOUT (seconds).")
    ap.add_argument(
        "--enable-thinking",
        action="store_true",
        help="Enable model thinking mode (default: disabled / no-think per Batch 0 calibration).",
    )
    ap.add_argument("--max-retries", type=int, default=3, help="Max retries before manual_fallback (default 3).")
    ap.add_argument(
        "--vm-fail-threshold",
        type=int,
        default=2,
        help="Consecutive generic connection errors before exiting with EXIT_VM_DOWN (HTTP 530/404 exits immediately).",
    )
    ap.add_argument("--skip-health-check", action="store_true", help="Skip /health pre-flight probe.")
    ap.add_argument("--mock", action="store_true", help="Offline deterministic mock run (no API calls).")
    ap.add_argument("--dry-run", action="store_true", help="Verify pages & payloads only (no API calls, no checkpoint writes).")
    ap.add_argument("--report-only", action="store_true", help="Regenerate per-paper & aggregated reports only.")
    args = ap.parse_args(argv)

    if args.work_dir is not None:
        work_dir = args.work_dir
    elif args.mock:
        work_dir = DEFAULT_AUDIT_ROOT / "mock_run"
    else:
        work_dir = DEFAULT_AUDIT_ROOT

    if args.corpus is not None:
        corpus_path = args.corpus
    elif (work_dir / "corpus.jsonl").exists():
        corpus_path = work_dir / "corpus.jsonl"
    else:
        corpus_path = DEFAULT_AUDIT_ROOT / "corpus.jsonl"

    return run_audit_once(
        corpus_path=corpus_path,
        work_dir=work_dir,
        pdf_root=args.pdf_root,
        repo_root=args.repo_root,
        batches=args.batch,
        papers=args.paper,
        qnos=args.qno,
        limit=args.limit,
        dpi=args.dpi,
        max_side=args.max_side,
        force_render=args.force_render,
        model=args.model,
        base_url=args.base_url,
        api_key=args.api_key,
        timeout=args.timeout,
        enable_thinking=args.enable_thinking,
        max_retries=args.max_retries,
        vm_fail_threshold=args.vm_fail_threshold,
        skip_health_check=args.skip_health_check,
        mock=args.mock,
        dry_run=args.dry_run,
        report_only=args.report_only,
    )


if __name__ == "__main__":
    raise SystemExit(main())
