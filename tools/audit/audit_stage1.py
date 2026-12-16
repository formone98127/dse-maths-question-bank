#!/usr/bin/env python3
"""Stage 1 Vision Auditor (OpenAI-compatible /v1/chat/completions API).

Environment variables:
  AUDIT_BASE_URL  - Base URL of OpenAI-compatible vision API (e.g. http://127.0.0.1:8080/v1)
  AUDIT_API_KEY   - Bearer API key (optional for local llama-server)
  AUDIT_MODEL     - Optional model name (default: Qwen3.8-27B)
  AUDIT_TIMEOUT   - Optional HTTP timeout in seconds (default: 180)

Each call sends original exam page PNG(s) as base64 data URLs + the candidate
Markdown text for a single question, and parses a structured JSON verdict
(`pass` / `flag` / `uncertain`) with dual-side evidence (`pdf_quote` vs `md_quote`),
cosmetic LaTeX filtering, and 4-level severity grading (P0 / P1 / P2 / P3).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import PROMPT_VERSION
from tools.audit.md_parser import QuestionUnit
from tools.audit.render import encode_png_data_url

try:
    import requests as _requests  # type: ignore
except ImportError:  # pragma: no cover
    _requests = None


DEFAULT_MODEL = "Qwen3.8-27B"
DEFAULT_TIMEOUT = 180.0

# HTTP codes indicating Colab VM / Cloudflare tunnel is down or recycled
VM_DOWN_HTTP_CODES: frozenset[int] = frozenset({404, 502, 503, 504, 520, 521, 522, 523, 524, 530})

_VM_DOWN_MSG_PATTERNS = (
    "http 530",
    "http 404",
    "http 502",
    "http 503",
    "http 504",
    "http 520",
    "http 521",
    "http 522",
    "http 523",
    "http 524",
    "connection refused",
    "connection aborted",
    "connection reset",
    "failed to establish a new connection",
    "name or service not known",
    "getaddrinfo failed",
    "nameresolutionerror",
    "max retries exceeded",
    "remote end closed connection",
    "bad gateway",
    "origin dns error",
    "cloudflare tunnel error",
)


class VisionApiError(RuntimeError):
    """Structured error raised on Vision API HTTP/network failures."""

    def __init__(self, message: str, *, http_status: int | None = None, is_vm_down: bool | None = None) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.is_vm_down = (
            is_vm_down
            if is_vm_down is not None
            else is_vm_down_error(status_code=http_status, error_msg=message)
        )


def is_vm_down_error(*, status_code: int | None = None, error_msg: str = "") -> bool:
    """Return True if an HTTP status or exception message indicates Colab VM / tunnel is down."""
    if status_code is not None and status_code in VM_DOWN_HTTP_CODES:
        return True
    low = (error_msg or "").lower()
    return any(pat in low for pat in _VM_DOWN_MSG_PATTERNS)

VALID_CATEGORIES = {
    "number_mismatch",
    "sign_or_op_mismatch",
    "symbol_or_exp_mismatch",
    "math_structure_error",
    "option_mismatch",
    "missing_or_extra_text",
    "format_or_mathjax",
}

P0_CATEGORIES = {
    "number_mismatch",
    "sign_or_op_mismatch",
    "symbol_or_exp_mismatch",
    "option_mismatch",
}

P1_CATEGORIES = {
    "math_structure_error",
    "missing_or_extra_text",
}

_SUPERSCRIPTS = {
    "⁰": "^0", "¹": "^1", "²": "^2", "³": "^3", "⁴": "^4",
    "⁵": "^5", "⁶": "^6", "⁷": "^7", "⁸": "^8", "⁹": "^9",
    "⁻": "^-", "⁺": "^+",
}

_LATEX_MACROS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "theta": "θ", "lambda": "λ",
    "pi": "π", "mu": "μ", "sigma": "σ", "delta": "δ", "Delta": "Δ",
    "triangle": "Δ", "times": "*", "cdot": "*", "div": "/",
    "leq": "<=", "le": "<=", "geq": ">=", "ge": ">=",
    "neq": "!=", "ne": "!=", "equiv": "=", "angle": "∠",
    "parallel": "//", "perp": "⊥", "sim": "~", "approx": "≈",
    "circ": "°",
}

_ATOM_RE = re.compile(
    r"@[A-Za-z]+@"
    r"|\d+(?:\.\d+)?"
    r"|[A-Za-z]+"
    r"|[\u4e00-\u9fff]"
    r"|<=|>=|!=|//"
    r"|[=<>+\-*/^()∠°Δ~≈⊥]"
    r"|[\u0370-\u03ff]"
)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def get_api_config(
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Resolve OpenAI-compatible API settings from args and environment variables."""
    resolved_url = (base_url if base_url is not None else os.environ.get("AUDIT_BASE_URL", "")).strip()
    resolved_key = (api_key if api_key is not None else os.environ.get("AUDIT_API_KEY", "")).strip()
    resolved_model = (
        model
        if model is not None
        else os.environ.get("AUDIT_MODEL", DEFAULT_MODEL)
    ).strip() or DEFAULT_MODEL
    resolved_timeout = float(
        timeout
        if timeout is not None
        else os.environ.get("AUDIT_TIMEOUT", str(DEFAULT_TIMEOUT))
    )
    return {
        "base_url": resolved_url,
        "api_key": resolved_key,
        "model": resolved_model,
        "timeout": resolved_timeout,
    }


def resolve_chat_completions_url(base_url: str) -> str:
    """Normalize AUDIT_BASE_URL to an exact /chat/completions endpoint URL."""
    url = base_url.strip().rstrip("/")
    if not url:
        raise ValueError(
            "AUDIT_BASE_URL is not set. Export AUDIT_BASE_URL "
            "(e.g. http://127.0.0.1:8080/v1) before running live API calls."
        )
    if url.endswith("/chat/completions"):
        return url
    if url.endswith("/v1"):
        return f"{url}/chat/completions"
    return f"{url}/v1/chat/completions"


def resolve_health_urls(base_url: str) -> list[str]:
    """Return candidate health-check URLs (/health and /v1/models)."""
    url = base_url.strip().rstrip("/")
    if url.endswith("/chat/completions"):
        root = url[: -len("/chat/completions")]
    else:
        root = url
    server_root = root[:-3] if root.endswith("/v1") else root
    v1_root = root if root.endswith("/v1") else f"{server_root}/v1"
    return [f"{server_root}/health", f"{v1_root}/models"]


def probe_endpoint_detailed(
    base_url: str,
    api_key: str = "",
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Probe the vision API server (/health or /v1/models) with HTTP status classification."""
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    last_err = "no candidate URL"
    last_status: int | None = None
    any_vm_down = False
    for candidate in resolve_health_urls(base_url):
        try:
            if _requests is not None:
                resp = _requests.get(candidate, headers=headers, timeout=timeout)
                last_status = resp.status_code
                if 200 <= resp.status_code < 300:
                    return {
                        "ok": True,
                        "status_code": resp.status_code,
                        "is_vm_down": False,
                        "message": f"OK ({resp.status_code}) at {candidate}",
                    }
                last_err = f"HTTP {resp.status_code} at {candidate}"
                if resp.status_code in VM_DOWN_HTTP_CODES:
                    any_vm_down = True
            else:
                req = urllib.request.Request(candidate, headers=headers, method="GET")
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    last_status = resp.status
                    if 200 <= resp.status < 300:
                        return {
                            "ok": True,
                            "status_code": resp.status,
                            "is_vm_down": False,
                            "message": f"OK ({resp.status}) at {candidate}",
                        }
                    last_err = f"HTTP {resp.status} at {candidate}"
                    if resp.status in VM_DOWN_HTTP_CODES:
                        any_vm_down = True
        except urllib.error.HTTPError as exc:
            last_status = exc.code
            last_err = f"HTTP {exc.code} at {candidate}"
            if exc.code in VM_DOWN_HTTP_CODES:
                any_vm_down = True
        except Exception as exc:
            last_status = None
            last_err = f"{candidate}: {exc}"
            if is_vm_down_error(error_msg=last_err):
                any_vm_down = True
    return {
        "ok": False,
        "status_code": last_status,
        "is_vm_down": any_vm_down or is_vm_down_error(status_code=last_status, error_msg=last_err),
        "message": last_err,
    }


def probe_endpoint(
    base_url: str,
    api_key: str = "",
    timeout: float = 10.0,
) -> tuple[bool, str]:
    """Probe the vision API server (/health or /v1/models) before starting."""
    res = probe_endpoint_detailed(base_url, api_key=api_key, timeout=timeout)
    return bool(res["ok"]), str(res["message"])


def _build_system_prompt(qno: int, doc_kind: str) -> str:
    if doc_kind in ("figure_svg", "figure_png"):
        return (
            "You are a strict HKDSE Mathematics diagram / figure auditor.\n"
            f"The FIRST image(s) show the ORIGINAL exam paper page containing Question {qno}. "
            "The LAST image is the CANDIDATE redrawn/cropped figure from the question bank.\n"
            "Rules:\n"
            f"1. Inspect ONLY the diagram for Question {qno} on the original page and compare it with the LAST candidate figure image.\n"
            "2. Report ONLY substantive diagram discrepancies:\n"
            "   - symbol_or_exp_mismatch (missing, swapped, or wrong vertex letters A/B/C/D/O, axis labels x/y, or symbols)\n"
            "   - number_mismatch (wrong angle, length, coordinate, scale tick, or chart value)\n"
            "   - math_structure_error (wrong geometric topology, wrong curve/line shape, or diagram belongs to a different question)\n"
            "   - missing_or_extra_text (cropped/cut-off axis labels or text clipped at the border, or stray neighboring question text)\n"
            "3. IGNORE minor aesthetic differences such as font style, line thickness, stroke color, or whitespace padding.\n"
            "4. Quote concrete visual evidence in pdf_quote (what is on the original exam diagram) and md_quote (what is on the candidate figure).\n"
            "5. Output valid JSON matching the schema ONLY. No markdown fences, no commentary.\n"
            "Schema:\n"
            "{\n"
            '  "verdict": "pass" | "flag" | "uncertain",\n'
            '  "confidence": 0.0,\n'
            '  "issues": [\n'
            "    {\n"
            '      "category": "number_mismatch|sign_or_op_mismatch|symbol_or_exp_mismatch|math_structure_error|option_mismatch|missing_or_extra_text",\n'
            '      "location": "figure | x-axis | vertex label | border crop | ...",\n'
            '      "pdf_quote": "concrete detail seen on original exam diagram",\n'
            '      "md_quote": "concrete detail seen on candidate figure",\n'
            '      "explanation": "one concise sentence in Traditional Chinese"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
    if doc_kind == "solution_p2":
        role_desc = (
            "You are a strict HKDSE Mathematics Paper 2 Solution consistency auditor.\n"
            f"Compare the ORIGINAL Paper 2 exam question image against the CANDIDATE solution Markdown for Question {qno} ONLY."
        )
        ignore_extra = (
            "2. IGNORE extra pedagogical explanation, step-by-step working, and equivalent LaTeX styles "
            "(\\frac vs \\dfrac, $...$ vs $$...$$ vs \\(...\\), bolding). "
            "Focus on whether any quoted problem numbers, equations, options A/B/C/D, or stated final answer choice "
            "contradict Question "
            f"{qno} on the original exam image."
        )
    elif doc_kind == "solution_ms":
        role_desc = (
            "You are a strict HKDSE Mathematics Model Answer / Marking Scheme transcription auditor.\n"
            f"Compare the ORIGINAL official Model Answer image against the CANDIDATE Markdown transcription for Question {qno} ONLY."
        )
        ignore_extra = (
            "2. IGNORE purely equivalent LaTeX/formatting styles (\\frac vs \\dfrac, spacing \\, \\;, "
            "$...$ vs $$...$$ vs \\(...\\), bolding) AND ignore repo-added Chinese topic headings on `## Q"
            f"{qno}`, Chinese mark wrappers like `**【1M】**` / `**（N 分）**` / `**另法：**`, "
            "or `> **圖（待重繪）**` diagram notes — UNLESS the actual mark values/types (M vs A), "
            "numbers, signs, formulas, remarks, or steps differ from the original image."
        )
    else:
        role_desc = (
            "You are a strict HKDSE Mathematics exam transcription auditor.\n"
            f"Compare the ORIGINAL exam paper image against the CANDIDATE Markdown transcription for Question {qno} ONLY."
        )
        ignore_extra = (
            "2. IGNORE purely equivalent LaTeX/formatting styles: \\frac vs \\dfrac, spacing (\\, \\;), "
            "$...$ vs \\(...\\), bolding, Markdown list bullets, `![Figure ...](...)` image links, "
            "`:::stemleaf` table wrappers, or thousand-separator spaces (e.g. 40 000 vs 40000)."
        )

    return (
        f"{role_desc}\n"
        "Rules:\n"
        "1. DO NOT solve the math problem and DO NOT judge whether the math itself is solvable or correct; "
        "audit ONLY whether the Markdown faithfully matches the ORIGINAL image.\n"
        f"{ignore_extra}\n"
        "3. Report ONLY substantive content or mathematical-structure discrepancies:\n"
        "   - number_mismatch (wrong/missing/extra digit, decimal, fraction value, mark allocation)\n"
        "   - sign_or_op_mismatch (+ vs -, < vs <=, = vs \\neq, \\times vs \\div)\n"
        "   - symbol_or_exp_mismatch (wrong variable/vertex letter, wrong exponent/subscript, missing degree/pi/angle/triangle)\n"
        "   - math_structure_error (wrong fraction numerator/denominator grouping, radical scope \\sqrt{x+1} vs \\sqrt{x}+1, integral limits, matrix entries)\n"
        "   - option_mismatch (option A/B/C/D text, Roman numerals I/II/III, missing/swapped options)\n"
        "   - missing_or_extra_text (dropped clause, leaked page footer/section header like 乙部, garbled or simplified-Chinese intrusive text)\n"
        "4. Every reported issue MUST quote the exact substring seen on the image (\"pdf_quote\") "
        "and the exact substring in the Candidate Markdown (\"md_quote\"). "
        "If you cannot point to a concrete visual difference, do NOT report it.\n"
        "5. Output valid JSON matching the schema ONLY. No markdown fences, no commentary.\n"
        "Schema:\n"
        "{\n"
        '  "verdict": "pass" | "flag" | "uncertain",\n'
        '  "confidence": 0.0,\n'
        '  "issues": [\n'
        "    {\n"
        '      "category": "number_mismatch|sign_or_op_mismatch|symbol_or_exp_mismatch|math_structure_error|option_mismatch|missing_or_extra_text",\n'
        '      "location": "stem | part (a) | option D | ...",\n'
        '      "pdf_quote": "exact text/formula seen on original image",\n'
        '      "md_quote": "exact text/formula in candidate markdown",\n'
        '      "explanation": "one concise sentence in Traditional Chinese"\n'
        "    }\n"
        "  ]\n"
        "}"
    )


def build_stage1_messages(
    unit: QuestionUnit,
    image_paths: Sequence[Path],
    pdf_pages: Sequence[int] | None = None,
) -> list[dict[str, Any]]:
    """Assemble OpenAI-compatible vision messages for a single QuestionUnit."""
    if not image_paths:
        raise ValueError(f"No rendered PNG image paths provided for {unit.unit_id}")

    system_prompt = _build_system_prompt(unit.qno, unit.doc_kind)

    user_content: list[dict[str, Any]] = []
    for img_path in image_paths:
        data_url = encode_png_data_url(Path(img_path))
        user_content.append(
            {
                "type": "image_url",
                "image_url": {"url": data_url},
            }
        )

    page_note = (
        f" (PDF page(s): {', '.join(str(p) for p in pdf_pages)})"
        if pdf_pages
        else ""
    )
    user_text = (
        f"Target Question: {unit.year} {unit.paper} ({unit.lang}) Q{unit.qno}{page_note}\n"
        f"Inspect ONLY Question {unit.qno} on the provided original page image(s).\n\n"
        "Candidate Markdown:\n"
        '"""\n'
        f"{unit.audit_text}\n"
        '"""\n\n'
        "Return strict JSON only."
    )
    user_content.append({"type": "text", "text": user_text})

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_content},
    ]


def build_chat_payload(
    messages: list[dict[str, Any]],
    *,
    model: str = DEFAULT_MODEL,
    max_tokens: int = 3000,
    temperature: float = 0.0,
    top_p: float = 1.0,
    use_response_format: bool = True,
    enable_thinking: bool = False,
) -> dict[str, Any]:
    """Build the JSON request body for /v1/chat/completions (calibrated no-think default)."""
    payload: dict[str, Any] = {
        "model": model,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "messages": messages,
    }
    if use_response_format:
        payload["response_format"] = {"type": "json_object"}
    payload["chat_template_kwargs"] = {"enable_thinking": bool(enable_thinking)}
    return payload


def _post_json(
    url: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    timeout: float,
) -> tuple[int, str]:
    if _requests is not None:
        resp = _requests.post(url, json=payload, headers=headers, timeout=timeout)
        return resp.status_code, resp.text

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        return exc.code, err_body


def call_vision_api(
    payload: dict[str, Any],
    *,
    base_url: str,
    api_key: str = "",
    timeout: float = DEFAULT_TIMEOUT,
    retry_without_response_format: bool = True,
) -> dict[str, Any]:
    """POST payload to OpenAI-compatible /v1/chat/completions and extract text + usage."""
    url = resolve_chat_completions_url(base_url)
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    t0 = time.perf_counter()
    try:
        status, text = _post_json(url, payload, headers, timeout)

        # Some OpenAI-compatible servers reject response_format on vision models; fallback cleanly.
        if (
            status in (400, 422)
            and retry_without_response_format
            and "response_format" in payload
        ):
            fallback_payload = {k: v for k, v in payload.items() if k != "response_format"}
            status, text = _post_json(url, fallback_payload, headers, timeout)
    except Exception as exc:
        msg = str(exc)
        if is_vm_down_error(error_msg=msg):
            raise VisionApiError(f"Vision API unreachable: {msg}", http_status=None, is_vm_down=True) from exc
        raise

    latency_sec = round(time.perf_counter() - t0, 2)

    if not (200 <= status < 300):
        raise VisionApiError(
            f"Vision API HTTP {status}: {text[:500]}",
            http_status=status,
            is_vm_down=(status in VM_DOWN_HTTP_CODES),
        )

    data = json.loads(text)
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Vision API returned no choices: {text[:500]}")

    msg = choices[0].get("message") or {}
    content = msg.get("content", "")
    if isinstance(content, list):
        content = "".join(
            part.get("text", "")
            for part in content
            if isinstance(part, dict) and part.get("type") == "text"
        )
    usage = data.get("usage") or {}
    return {
        "content": str(content),
        "tokens_in": usage.get("prompt_tokens"),
        "tokens_out": usage.get("completion_tokens"),
        "model": data.get("model") or payload.get("model"),
        "latency_sec": latency_sec,
    }


def _unwrap_frac(s: str) -> str:
    pat = re.compile(r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}")
    for _ in range(4):
        s2 = pat.sub(r"\1 / \2", s)
        if s2 == s:
            break
        s = s2
    return s


def norm_latex_cjk(s: str) -> str:
    """Normalize purely cosmetic LaTeX differences while preserving CJK & math semantics.

    Used to filter out false-positive cosmetic complaints such as \\frac vs \\dfrac,
    extra spacing \\, \\;, $...$ vs \\(...\\), or \\left/\\right sizing commands.
    """
    if not s:
        return ""
    s = s.strip()
    # Preserve escaped currency \$ before stripping math $ delimiters.
    s = s.replace(r"\$", " CURRENCY_DOLLAR ")
    s = re.sub(r"\$(?=\d)", " CURRENCY_DOLLAR ", s)
    s = s.replace("$$", " ").replace("$", " ")
    s = re.sub(r"\\(?:left|right|,|;|!|:|quad|qquad|displaystyle)\b", " ", s)
    s = re.sub(r"\\[,;! ]", " ", s)
    s = re.sub(r"\\(?:text|mathrm|mbox|mathbf)\s*\{([^{}]*)\}", r" \1 ", s)
    s = _unwrap_frac(s)
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r" sqrt(\1) ", s)
    s = re.sub(r"\^\s*\{?\s*\\circ\s*\}?", " ° ", s)
    s = re.sub(
        r"\\([A-Za-z]+)",
        lambda m: f" @{m.group(1)}@ " if m.group(1) in _LATEX_MACROS else f" {m.group(1)} ",
        s,
    )
    s = re.sub(r"@([A-Za-z]+)@", lambda m: _LATEX_MACROS[m.group(1)], s)
    # Normalize single-token exponent/subscript braces: x^{2} -> x^2
    s = re.sub(r"([\^_])\{([^{}]+)\}", r"\1\2", s)
    s = (
        s.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("·", "*")
        .replace("÷", "/")
        .replace("≤", "<=")
        .replace("≥", ">=")
        .replace("≠", "!=")
    )
    for k, v in _SUPERSCRIPTS.items():
        s = s.replace(k, v)
    # Remove \( \) \[ \] math delimiters but keep regular parentheses (for grouping!).
    s = re.sub(r"\\[()\[\]]", " ", s)
    return " ".join(_ATOM_RE.findall(s))


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Extract a JSON object from model output (tolerates <think> blocks & fences)."""
    cleaned = raw_text.strip()
    # Strip Qwen3/reasoning <think>...</think> blocks.
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.DOTALL | re.IGNORECASE).strip()

    # Strip ```json ... ``` fences if present.
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()

    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    # Balanced-brace scan for the first valid JSON object in stray text.
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(cleaned):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(cleaned, idx)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                continue

    raise ValueError(f"Could not extract valid JSON object from model output: {raw_text[:240]!r}")


def _normalize_verdict(raw_verdict: Any) -> str:
    v = str(raw_verdict or "").strip().lower()
    if v in ("pass", "ok", "clean", "match"):
        return "pass"
    if v in ("flag", "suspect_error", "flagged", "error", "fail", "mismatch"):
        return "flag"
    if v in ("uncertain", "unsure", "unknown", "ambiguous"):
        return "uncertain"
    raise ValueError(f"Unrecognized verdict value: {raw_verdict!r}")


def classify_severity(
    verdict: str,
    confidence: float,
    active_issues: list[dict[str, Any]],
) -> str:
    """Assign 4-level severity (P0 / P1 / P2 / P3) or NONE per L4 plan §4.3."""
    if verdict == "pass":
        return "NONE"
    if verdict == "uncertain":
        return "P3"

    # Verdict == "flag"
    has_concrete_quote = any(
        (iss.get("pdf_quote") or iss.get("md_quote"))
        and (iss.get("pdf_quote", "").strip() != iss.get("md_quote", "").strip())
        for iss in active_issues
    )
    if confidence < 0.75 or not active_issues or not has_concrete_quote:
        return "P3"

    cats = {str(iss.get("category", "")).strip() for iss in active_issues}
    if cats & P0_CATEGORIES:
        return "P0"
    if cats & P1_CATEGORIES:
        return "P1"
    return "P2"


def parse_and_classify_response(raw_text: str) -> dict[str, Any]:
    """Parse raw model output, filter cosmetic diffs, and assign verdict + severity."""
    data = extract_json_object(raw_text)
    verdict = _normalize_verdict(data.get("verdict"))

    try:
        confidence = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
    confidence = max(0.0, min(1.0, round(confidence, 4)))

    raw_issues = data.get("issues")
    if raw_issues is None:
        raw_issues = []
    if not isinstance(raw_issues, list):
        raise ValueError(f"'issues' must be a list, got {type(raw_issues).__name__}")

    active_issues: list[dict[str, Any]] = []
    filtered_issues: list[dict[str, Any]] = []

    for item in raw_issues:
        if not isinstance(item, dict):
            continue
        cat = str(item.get("category", "missing_or_extra_text")).strip()
        if cat not in VALID_CATEGORIES:
            cat = "missing_or_extra_text"
        pdf_q = str(item.get("pdf_quote", "")).strip()
        md_q = str(item.get("md_quote", "")).strip()
        issue_obj = {
            "category": cat,
            "location": str(item.get("location", "")).strip() or "unspecified",
            "pdf_quote": pdf_q,
            "md_quote": md_q,
            "explanation": str(item.get("explanation", "")).strip(),
        }

        # Filter purely cosmetic LaTeX differences (only when both sides are quoted & non-empty).
        if pdf_q and md_q:
            n_pdf = norm_latex_cjk(pdf_q)
            n_md = norm_latex_cjk(md_q)
            if n_pdf and n_pdf == n_md:
                issue_obj["auto_filtered_cosmetic"] = True
                filtered_issues.append(issue_obj)
                continue

        active_issues.append(issue_obj)

    auto_filtered_count = len(filtered_issues)
    auto_filtered_all = False

    # If model flagged only cosmetic differences, downgrade to pass.
    if verdict == "flag" and not active_issues and auto_filtered_count > 0:
        verdict = "pass"
        auto_filtered_all = True
    # Conversely, if model returned "pass" yet included concrete non-cosmetic issues, flag it.
    elif verdict == "pass" and active_issues:
        verdict = "flag"

    severity = classify_severity(verdict, confidence, active_issues)
    return {
        "verdict": verdict,
        "severity": severity,
        "confidence": confidence,
        "issues": active_issues,
        "filtered_issues": filtered_issues,
        "auto_filtered_count": auto_filtered_count,
        "auto_filtered_all": auto_filtered_all,
    }


def audit_unit(
    unit: QuestionUnit,
    *,
    image_paths: Sequence[Path],
    pdf_id: str,
    pdf_rel_path: str,
    pdf_pages: Sequence[int],
    base_url: str = "",
    api_key: str = "",
    model: str = DEFAULT_MODEL,
    timeout: float = DEFAULT_TIMEOUT,
    attempt: int = 1,
    prompt_ver: str = PROMPT_VERSION,
    enable_thinking: bool = False,
    batch: int | None = None,
    source: str | None = None,
    extra_meta: dict[str, Any] | None = None,
    mock_response: str | None = None,
) -> dict[str, Any]:
    """Audit a single QuestionUnit and return a complete checkpoint JSON record."""
    messages = build_stage1_messages(unit, image_paths=image_paths, pdf_pages=pdf_pages)
    payload = build_chat_payload(messages, model=model, enable_thinking=enable_thinking)

    stage_name = "stage3_figure" if unit.doc_kind in ("figure_svg", "figure_png") else "stage1_transcribe"
    record: dict[str, Any] = {
        "unit_id": unit.unit_id,
        "paper_id": unit.paper_id,
        "qno": unit.qno,
        "year": unit.year,
        "paper": unit.paper,
        "lang": unit.lang,
        "doc_kind": unit.doc_kind,
        "batch": batch,
        "source_type": "md",
        "source": source or unit.source_file,
        "source_file": unit.source_file,
        "source_line_start": unit.line_start,
        "source_line_end": unit.line_end,
        "md_sha256": unit.md_sha256,
        "md_text": unit.audit_text,
        "pdf_id": str(pdf_id),
        "pdf_path": pdf_rel_path,
        "pdf_pages": list(pdf_pages),
        "images_used": [str(p) for p in image_paths],
        "stage": stage_name,
        "status": "error",
        "verdict": None,
        "severity": "P3",
        "confidence": 0.0,
        "issues": [],
        "auto_filtered_count": 0,
        "model": model,
        "prompt_ver": prompt_ver,
        "tokens_in": None,
        "tokens_out": None,
        "latency_sec": 0.0,
        "attempt": attempt,
        "http_status": None,
        "is_vm_down": False,
        "error": None,
        "ts": now_iso(),
    }
    if extra_meta:
        for k, v in extra_meta.items():
            if k not in record:
                record[k] = v

    try:
        if mock_response is not None:
            api_res = {
                "content": mock_response,
                "tokens_in": 650,
                "tokens_out": 120,
                "model": f"{model}-mock",
                "latency_sec": 0.01,
            }
        else:
            api_res = call_vision_api(
                payload,
                base_url=base_url,
                api_key=api_key,
                timeout=timeout,
            )

        parsed = parse_and_classify_response(api_res["content"])
        record.update(
            {
                "status": "done",
                "verdict": parsed["verdict"],
                "severity": parsed["severity"],
                "confidence": parsed["confidence"],
                "issues": parsed["issues"],
                "auto_filtered_count": parsed["auto_filtered_count"],
                "model": api_res.get("model") or model,
                "tokens_in": api_res.get("tokens_in"),
                "tokens_out": api_res.get("tokens_out"),
                "latency_sec": api_res.get("latency_sec", 0.0),
                "http_status": 200,
                "is_vm_down": False,
                "error": None,
            }
        )
    except VisionApiError as exc:
        record["status"] = "vm_down" if exc.is_vm_down else "error"
        record["http_status"] = exc.http_status
        record["is_vm_down"] = exc.is_vm_down
        record["error"] = str(exc)
    except TimeoutError as exc:
        record["status"] = "timeout"
        record["is_vm_down"] = False
        record["error"] = str(exc)
    except Exception as exc:
        msg = str(exc)
        vm_down = is_vm_down_error(error_msg=msg)
        if vm_down:
            record["status"] = "vm_down"
            record["is_vm_down"] = True
        else:
            record["status"] = "timeout" if "timed out" in msg.lower() else "error"
            record["is_vm_down"] = False
        record["error"] = msg

    record["ts"] = now_iso()
    return record


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Run Stage 1 Vision audit on a single question PNG + Markdown."
    )
    ap.add_argument("--image", type=Path, action="append", required=True, help="Page PNG path (repeatable).")
    ap.add_argument("--md-text", type=str, help="Inline candidate Markdown text.")
    ap.add_argument("--md-file", type=Path, help="File containing candidate Markdown text.")
    ap.add_argument("--qno", type=int, required=True, help="Question number.")
    ap.add_argument("--paper-id", type=str, default="single_test", help="Paper ID.")
    ap.add_argument("--year", type=str, default="2025", help="Exam year.")
    ap.add_argument("--paper", type=str, default="Paper 2", help="Paper name.")
    ap.add_argument("--lang", type=str, default="zh", help="Language code.")
    ap.add_argument("--doc-kind", choices=("question", "solution_ms"), default="question")
    ap.add_argument("--model", type=str, default=None)
    ap.add_argument("--dry-run", action="store_true", help="Build payload and print summary without calling API.")
    ap.add_argument("--mock-json", type=str, default=None, help="Offline mock JSON response string.")
    args = ap.parse_args(argv)

    if args.md_file:
        md_text = args.md_file.read_text(encoding="utf-8")
        src_name = str(args.md_file)
    elif args.md_text:
        md_text = args.md_text
        src_name = "<inline>"
    else:
        ap.error("Specify either --md-text or --md-file.")

    from tools.audit.md_parser import sha256_text

    unit = QuestionUnit(
        unit_id=f"{args.paper_id}_Q{args.qno:02d}",
        paper_id=args.paper_id,
        year=args.year,
        paper=args.paper,
        lang=args.lang,
        doc_kind=args.doc_kind,
        qno=args.qno,
        source_file=src_name,
        line_start=1,
        line_end=len(md_text.splitlines()),
        raw_md=md_text,
        audit_text=md_text,
        md_sha256=sha256_text(md_text),
    )

    cfg = get_api_config(model=args.model)

    if args.dry_run:
        msgs = build_stage1_messages(unit, image_paths=args.image)
        payload = build_chat_payload(msgs, model=cfg["model"])
        img_blocks = [c for c in msgs[1]["content"] if c["type"] == "image_url"]
        print(
            json.dumps(
                {
                    "dry_run": True,
                    "unit_id": unit.unit_id,
                    "model": payload["model"],
                    "images_attached": len(img_blocks),
                    "image_b64_lengths": [len(b["image_url"]["url"]) for b in img_blocks],
                    "system_prompt_chars": len(msgs[0]["content"]),
                    "user_text_chars": len(msgs[1]["content"][-1]["text"]),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    rec = audit_unit(
        unit,
        image_paths=args.image,
        pdf_id="cli",
        pdf_rel_path="",
        pdf_pages=[],
        base_url=cfg["base_url"],
        api_key=cfg["api_key"],
        model=cfg["model"],
        timeout=cfg["timeout"],
        mock_response=args.mock_json,
    )
    print(json.dumps(rec, ensure_ascii=False, indent=2))
    return 0 if rec["status"] == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
