"""L4 Vision Audit Pipeline (Batch 0 Pilot & Scope C Full-Corpus).

Core rule: models only discover, cite evidence, and classify severity.
Never auto-edit .md question/solution files or docs/data.js.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PDF_ROOT = Path(
    os.environ.get(
        "AUDIT_PDF_ROOT",
        r"C:\Users\Administrator\Documents\DSE_Maths\dsepaper_hk",
    )
)
MANIFEST_CSV = PDF_ROOT / "manifest.csv"
DSE_SCAN_ROOT = Path(
    os.environ.get(
        "DSE_SCAN_ROOT",
        r"C:\Users\Administrator\dse_scan",
    )
)
CLEANED_QB_DIR = DSE_SCAN_ROOT / "question-bank"

# Batch 0 legacy work dir (preserved for run_batch0.py & existing tests)
DEFAULT_WORK_DIR = Path(
    os.environ.get(
        "AUDIT_WORK_DIR",
        r"C:\Users\Administrator\dse_scan\audit_l4\batch0",
    )
)

# Scope C root workspace (corpus.jsonl, papers/<paper_id>/, reports/)
DEFAULT_AUDIT_ROOT = Path(
    os.environ.get(
        "AUDIT_ROOT_DIR",
        r"C:\Users\Administrator\dse_scan\audit_l4",
    )
)

# Calibrated Batch 0 defaults (100% recall @ 3000px, no-think, ~9.9s/q)
DEFAULT_DPI = 200
DEFAULT_MAX_SIDE = 3000
DEFAULT_NO_THINK = True

PROMPT_VERSION = "s1b_v1"
STAGE3_PROMPT_VERSION = "s3_fig_v1"

# Standard EX_TEMPFAIL exit code used to signal Colab VM / tunnel down (HTTP 530/404 etc.)
EXIT_VM_DOWN = 75
