#!/usr/bin/env python3
"""Infinite unattended Scope C audit runner with Colab VM 530/404 auto-recovery.

Behavior:
  1. Continuously walks configured batches (default 1,2,3,4,5 per L4 plan §5.3).
  2. Uses per-paper checkpoint.jsonl resume (3000px, no-think).
  3. When a batch finishes, pauses briefly (--batch-pause, default 30s) and moves
     to the next batch; when ALL batches are complete, enters idle wait
     (--idle-wait, default 300s) and re-checks corpus.jsonl / checkpoints so any
     edited .md or newly added papers are picked up automatically.
  4. When Colab VM / Cloudflare tunnel drops (HTTP 530, 404, 502, 503, 504, or
     connection/DNS error), waits 15 minutes (--vm-retry-wait 900) and retries
     automatically without human intervention and without burning retries.
  5. Optional --url-file reloads a fresh tunnel URL on every retry so restarting
     Colab with a new trycloudflare.com URL never requires restarting auto_loop.py.

Safety gate:
  Live API calls ONLY execute when RUN_AUDIT=1 (or RUN_BATCH0=1) is set.
  Pass --mock (optionally with --max-cycles N) for offline testing.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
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
    REPO_ROOT,
)
from tools.audit.audit_stage1 import get_api_config, now_iso, probe_endpoint_detailed
from tools.audit.build_corpus import load_corpus
from tools.audit.report import generate_corpus_reports
from tools.audit.run_audit import inspect_batch_progress, run_audit_once

DEFAULT_VM_RETRY_WAIT = 900   # 15 minutes when Colab VM / tunnel returns 530/404
DEFAULT_IDLE_WAIT = 300       # 5 minutes when all current batches are done
DEFAULT_BATCH_PAUSE = 30      # 30 seconds between batches
DEFAULT_ERROR_WAIT = 120      # 2 minutes on unexpected non-VM errors


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def parse_batch_list(spec: str) -> list[int]:
    """Parse '1,2,3,4,5' or '1-5' into ordered unique batch ints in 1..5."""
    out: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = int(a_s.strip()), int(b_s.strip())
            for x in range(a, b + 1):
                if 1 <= x <= 5 and x not in out:
                    out.append(x)
        else:
            x = int(part)
            if 1 <= x <= 5 and x not in out:
                out.append(x)
    if not out:
        raise ValueError(f"Invalid batch list {spec!r}; expected values in 1..5.")
    return out


def resolve_dynamic_base_url(
    base_url: str | None = None,
    url_file: Path | None = None,
) -> str:
    """Resolve API base URL, prioritizing --url-file (for hot-swapping Colab tunnel URLs)."""
    if url_file is not None:
        p = Path(url_file)
        if p.exists():
            for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                candidate = line.strip()
                if candidate and not candidate.startswith("#"):
                    return candidate
    cfg = get_api_config(base_url=base_url)
    return str(cfg["base_url"])


def _write_status(status_path: Path, payload: dict[str, Any]) -> None:
    status_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = status_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        tmp.replace(status_path)
    except PermissionError:
        # another writer (sibling instance) briefly holds the target; fall back
        try:
            status_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except PermissionError:
            pass  # skip this status update rather than crash the loop


def _log_line(log_path: Path, message: str) -> None:
    line = f"[{now_iso()}] {message}"
    print(line, flush=True)
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _future_iso(seconds: int) -> str:
    return (datetime.now(timezone.utc).astimezone() + timedelta(seconds=seconds)).isoformat(
        timespec="seconds"
    )


def run_auto_loop(
    *,
    corpus_path: Path,
    work_dir: Path,
    batches: Sequence[int] = (1, 2, 3, 4, 5),
    pdf_root: Path = PDF_ROOT,
    repo_root: Path = REPO_ROOT,
    dpi: int = DEFAULT_DPI,
    max_side: int = DEFAULT_MAX_SIDE,
    model: str | None = None,
    base_url: str | None = None,
    url_file: Path | None = None,
    api_key: str | None = None,
    timeout: float | None = None,
    enable_thinking: bool = False,
    max_retries: int = 3,
    chunk_limit: int | None = None,
    vm_retry_wait: int = DEFAULT_VM_RETRY_WAIT,
    idle_wait: int = DEFAULT_IDLE_WAIT,
    batch_pause: int = DEFAULT_BATCH_PAUSE,
    error_wait: int = DEFAULT_ERROR_WAIT,
    max_cycles: int = 0,
    skip_health_check: bool = False,
    mock: bool = False,
    sleep_fn: Callable[[float], None] = time.sleep,
    probe_fn: Callable[..., dict[str, Any]] = probe_endpoint_detailed,
    runner_fn: Callable[..., int] = run_audit_once,
) -> dict[str, Any]:
    """Run the infinite Scope C loop until interrupted or max_cycles reached.

    Returns a summary dict (useful for testing and monitoring).
    """
    work_dir = Path(work_dir)
    corpus_path = Path(corpus_path)
    status_path = work_dir / "auto_loop_status.json"
    log_path = work_dir / "auto_loop.log"

    # Safety gate for live API calls
    run_live = (
        os.environ.get("RUN_AUDIT", "").strip() == "1"
        or os.environ.get("RUN_BATCH0", "").strip() == "1"
    )
    if not mock and not run_live:
        print(
            "\n[SAFE STOP] auto_loop.py requires RUN_AUDIT=1 for live Vision API runs.\n"
            "To test offline loop behavior:\n"
            "  python tools/audit/auto_loop.py --batches 1 --chunk-limit 5 --max-cycles 2 --mock\n"
            "To start unattended live runner (PowerShell):\n"
            '  $env:AUDIT_BASE_URL = "https://<your-tunnel>.trycloudflare.com/v1"\n'
            '  $env:AUDIT_API_KEY  = "sk-local"\n'
            '  $env:RUN_AUDIT      = "1"\n'
            "  python tools/audit/auto_loop.py --batches 1,2,3,4,5"
        )
        return {"state": "safe_stop", "cycles": 0, "vm_down_waits": 0, "idle_waits": 0}

    cfg_base = get_api_config(base_url=base_url, api_key=api_key, model=model, timeout=timeout)
    _log_line(
        log_path,
        f"auto_loop started | batches={list(batches)} | work_dir={work_dir} "
        f"| corpus={corpus_path} | max_side={max_side}px | no_think={not enable_thinking} "
        f"| vm_retry_wait={vm_retry_wait}s | idle_wait={idle_wait}s | mock={mock}",
    )

    cycles = 0
    vm_down_waits = 0
    idle_waits = 0
    batches_executed: list[int] = []
    idle_report_synced = False
    state = "running"

    try:
        while max_cycles <= 0 or cycles < max_cycles:
            cycles += 1

            # Reload corpus each cycle so newly rebuilt corpus / edited MDs are picked up
            if not corpus_path.exists():
                state = "waiting_corpus"
                _log_line(
                    log_path,
                    f"cycle={cycles} corpus missing ({corpus_path}); waiting {error_wait}s...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "corpus": str(corpus_path),
                        "next_retry_at": _future_iso(error_wait),
                        "updated_at": now_iso(),
                    },
                )
                sleep_fn(error_wait)
                continue

            corpus_records = load_corpus(corpus_path)
            progress = inspect_batch_progress(
                corpus_records,
                work_dir=work_dir,
                max_retries=max_retries,
                pdf_root=pdf_root,
            )

            # Pick first configured batch with pending > 0
            next_batch = None
            for b in batches:
                if progress.get(b, {}).get("pending", 0) > 0:
                    next_batch = b
                    break

            if next_batch is None:
                state = "idle"
                idle_waits += 1
                if not idle_report_synced and (work_dir / "papers").is_dir():
                    generate_corpus_reports(work_dir, corpus_records=corpus_records)
                    idle_report_synced = True
                _log_line(
                    log_path,
                    f"cycle={cycles} [idle] All configured batches {list(batches)} have 0 pending. "
                    f"Sleeping {idle_wait}s before re-checking...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "batches": list(batches),
                        "progress": progress,
                        "vm_down_waits": vm_down_waits,
                        "idle_waits": idle_waits,
                        "next_check_at": _future_iso(idle_wait),
                        "updated_at": now_iso(),
                    },
                )
                sleep_fn(idle_wait)
                continue

            idle_report_synced = False
            b_pending = progress[next_batch]["pending"]

            # Resolve dynamic URL (supports hot-swapping trycloudflare URL via --url-file)
            live_url = resolve_dynamic_base_url(base_url=base_url, url_file=url_file)
            # Hot-reload API key too (each VM revival generates a new key; sibling
            # orchestrator writes the fresh key next to the url file)
            key_file = Path(url_file).with_name("api_key.txt") if url_file else None
            if key_file is not None and key_file.exists():
                fresh_key = key_file.read_text(encoding="utf-8").strip()
                if fresh_key and fresh_key != api_key:
                    api_key = fresh_key
                    cfg_base = get_api_config(base_url=base_url, api_key=api_key, model=model, timeout=timeout)
            if not mock and not live_url:
                state = "vm_down_wait"
                vm_down_waits += 1
                _log_line(
                    log_path,
                    f"cycle={cycles} [vm-down] AUDIT_BASE_URL is empty (url_file={url_file}). "
                    f"Waiting {vm_retry_wait}s (15 min) before retry...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "active_batch": next_batch,
                        "pending": b_pending,
                        "last_error": "AUDIT_BASE_URL is empty",
                        "vm_down_waits": vm_down_waits,
                        "next_retry_at": _future_iso(vm_retry_wait),
                        "updated_at": now_iso(),
                    },
                )
                sleep_fn(vm_retry_wait)
                continue

            # Pre-flight health probe: catch Colab VM 530 / 404 before launching a batch pass
            if not mock and not skip_health_check:
                probe = probe_fn(live_url, cfg_base["api_key"])
                if not probe["ok"]:
                    if probe.get("is_vm_down"):
                        state = "vm_down_wait"
                        vm_down_waits += 1
                        _log_line(
                            log_path,
                            f"cycle={cycles} [vm-down] Health probe detected Colab VM down "
                            f"(status={probe.get('status_code')}, msg={probe['message']}). "
                            f"Waiting {vm_retry_wait}s (15 min) before retry...",
                        )
                        _write_status(
                            status_path,
                            {
                                "state": state,
                                "cycle": cycles,
                                "active_batch": next_batch,
                                "pending": b_pending,
                                "base_url": live_url,
                                "http_status": probe.get("status_code"),
                                "last_error": probe["message"],
                                "vm_down_waits": vm_down_waits,
                                "next_retry_at": _future_iso(vm_retry_wait),
                                "updated_at": now_iso(),
                            },
                        )
                        sleep_fn(vm_retry_wait)
                        continue
                    else:
                        state = "error_wait"
                        _log_line(
                            log_path,
                            f"cycle={cycles} [probe-error] Non-VM health failure: {probe['message']}. "
                            f"Waiting {error_wait}s...",
                        )
                        _write_status(
                            status_path,
                            {
                                "state": state,
                                "cycle": cycles,
                                "active_batch": next_batch,
                                "base_url": live_url,
                                "last_error": probe["message"],
                                "next_retry_at": _future_iso(error_wait),
                                "updated_at": now_iso(),
                            },
                        )
                        sleep_fn(error_wait)
                        continue

            # Launch audit pass for next_batch
            state = "running_batch"
            _log_line(
                log_path,
                f"cycle={cycles} [run] Starting Batch {next_batch} "
                f"(pending={b_pending}, chunk_limit={chunk_limit}, url={live_url or 'MOCK'})",
            )
            _write_status(
                status_path,
                {
                    "state": state,
                    "cycle": cycles,
                    "active_batch": next_batch,
                    "pending": b_pending,
                    "base_url": live_url if not mock else "MOCK",
                    "progress": progress,
                    "vm_down_waits": vm_down_waits,
                    "idle_waits": idle_waits,
                    "updated_at": now_iso(),
                },
            )

            batches_executed.append(next_batch)
            rc = runner_fn(
                corpus_path=corpus_path,
                work_dir=work_dir,
                pdf_root=pdf_root,
                repo_root=repo_root,
                batches=[next_batch],
                limit=chunk_limit,
                dpi=dpi,
                max_side=max_side,
                model=model,
                base_url=live_url if not mock else None,
                api_key=api_key,
                timeout=timeout,
                enable_thinking=enable_thinking,
                max_retries=max_retries,
                skip_health_check=True,  # already probed above
                mock=mock,
            )

            if rc == EXIT_VM_DOWN:
                state = "vm_down_wait"
                vm_down_waits += 1
                _log_line(
                    log_path,
                    f"cycle={cycles} [vm-down] Batch {next_batch} paused (exit={rc}: API 530/404 or VM lost). "
                    f"Waiting {vm_retry_wait}s (15 min) before auto-resume...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "active_batch": next_batch,
                        "base_url": live_url,
                        "last_exit_code": rc,
                        "vm_down_waits": vm_down_waits,
                        "next_retry_at": _future_iso(vm_retry_wait),
                        "updated_at": now_iso(),
                    },
                )
                sleep_fn(vm_retry_wait)
            elif rc == 0:
                state = "batch_pause"
                _log_line(
                    log_path,
                    f"cycle={cycles} [ok] Batch {next_batch} pass completed cleanly. "
                    f"Pausing {batch_pause}s before next check...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "last_batch": next_batch,
                        "last_exit_code": 0,
                        "vm_down_waits": vm_down_waits,
                        "idle_waits": idle_waits,
                        "next_check_at": _future_iso(batch_pause),
                        "updated_at": now_iso(),
                    },
                )
                if batch_pause > 0:
                    sleep_fn(batch_pause)
            else:
                state = "error_wait"
                _log_line(
                    log_path,
                    f"cycle={cycles} [error] Batch {next_batch} exited with code {rc}. "
                    f"Waiting {error_wait}s before retry...",
                )
                _write_status(
                    status_path,
                    {
                        "state": state,
                        "cycle": cycles,
                        "last_batch": next_batch,
                        "last_exit_code": rc,
                        "next_retry_at": _future_iso(error_wait),
                        "updated_at": now_iso(),
                    },
                )
                sleep_fn(error_wait)

    except KeyboardInterrupt:
        state = "stopped"
        _log_line(log_path, "auto_loop interrupted by user (Ctrl+C). Exiting cleanly.")

    summary = {
        "state": state,
        "cycles": cycles,
        "batches_executed": batches_executed,
        "vm_down_waits": vm_down_waits,
        "idle_waits": idle_waits,
        "updated_at": now_iso(),
    }
    _write_status(status_path, summary)
    return summary


def main(argv: Sequence[str] | None = None) -> int:
    _ensure_utf8_stdio()
    ap = argparse.ArgumentParser(
        description="Infinite Scope C audit runner with 15-min Colab VM 530/404 auto-retry."
    )
    ap.add_argument(
        "--batches",
        type=str,
        default="1,2,3,4,5",
        help="Ordered batch list to run (default: '1,2,3,4,5').",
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
        help=f"Root audit workspace (default: {DEFAULT_AUDIT_ROOT}; --mock defaults to <root>/mock_loop).",
    )
    ap.add_argument("--pdf-root", type=Path, default=PDF_ROOT)
    ap.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    ap.add_argument("--max-side", type=int, default=DEFAULT_MAX_SIDE)
    ap.add_argument("--model", type=str, default=None)
    ap.add_argument("--base-url", type=str, default=None)
    ap.add_argument(
        "--url-file",
        type=Path,
        default=None,
        help="Optional text file containing current AUDIT_BASE_URL (re-read on every retry after Colab VM restart).",
    )
    ap.add_argument("--api-key", type=str, default=None)
    ap.add_argument("--timeout", type=float, default=None)
    ap.add_argument("--enable-thinking", action="store_true")
    ap.add_argument("--max-retries", type=int, default=3)
    ap.add_argument(
        "--chunk-limit",
        type=int,
        default=None,
        help="Optional max units per run_audit pass before refreshing aggregated reports & looping.",
    )
    ap.add_argument(
        "--vm-retry-wait",
        type=int,
        default=DEFAULT_VM_RETRY_WAIT,
        help=f"Seconds to sleep when Colab VM returns 530/404 or is unreachable (default {DEFAULT_VM_RETRY_WAIT} = 15 min).",
    )
    ap.add_argument(
        "--idle-wait",
        type=int,
        default=DEFAULT_IDLE_WAIT,
        help=f"Seconds to sleep when all batches are complete before re-checking (default {DEFAULT_IDLE_WAIT} = 5 min).",
    )
    ap.add_argument(
        "--batch-pause",
        type=int,
        default=DEFAULT_BATCH_PAUSE,
        help=f"Seconds to pause after a batch completes (default {DEFAULT_BATCH_PAUSE}s).",
    )
    ap.add_argument(
        "--error-wait",
        type=int,
        default=DEFAULT_ERROR_WAIT,
        help=f"Seconds to wait on unexpected errors (default {DEFAULT_ERROR_WAIT}s).",
    )
    ap.add_argument(
        "--max-cycles",
        type=int,
        default=0,
        help="Maximum loop cycles (0 = infinite unattended loop; set >0 for bounded tests).",
    )
    ap.add_argument("--skip-health-check", action="store_true")
    ap.add_argument("--mock", action="store_true", help="Offline deterministic mock mode (no API calls).")
    args = ap.parse_args(argv)

    batches = parse_batch_list(args.batches)
    if args.work_dir is not None:
        work_dir = args.work_dir
    elif args.mock:
        work_dir = DEFAULT_AUDIT_ROOT / "mock_loop"
    else:
        work_dir = DEFAULT_AUDIT_ROOT

    if args.corpus is not None:
        corpus_path = args.corpus
    elif (work_dir / "corpus.jsonl").exists():
        corpus_path = work_dir / "corpus.jsonl"
    else:
        corpus_path = DEFAULT_AUDIT_ROOT / "corpus.jsonl"

    run_auto_loop(
        corpus_path=corpus_path,
        work_dir=work_dir,
        batches=batches,
        pdf_root=args.pdf_root,
        repo_root=args.repo_root,
        dpi=args.dpi,
        max_side=args.max_side,
        model=args.model,
        base_url=args.base_url,
        url_file=args.url_file,
        api_key=args.api_key,
        timeout=args.timeout,
        enable_thinking=args.enable_thinking,
        max_retries=args.max_retries,
        chunk_limit=args.chunk_limit,
        vm_retry_wait=args.vm_retry_wait,
        idle_wait=args.idle_wait,
        batch_pause=args.batch_pause,
        error_wait=args.error_wait,
        max_cycles=args.max_cycles,
        skip_health_check=args.skip_health_check,
        mock=args.mock,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
