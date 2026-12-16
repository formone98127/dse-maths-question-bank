"""L4 Vision Audit Pipeline (Stage 1 & Batch 0 Pilot).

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
DEFAULT_WORK_DIR = Path(
    os.environ.get(
        "AUDIT_WORK_DIR",
        r"C:\Users\Administrator\dse_scan\audit_l4\batch0",
    )
)

PROMPT_VERSION = "s1b_v1"
