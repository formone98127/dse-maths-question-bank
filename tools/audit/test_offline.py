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


class TestScopeCCorpusAndRunners(unittest.TestCase):
    """Offline tests for Scope C build_corpus, run_audit, auto_loop, and proof_desk reports."""

    def test_html_table_to_markdown_and_vm_down_classification(self) -> None:
        from tools.audit.audit_stage1 import is_vm_down_error
        from tools.audit.build_corpus import html_to_markdown_text

        html_tbl = (
            '<table class="ms-table"><tr><th>Solution</th><th>Marks</th><th>Remarks</th></tr>'
            r'<tr><td>$\frac{(x^4 y^{-5})^3}{xy^2}$</td><td>1M</td><td>for $(a^m)^n$</td></tr></table>'
        )
        md = html_to_markdown_text(html_tbl)
        self.assertIn("| Solution | Marks | Remarks |", md)
        self.assertIn(r"$\frac{(x^4 y^{-5})^3}{xy^2}$", md)
        self.assertIn("| 1M |", md)

        # Calibrated no-think default in build_chat_payload
        payload = build_chat_payload([{"role": "user", "content": "hi"}])
        self.assertEqual(payload["chat_template_kwargs"], {"enable_thinking": False})
        self.assertEqual(payload["max_tokens"], 3000)

        # VM-down classification (530 / 404 / 502 / connection error) vs 400/500
        self.assertTrue(is_vm_down_error(status_code=530))
        self.assertTrue(is_vm_down_error(status_code=404))
        self.assertTrue(is_vm_down_error(status_code=502))
        self.assertTrue(is_vm_down_error(error_msg="Vision API HTTP 530: Origin DNS Error"))
        self.assertTrue(is_vm_down_error(error_msg="Connection refused"))
        self.assertFalse(is_vm_down_error(status_code=400, error_msg="Bad request"))
        self.assertFalse(is_vm_down_error(status_code=200, error_msg=""))

    def test_build_corpus_full_integrity_and_cleaned_pages(self) -> None:
        from tools.audit import DEFAULT_AUDIT_ROOT
        from tools.audit.build_corpus import build_corpus, load_corpus, write_corpus

        corpus_path = DEFAULT_AUDIT_ROOT / "corpus.jsonl"
        if corpus_path.exists():
            records = load_corpus(corpus_path)
        else:
            records, summary = build_corpus(scan_png_edges=False)
            with tempfile.TemporaryDirectory() as tmp:
                write_corpus(records, Path(tmp) / "corpus.jsonl", summary)

        # Must cover all 2,754 docs/data.js items + dse_src + extra root MDs
        dj_count = sum(1 for r in records if str(r.get("source", "")).startswith("docs/data.js"))
        self.assertEqual(dj_count, 2754)

        by_uid = {r["unit_id"]: r for r in records}
        # Unique unit_ids
        self.assertEqual(len(by_uid), len(records))

        # Every record must have required Scope C fields
        for r in records:
            self.assertTrue(r.get("paper_id"))
            self.assertIn("qno", r)
            self.assertIn("page", r)
            self.assertTrue((r.get("md_text") or "").strip(), f"Empty md_text in {r['unit_id']}")
            self.assertTrue(r.get("source"))
            self.assertIn(r.get("batch"), (1, 2, 3, 4, 5))

        # Verify all 5 batches (§5.3) are populated
        batches_present = {r["batch"] for r in records}
        self.assertEqual(batches_present, {1, 2, 3, 4, 5})

        # Verify dse_src net-new 2012 M2 paper is included in Batch 4
        self.assertIn("2012_M2_en_Q01", by_uid)
        self.assertEqual(by_uid["2012_M2_en_Q01"]["batch"], 4)

        # Verify cleaned* JSON exact pages (normal, shifted coverless 2023_P2_en, 2-up 2014_P2_zh, 2020_P2_zh Q38-39)
        self.assertEqual(by_uid["2025_P2_zh_Q30"]["page"], 10)
        self.assertEqual(by_uid["2025_P2_zh_Q30"]["batch"], 1)
        self.assertEqual(by_uid["2024_P2_en_Q01"]["page_source"], "cleaned_json")
        self.assertEqual(by_uid["2024_P2_en_Q01"]["page"], 2)
        self.assertEqual(by_uid["2023_P2_en_Q01"]["page_source"], "cleaned_json_shifted")
        self.assertEqual(by_uid["2023_P2_en_Q01"]["page"], 1)
        self.assertEqual(by_uid["2023_P2_en_Q45"]["page"], 14)
        self.assertEqual(by_uid["2014_P2_zh_Q01"]["page_source"], "cleaned_json_2up")
        self.assertEqual(by_uid["2014_P2_zh_Q01"]["page"], 1)
        self.assertEqual(by_uid["2014_P2_zh_Q45"]["page"], 8)
        self.assertIsNotNone(by_uid["2020_P2_zh_Q38"]["page"])
        self.assertIsNotNone(by_uid["2020_P2_zh_Q39"]["page"])

        # Verify Batch 2, 3, 4, 5 examples
        self.assertEqual(by_uid["2018_P1_en_Q02"]["batch"], 2)
        self.assertEqual(by_uid["2012_P1_en_ms_Q01"]["batch"], 3)
        self.assertEqual(by_uid["2025_M2_en_ms_Q01"]["batch"], 4)
        self.assertEqual(by_uid["2025_M2_en_ms_Q01"]["page_source"], "m2_split_comment")

    def test_run_audit_dry_run_mock_per_paper_and_proof_desk(self) -> None:
        from tools.audit import DEFAULT_AUDIT_ROOT
        from tools.audit.build_corpus import load_corpus, write_corpus
        from tools.audit.run_audit import run_audit_once

        full_corpus = load_corpus(DEFAULT_AUDIT_ROOT / "corpus.jsonl")
        # Build a small representative multi-batch mini-corpus (Batches 1, 2, 3, 4, 5)
        pick_uids = {
            "2025_P2_zh_Q30",      # Batch 1 P2 zh (known defect -> qrev_pager)
            "2025_P2_zh_Q45",      # Batch 1 P2 zh (known defect -> qrev_pager)
            "2025_P1_en_ms_Q01",   # Batch 1 P1 MS (ms_desk)
            "2018_P1_en_Q02",      # Batch 2 P1 en (known defect -> qrev_pager)
            "2021_P1_zh_ms_Q14",   # Batch 2 P1 MS (known defect in mock -> ms_desk)
            "2012_P1_en_ms_Q01",   # Batch 3 P1 MS
            "2025_M2_en_ms_Q01",   # Batch 4 M2 MS
        }
        # Also include 1 Batch 5 SVG and 1 Batch 5 flagged PNG
        b5_svg = next(r for r in full_corpus if r["batch"] == 5 and r["doc_kind"] == "figure_svg")
        b5_png = next(r for r in full_corpus if r["batch"] == 5 and r["doc_kind"] == "figure_png")
        mini = [r for r in full_corpus if r["unit_id"] in pick_uids] + [b5_svg, b5_png]
        self.assertEqual(len(mini), 9)

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            mini_corpus = work / "corpus.jsonl"
            write_corpus(mini, mini_corpus)

            # 1) Safety gate blocks live run when RUN_AUDIT is unset
            env = os.environ.copy()
            env.pop("RUN_AUDIT", None)
            env.pop("RUN_BATCH0", None)
            proc_safe = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "tools/audit/run_audit.py"),
                    "--corpus",
                    str(mini_corpus),
                    "--work-dir",
                    str(work),
                    "--batch",
                    "1",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
                check=False,
            )
            self.assertEqual(proc_safe.returncode, 0, proc_safe.stderr)
            self.assertIn("[SAFE STOP]", proc_safe.stdout)
            self.assertFalse((work / "papers").exists())

            # 2) Dry-run across all 5 batches: renders 3000px pages + SVG, zero checkpoints written
            rc_dry = run_audit_once(
                corpus_path=mini_corpus,
                work_dir=work,
                batches=[1, 2, 3, 4, 5],
                max_side=3000,
                dry_run=True,
            )
            self.assertEqual(rc_dry, 0)
            self.assertFalse((work / "papers" / "2025_P2_zh" / "checkpoint.jsonl").exists())
            # Verify 3000px render created page PNG cleanly
            p10 = work / "papers" / "2025_P2_zh" / "pages" / "p10.png"
            self.assertTrue(p10.exists())
            from tools.audit.render import _read_png_dimensions

            w, h = _read_png_dimensions(p10)
            self.assertGreater(max(w, h), 1800)  # full 200 DPI (>1568px old cap!)
            self.assertLessEqual(max(w, h), 3000)

            # 3) Mock run across all 5 batches -> per-paper subdirs + aggregated proof_desk reports
            rc_mock = run_audit_once(
                corpus_path=mini_corpus,
                work_dir=work,
                batches=[1, 2, 3, 4, 5],
                max_side=3000,
                mock=True,
            )
            self.assertEqual(rc_mock, 0)

            # Per-paper isolated directories & reports exist
            for pid in ("2025_P2_zh", "2018_P1_en", "2021_P1_zh_ms", "2025_M2_en_ms", b5_svg["paper_id"], b5_png["paper_id"]):
                pdir = work / "papers" / pid
                self.assertTrue((pdir / "checkpoint.jsonl").exists(), f"Missing checkpoint for {pid}")
                self.assertTrue((pdir / "reports" / "summary.md").exists(), f"Missing summary for {pid}")
                self.assertTrue((pdir / "reports" / "proof_desk_cards.json").exists(), f"Missing proof_desk_cards for {pid}")

            # Aggregated proof_desk_queue.json routes items into qrev_pager, ms_desk, proof_desk_server
            desk_q = json.loads((work / "reports" / "proof_desk_queue.json").read_text(encoding="utf-8"))
            self.assertEqual(desk_q["schema"], "dse_audit_proof_desk_v1")
            self.assertGreaterEqual(desk_q["route_counts"]["qrev_pager"], 3)
            self.assertGreaterEqual(desk_q["route_counts"]["ms_desk"], 1)
            self.assertGreaterEqual(desk_q["route_counts"]["proof_desk_server"], 1)
            self.assertTrue((work / "reports" / "per_paper_index.json").exists())
            self.assertTrue((work / "reports" / "batch1" / "summary.md").exists())

            # 4) Idempotent resume: second mock run has 0 pending
            from tools.audit.run_audit import inspect_batch_progress

            prog = inspect_batch_progress(mini, work_dir=work)
            self.assertEqual(sum(v["pending"] for v in prog.values()), 0)
            self.assertEqual(sum(v["done"] for v in prog.values()), 9)

    def test_run_audit_vm_down_530_does_not_burn_retries(self) -> None:
        from tools.audit import DEFAULT_AUDIT_ROOT, EXIT_VM_DOWN
        from tools.audit.build_corpus import load_corpus, write_corpus
        from tools.audit.run_audit import run_audit_once

        full_corpus = load_corpus(DEFAULT_AUDIT_ROOT / "corpus.jsonl")
        one_item = [r for r in full_corpus if r["unit_id"] == "2025_P2_zh_Q30"]

        def fake_audit_530(unit, **kwargs):
            return {
                "unit_id": unit.unit_id,
                "paper_id": unit.paper_id,
                "qno": unit.qno,
                "status": "vm_down",
                "http_status": 530,
                "is_vm_down": True,
                "error": "Vision API HTTP 530: Origin DNS Error",
            }

        old_run = os.environ.get("RUN_AUDIT")
        try:
            os.environ["RUN_AUDIT"] = "1"
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                cp_file = work / "corpus.jsonl"
                write_corpus(one_item, cp_file)
                rc = run_audit_once(
                    corpus_path=cp_file,
                    work_dir=work,
                    batches=[1],
                    base_url="https://dead.trycloudflare.com/v1",
                    skip_health_check=True,
                    audit_fn=fake_audit_530,
                )
                self.assertEqual(rc, EXIT_VM_DOWN)
                # Checkpoint must NOT contain failed attempt or manual_fallback!
                self.assertFalse((work / "papers" / "2025_P2_zh" / "checkpoint.jsonl").exists())
        finally:
            if old_run is None:
                os.environ.pop("RUN_AUDIT", None)
            else:
                os.environ["RUN_AUDIT"] = old_run

    def test_auto_loop_530_404_wait_url_reload_and_idle(self) -> None:
        from tools.audit import DEFAULT_AUDIT_ROOT, EXIT_VM_DOWN
        from tools.audit.auto_loop import run_auto_loop
        from tools.audit.build_corpus import load_corpus, write_corpus
        from tools.audit.run_audit import run_audit_once

        full_corpus = load_corpus(DEFAULT_AUDIT_ROOT / "corpus.jsonl")
        mini = [
            r for r in full_corpus
            if r["unit_id"] in ("2025_P2_zh_Q30", "2018_P1_en_Q02")
        ]

        sleeps: list[float] = []
        seen_urls: list[str] = []
        probe_calls = {"n": 0}
        runner_calls = {"n": 0}

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            cp_file = work / "corpus.jsonl"
            url_file = work / "api_url.txt"
            write_corpus(mini, cp_file)
            url_file.write_text("https://old-dead.trycloudflare.com/v1\n", encoding="utf-8")

            def fake_probe(url: str, api_key: str = ""):
                probe_calls["n"] += 1
                seen_urls.append(url)
                if probe_calls["n"] == 1:
                    # Cycle 1: Cloudflare Tunnel 530 -> should sleep 900s!
                    return {"ok": False, "status_code": 530, "is_vm_down": True, "message": "HTTP 530"}
                if probe_calls["n"] == 2:
                    # Cycle 2: Colab tunnel expired 404 -> simulate Kin writing new URL before retry
                    url_file.write_text("https://new-alive.trycloudflare.com/v1\n", encoding="utf-8")
                    return {"ok": False, "status_code": 404, "is_vm_down": True, "message": "HTTP 404"}
                return {"ok": True, "status_code": 200, "is_vm_down": False, "message": "OK (200)"}

            def fake_runner(**kwargs):
                runner_calls["n"] += 1
                if runner_calls["n"] == 1:
                    # Simulate mid-batch VM drop on first live batch call -> EXIT_VM_DOWN -> sleep 900s!
                    return EXIT_VM_DOWN
                # Subsequent calls run actual offline mock pass so checkpoints complete!
                kw = dict(kwargs)
                kw["mock"] = True
                return run_audit_once(**kw)

            old_run = os.environ.get("RUN_AUDIT")
            try:
                os.environ["RUN_AUDIT"] = "1"
                res = run_auto_loop(
                    corpus_path=cp_file,
                    work_dir=work,
                    batches=[1, 2],
                    url_file=url_file,
                    vm_retry_wait=900,
                    idle_wait=300,
                    batch_pause=10,
                    max_cycles=6,
                    sleep_fn=sleeps.append,
                    probe_fn=fake_probe,
                    runner_fn=fake_runner,
                )
            finally:
                if old_run is None:
                    os.environ.pop("RUN_AUDIT", None)
                else:
                    os.environ["RUN_AUDIT"] = old_run

            # Expect: 530 (900s) -> 404 (900s) -> mid-batch EXIT_VM_DOWN (900s) -> Batch 1 ok (10s) -> Batch 2 ok (10s) -> idle (300s)
            self.assertEqual(res["vm_down_waits"], 3)
            self.assertEqual(res["idle_waits"], 1)
            self.assertEqual(res["state"], "idle")
            self.assertEqual(sleeps, [900, 900, 900, 10, 10, 300])
            # Verify URL hot-reload from --url-file worked after 404!
            self.assertIn("https://old-dead.trycloudflare.com/v1", seen_urls)
            self.assertIn("https://new-alive.trycloudflare.com/v1", seen_urls)
            self.assertTrue((work / "auto_loop_status.json").exists())
            self.assertTrue((work / "auto_loop.log").exists())


if __name__ == "__main__":
    unittest.main()
