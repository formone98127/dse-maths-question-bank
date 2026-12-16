#!/usr/bin/env python3
"""Append-only JSONL checkpoint manager with fsync and idempotent resume.

Resume key: (unit_id, md_sha256, prompt_ver).
- status == "done"            -> skip on resume
- status in ("error","timeout") -> retry up to max_retries, then mark manual_fallback
- modified .md content        -> new md_sha256 automatically re-queues that question
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

ResumeKey = tuple[str, str, str]


def make_resume_key(unit_id: str, md_sha256: str, prompt_ver: str) -> ResumeKey:
    return (str(unit_id), str(md_sha256), str(prompt_ver))


def record_resume_key(rec: dict[str, Any]) -> ResumeKey:
    return make_resume_key(
        rec.get("unit_id", ""),
        rec.get("md_sha256", ""),
        rec.get("prompt_ver", ""),
    )


def load_checkpoint(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read all valid JSONL records from checkpoint file.

    Tolerates truncated/corrupt lines (e.g., power loss or Ctrl+C mid-write)
    and returns them as warnings instead of aborting resume.
    """
    path = Path(path)
    if not path.exists():
        return [], []

    records: list[dict[str, Any]] = []
    warnings: list[str] = []
    with path.open("r", encoding="utf-8") as f:
        for lineno, raw_line in enumerate(f, 1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
                if not isinstance(obj, dict):
                    warnings.append(
                        f"Line {lineno}: expected JSON object, got {type(obj).__name__}"
                    )
                    continue
                records.append(obj)
            except json.JSONDecodeError as exc:
                warnings.append(f"Line {lineno}: skipped malformed JSON ({exc})")
    return records, warnings


def build_resume_index(records: list[dict[str, Any]]) -> dict[ResumeKey, dict[str, Any]]:
    """Keep the latest record for each (unit_id, md_sha256, prompt_ver) key."""
    latest: dict[ResumeKey, dict[str, Any]] = {}
    for rec in records:
        latest[record_resume_key(rec)] = rec
    return latest


def latest_by_unit_id(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Keep the latest record per unit_id (used by reporting)."""
    latest: dict[str, dict[str, Any]] = {}
    for rec in records:
        uid = rec.get("unit_id")
        if uid:
            latest[str(uid)] = rec
    return latest


def count_failed_attempts(records: list[dict[str, Any]], key: ResumeKey) -> int:
    """Count how many error/timeout attempts exist for a given resume key."""
    return sum(
        1
        for rec in records
        if record_resume_key(rec) == key
        and rec.get("status") in ("error", "timeout")
    )


def decide_resume_action(
    records: list[dict[str, Any]],
    key: ResumeKey,
    *,
    max_retries: int = 3,
) -> tuple[str, int]:
    """Decide whether to skip or run a unit.

    Returns (action, next_attempt_number):
      - ("skip_done", 0)            -> already completed with matching hash & prompt_ver
      - ("skip_manual_fallback", n) -> already exhausted retries
      - ("run", next_attempt)       -> needs execution (first try or retry)
    """
    latest = build_resume_index(records).get(key)
    if latest is None:
        return ("run", 1)

    status = latest.get("status")
    if status == "done":
        return ("skip_done", 0)
    if status == "manual_fallback":
        return ("skip_manual_fallback", count_failed_attempts(records, key))

    fails = count_failed_attempts(records, key)
    if fails >= max_retries:
        return ("skip_manual_fallback", fails)
    return ("run", fails + 1)


def append_record(path: Path, record: dict[str, Any]) -> None:
    """Append a single JSONL record and fsync immediately for crash safety."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(line)
        f.flush()
        os.fsync(f.fileno())
