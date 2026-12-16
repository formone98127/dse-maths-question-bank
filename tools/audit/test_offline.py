#!/usr/bin/env python3
"""Offline self-verification suite for L4 Audit Pipeline Batch 0 Pilot.

Tests (100% offline, zero external API calls):
  1. render.py        : manifest lookup, PyMuPDF rendering, max_side cap, caching, PNG base64
  2. md_parser.py     : all 3 Batch 0 MD files (45 + 19 + 19 = 83 units), line spans, known defects
  3. audit_stage1.py  : prompt & base64 payload assembly (single & multi-page), URL normalization,
                        Qwen <think> / code-fence parsing, suspect_error->flag alias,
                        cosmetic LaTeX filter (preserving CJK!), P0/P1/P2/P3 severity grading,
                        malformed JSON handling
  4. checkpoint.py    : append + fsync, corrupt trailing line recovery, idempotent resume,
                        retry counter -> manual_fallback, md_sha256 invalidation
  5. report.py        : severity ordering (P0->P1->P2->P3->ERROR), summary/ranked/queue outputs,
                        Batch 0 known-defect recall check
  6. run_batch0.py    : safety gate (RUN_BATCH0 != 1 makes zero API calls),
                        end-to-end --mock run across all 83 units + idempotent second resume run

Usage:
  C:/Users/Administrator/dse_scan/.venv/Scripts/python.exe tools/audit/test_offline.py -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import PDF_ROOT, PROMPT_VERSION, REPO_ROOT
from tools.audit.audit_stage1 import (
    audit_unit,
    build_chat_payload,
    build_stage1_messages,
    norm_latex_cjk,
    parse_and_classify_response,
    resolve_chat_completions_url,
)
from tools.audit.batch0_config import BATCH0_PAPERS, KNOWN_BATCH0_DEFECTS
from tools.audit.checkpoint import (
    append_record,
    decide_resume_action,
    load_checkpoint,
    make_resume_key,
)
from tools.audit.md_parser import parse_markdown_questions
from tools.audit.render import (
    encode_png_data_url,
    lookup_manifest_by_id,
    render_pdf_pages,
)
from tools.audit.report import build_report_data, generate_reports


class TestRenderAndManifest(unittest.TestCase):
    def test_batch0_manifest_entries_exist(self) -> None:
        for spec in BATCH0_PAPERS:
            entry = lookup_manifest_by_id(spec.manifest_id)
            pdf_path = entry.resolve_path(PDF_ROOT)
            self.assertTrue(pdf_path.exists(), f"Missing PDF for {spec.paper_id}: {pdf_path}")

    def test_pymupdf_render_cap_cache_and_base64(self) -> None:
        entry = lookup_manifest_by_id("86")  # 2025 P2 zh
        pdf_path = entry.resolve_path(PDF_ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "pages"
            first = render_pdf_pages(
                pdf_path=pdf_path,
                out_dir=out_dir,
                pages=[2, 10],
                dpi=200,
                max_side=1568,
            )
            self.assertEqual([r.page for r in first], [2, 10])
            self.assertTrue(all(not r.cached for r in first))
            for r in first:
                self.assertLessEqual(max(r.width, r.height), 1568)
                self.assertGreaterEqual(max(r.width, r.height), 1200)
                data_url = encode_png_data_url(Path(r.path))
                self.assertTrue(data_url.startswith("data:image/png;base64,"))
                self.assertGreater(len(data_url), 10_000)

            # Second call should hit cache cleanly.
            second = render_pdf_pages(
                pdf_path=pdf_path,
                out_dir=out_dir,
                pages=[2, 10],
                dpi=200,
                max_side=1568,
            )
            self.assertTrue(all(r.cached for r in second))


class TestMarkdownParser(unittest.TestCase):
    def test_parse_all_three_batch0_files(self) -> None:
        total = 0
        by_id = {}
        for spec in BATCH0_PAPERS:
            units = parse_markdown_questions(
                REPO_ROOT / spec.md_filename,
                paper_id=spec.paper_id,
                year=spec.year,
                paper=spec.paper,
                lang=spec.lang,
                doc_kind=spec.doc_kind,
            )
            self.assertEqual(len(units), spec.expected_questions, spec.paper_id)
            self.assertEqual([u.qno for u in units], list(range(1, spec.expected_questions + 1)))
            total += len(units)
            for u in units:
                by_id[u.unit_id] = u
                self.assertTrue(u.audit_text.strip(), f"Empty audit_text for {u.unit_id}")
                self.assertGreaterEqual(u.line_end, u.line_start)

        self.assertEqual(total, 83)

        # Spot-check known Batch 0 defects are preserved faithfully in audit_text.
        self.assertIn("乙部", by_id["2025_P2_zh_Q30"].audit_text)
        self.assertNotIn("## Paper 2", by_id["2025_P2_zh_Q30"].audit_text)
        self.assertIn("直角边长", by_id["2025_P2_zh_Q45"].audit_text)
        self.assertIn("^{3}", by_id["2018_P1_en_Q02"].audit_text)
        # Repo tags must be stripped from 2018 P1 audit_text to avoid false positives.
        self.assertNotIn("【建議標籤】", by_id["2018_P1_en_Q02"].audit_text)
        self.assertIn("$ABCD$", by_id["2018_P1_en_Q08"].audit_text)
        self.assertNotIn("End of paper", by_id["2018_P1_en_Q19"].audit_text)
        self.assertIn("1M", by_id["2012_P1_ms_Q01"].audit_text)


class TestPromptAndResponseParsing(unittest.TestCase):
    def test_url_normalization(self) -> None:
        self.assertEqual(
            resolve_chat_completions_url("http://127.0.0.1:8080"),
            "http://127.0.0.1:8080/v1/chat/completions",
        )
        self.assertEqual(
            resolve_chat_completions_url("http://127.0.0.1:8080/v1/"),
            "http://127.0.0.1:8080/v1/chat/completions",
        )
        self.assertEqual(
            resolve_chat_completions_url("https://api.example.com/v1/chat/completions"),
            "https://api.example.com/v1/chat/completions",
        )

    def test_prompt_assembly_single_and_multipage(self) -> None:
        spec = BATCH0_PAPERS[1]  # 2018_P1_en
        units = parse_markdown_questions(
            REPO_ROOT / spec.md_filename,
            paper_id=spec.paper_id,
            year=spec.year,
            paper=spec.paper,
            lang=spec.lang,
            doc_kind=spec.doc_kind,
        )
        q2 = units[1]
        entry = lookup_manifest_by_id(spec.manifest_id)

        with tempfile.TemporaryDirectory() as tmp:
            rendered = render_pdf_pages(
                entry.resolve_path(PDF_ROOT),
                Path(tmp),
                pages=[2, 3],
                max_side=1568,
            )
            imgs = [Path(r.path) for r in rendered]
            msgs = build_stage1_messages(q2, image_paths=imgs, pdf_pages=[2, 3])
            payload = build_chat_payload(msgs, model="Qwen3.8-27B")

            self.assertEqual(payload["temperature"], 0.0)
            self.assertEqual(payload["response_format"], {"type": "json_object"})
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0]["role"], "system")
            self.assertIn("Question 2 ONLY", msgs[0]["content"])

            user_parts = msgs[1]["content"]
            img_parts = [p for p in user_parts if p["type"] == "image_url"]
            text_parts = [p for p in user_parts if p["type"] == "text"]
            self.assertEqual(len(img_parts), 2)
            self.assertEqual(len(text_parts), 1)
            self.assertIn("PDF page(s): 2, 3", text_parts[0]["text"])
            self.assertIn(q2.audit_text, text_parts[0]["text"])

    def test_parse_pass_flag_think_tags_cosmetic_and_severity(self) -> None:
        # 1) Clean pass
        r_pass = parse_and_classify_response('{"verdict": "pass", "confidence": 0.98, "issues": []}')
        self.assertEqual(r_pass["verdict"], "pass")
        self.assertEqual(r_pass["severity"], "NONE")

        # 2) Qwen <think> block + markdown fence + "suspect_error" alias -> P0
        raw_p0 = (
            "<think>Let me inspect the exponent carefully: PDF has 4, MD has 3.</think>\n"
            "```json\n"
            '{"verdict": "suspect_error", "confidence": 0.96, "issues": ['
            '{"category": "symbol_or_exp_mismatch", "location": "stem", '
            '"pdf_quote": "(x^{-2}y^3)^4", "md_quote": "(x^{-2}y^3)^3", '
            '"explanation": "指數 4 抄錯為 3。"}]}'
            "\n```"
        )
        r_p0 = parse_and_classify_response(raw_p0)
        self.assertEqual(r_p0["verdict"], "flag")
        self.assertEqual(r_p0["severity"], "P0")
        self.assertEqual(len(r_p0["issues"]), 1)

        # 3) Extra CJK text leak ("乙部") MUST NOT be stripped by cosmetic filter -> P1
        raw_p1 = json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.93,
                "issues": [
                    {
                        "category": "missing_or_extra_text",
                        "location": "option D",
                        "pdf_quote": "D. I、II 及 III",
                        "md_quote": "D. I、II 及 III 乙部",
                        "explanation": "選項 D 黏入「乙部」。",
                    }
                ],
            },
            ensure_ascii=False,
        )
        r_p1 = parse_and_classify_response(raw_p1)
        self.assertEqual(r_p1["verdict"], "flag")
        self.assertEqual(r_p1["severity"], "P1")
        self.assertEqual(r_p1["auto_filtered_count"], 0)
        self.assertNotEqual(norm_latex_cjk("D. I、II 及 III"), norm_latex_cjk("D. I、II 及 III 乙部"))

        # 4) Cosmetic-only LaTeX difference (\frac vs \dfrac, \left/\right) -> auto-filtered to pass
        raw_cosmetic = json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.85,
                "issues": [
                    {
                        "category": "math_structure_error",
                        "location": "stem",
                        "pdf_quote": r"$\frac{a+4}{3} = \frac{b+1}{2}$",
                        "md_quote": r"\(\dfrac{a+4}{3}\,=\,\dfrac{b+1}{2}\)",
                        "explanation": "frac vs dfrac",
                    }
                ],
            }
        )
        r_cos = parse_and_classify_response(raw_cosmetic)
        self.assertEqual(r_cos["verdict"], "pass")
        self.assertEqual(r_cos["severity"], "NONE")
        self.assertEqual(r_cos["auto_filtered_count"], 1)
        self.assertTrue(r_cos["auto_filtered_all"])

        # 5) Low confidence flag (< 0.75) -> downgraded to P3
        raw_low = json.dumps(
            {
                "verdict": "flag",
                "confidence": 0.52,
                "issues": [
                    {
                        "category": "number_mismatch",
                        "location": "stem",
                        "pdf_quote": "8",
                        "md_quote": "6",
                        "explanation": "掃描模糊不確定",
                    }
                ],
            },
            ensure_ascii=False,
        )
        r_low = parse_and_classify_response(raw_low)
        self.assertEqual(r_low["verdict"], "flag")
        self.assertEqual(r_low["severity"], "P3")

        # 6) Malformed non-JSON output handled gracefully by audit_unit as status="error"
        spec = BATCH0_PAPERS[0]
        q1 = parse_markdown_questions(
            REPO_ROOT / spec.md_filename,
            paper_id=spec.paper_id,
            year=spec.year,
            paper=spec.paper,
            lang=spec.lang,
            doc_kind=spec.doc_kind,
        )[0]
        entry = lookup_manifest_by_id(spec.manifest_id)
        with tempfile.TemporaryDirectory() as tmp:
            p2 = render_pdf_pages(entry.resolve_path(PDF_ROOT), Path(tmp), pages=[2])[0]
            rec = audit_unit(
                q1,
                image_paths=[Path(p2.path)],
                pdf_id="86",
                pdf_rel_path=entry.rel_path,
                pdf_pages=[2],
                mock_response="Sorry, I cannot output JSON right now.",
            )
            self.assertEqual(rec["status"], "error")
            self.assertIn("Could not extract valid JSON", rec["error"])


class TestCheckpointAndReport(unittest.TestCase):
    def test_checkpoint_resume_corruption_retries_and_hash_invalidation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "checkpoint.jsonl"
            k1 = make_resume_key("2025_P2_zh_Q01", "hash_a", PROMPT_VERSION)
            k2 = make_resume_key("2025_P2_zh_Q02", "hash_b", PROMPT_VERSION)
            k3 = make_resume_key("2025_P2_zh_Q03", "hash_c", PROMPT_VERSION)

            append_record(
                cp,
                {
                    "unit_id": "2025_P2_zh_Q01",
                    "md_sha256": "hash_a",
                    "prompt_ver": PROMPT_VERSION,
                    "status": "done",
                    "verdict": "pass",
                    "severity": "NONE",
                    "confidence": 0.99,
                    "issues": [],
                },
            )
            # Q02 failed twice -> should still retry (attempt 3)
            for att in (1, 2):
                append_record(
                    cp,
                    {
                        "unit_id": "2025_P2_zh_Q02",
                        "md_sha256": "hash_b",
                        "prompt_ver": PROMPT_VERSION,
                        "status": "error",
                        "attempt": att,
                        "error": "HTTP 503",
                    },
                )
            # Q03 failed 3 times -> hits max_retries -> skip_manual_fallback
            for att in (1, 2, 3):
                append_record(
                    cp,
                    {
                        "unit_id": "2025_P2_zh_Q03",
                        "md_sha256": "hash_c",
                        "prompt_ver": PROMPT_VERSION,
                        "status": "timeout",
                        "attempt": att,
                        "error": "Read timed out",
                    },
                )
            # Simulate abrupt crash leaving a truncated last line
            with cp.open("a", encoding="utf-8") as f:
                f.write('{"unit_id": "2025_P2_zh_Q04", "truncated')

            records, warnings = load_checkpoint(cp)
            self.assertEqual(len(records), 6)
            self.assertEqual(len(warnings), 1)

            self.assertEqual(decide_resume_action(records, k1, max_retries=3), ("skip_done", 0))
            self.assertEqual(decide_resume_action(records, k2, max_retries=3), ("run", 3))
            self.assertEqual(
                decide_resume_action(records, k3, max_retries=3),
                ("skip_manual_fallback", 3),
            )

            # Modifying Q01's markdown changes md_sha256 -> must re-queue!
            k1_edited = make_resume_key("2025_P2_zh_Q01", "hash_a_modified", PROMPT_VERSION)
            self.assertEqual(decide_resume_action(records, k1_edited, max_retries=3), ("run", 1))

    def test_report_severity_ordering_and_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cp = Path(tmp) / "checkpoint.jsonl"
            out_dir = Path(tmp) / "reports"
            sample_records = [
                {
                    "unit_id": "2025_P2_zh_Q01",
                    "paper_id": "2025_P2_zh",
                    "qno": 1,
                    "status": "done",
                    "verdict": "pass",
                    "severity": "NONE",
                    "confidence": 0.99,
                    "issues": [],
                    "latency_sec": 10.0,
                },
                {
                    "unit_id": "2025_P2_zh_Q10",
                    "paper_id": "2025_P2_zh",
                    "qno": 10,
                    "status": "done",
                    "verdict": "uncertain",
                    "severity": "P3",
                    "confidence": 0.45,
                    "issues": [],
                    "latency_sec": 12.0,
                },
                {
                    "unit_id": "2025_P2_zh_Q30",
                    "paper_id": "2025_P2_zh",
                    "qno": 30,
                    "status": "done",
                    "verdict": "flag",
                    "severity": "P1",
                    "confidence": 0.95,
                    "source_file": "2025_P2_題目中文卷.md",
                    "source_line_start": 290,
                    "source_line_end": 302,
                    "pdf_pages": [10],
                    "images_used": ["p10.png"],
                    "issues": [
                        {
                            "category": "missing_or_extra_text",
                            "location": "option D",
                            "pdf_quote": "D. I、II 及 III",
                            "md_quote": "D. I、II 及 III 乙部",
                            "explanation": "黏入乙部",
                        }
                    ],
                    "latency_sec": 14.0,
                },
                {
                    "unit_id": "2018_P1_en_Q02",
                    "paper_id": "2018_P1_en",
                    "qno": 2,
                    "status": "done",
                    "verdict": "flag",
                    "severity": "P0",
                    "confidence": 0.97,
                    "source_file": "2018_P1_題目英文卷.md",
                    "source_line_start": 22,
                    "source_line_end": 31,
                    "pdf_pages": [2],
                    "images_used": ["p02.png"],
                    "issues": [
                        {
                            "category": "symbol_or_exp_mismatch",
                            "location": "stem",
                            "pdf_quote": "(x^{-2}y^3)^4",
                            "md_quote": "(x^{-2}y^3)^3",
                            "explanation": "指數錯",
                        }
                    ],
                    "latency_sec": 15.0,
                },
                {
                    "unit_id": "2012_P1_ms_Q05",
                    "paper_id": "2012_P1_ms",
                    "qno": 5,
                    "status": "error",
                    "verdict": None,
                    "severity": "P3",
                    "confidence": 0.0,
                    "error": "Connection refused",
                },
            ]
            for r in sample_records:
                append_record(cp, r)

            outputs = generate_reports(cp, out_dir)
            for p in outputs.values():
                self.assertTrue(p.exists())

            ranked_text = outputs["issues_ranked"].read_text(encoding="utf-8")
            # P0 must appear before P1, P1 before P3, P3 before ERROR
            self.assertLess(ranked_text.index("2018_P1_en_Q02"), ranked_text.index("2025_P2_zh_Q30"))
            self.assertLess(ranked_text.index("2025_P2_zh_Q30"), ranked_text.index("2025_P2_zh_Q10"))
            self.assertLess(ranked_text.index("2025_P2_zh_Q10"), ranked_text.index("2012_P1_ms_Q05"))

            queue = json.loads(outputs["audit_queue"].read_text(encoding="utf-8"))
            self.assertEqual([it["unit_id"] for it in queue["items"]], ["2018_P1_en_Q02", "2025_P2_zh_Q30"])


class TestRunBatch0EndToEndOffline(unittest.TestCase):
    def test_safe_gate_blocks_without_run_batch0_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env.pop("RUN_BATCH0", None)
            env.pop("AUDIT_BASE_URL", None)
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "tools/audit/run_batch0.py"), "--work-dir", tmp],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("[SAFE STOP]", proc.stdout)
            self.assertIn("total=83", proc.stdout)
            self.assertFalse((Path(tmp) / "checkpoint.jsonl").exists())

    def test_mock_full_batch0_and_idempotent_resume(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # First run: run only first 10 pending units (partial run)
            proc1 = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools/audit/run_batch0.py"),
                    "--mock",
                    "--work-dir",
                    tmp,
                    "--limit",
                    "10",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc1.returncode, 0, proc1.stderr)
            self.assertIn("this_run_done=10", proc1.stdout)

            # Second run: resume remaining 73 units -> total 83 done!
            proc2 = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools/audit/run_batch0.py"),
                    "--mock",
                    "--work-dir",
                    tmp,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr)
            self.assertIn("done=10", proc2.stdout)
            self.assertIn("pending=73", proc2.stdout)
            self.assertIn("this_run_done=73", proc2.stdout)

            # Third run: all 83 already done -> 0 pending!
            proc3 = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools/audit/run_batch0.py"),
                    "--mock",
                    "--work-dir",
                    tmp,
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc3.returncode, 0, proc3.stderr)
            self.assertIn("done=83", proc3.stdout)
            self.assertIn("pending=0", proc3.stdout)

            # Verify final reports & 100% calibration recall in mock run
            summary = (Path(tmp) / "reports" / "summary.md").read_text(encoding="utf-8")
            self.assertIn("4/4 = 100.0%", summary)
            queue = json.loads((Path(tmp) / "reports" / "audit_queue.json").read_text(encoding="utf-8"))
            self.assertEqual(queue["priority_count"], len(KNOWN_BATCH0_DEFECTS))


if __name__ == "__main__":
    unittest.main()
