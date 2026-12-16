#!/usr/bin/env python3
"""Render original HKDSE exam PDF pages to PNG via PyMuPDF (fitz/pymupdf).

Features:
- Looks up PDFs in dsepaper_hk/manifest.csv by manifest id or relative path.
- Renders pages directly at min(dpi/72, max_side/long_edge) so long edge <= max_side
  (default 1568px, preventing L4 24GB VRAM / 4K ctx overflow).
- Skips already-rendered PNGs unless --force is set.
- Provides base64 data-URL helper for OpenAI-compatible vision API payloads.

Usage:
  python tools/audit/render.py --manifest-id 86 --out-dir C:/Users/Administrator/dse_scan/audit_l4/batch0/pages/2025_P2_zh
  python tools/audit/render.py --pdf path/to/paper.pdf --pages 2,3 --out-dir ./out
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Sequence

# Allow running both as `python -m tools.audit.render` and `python tools/audit/render.py`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.audit import DEFAULT_DPI, DEFAULT_MAX_SIDE, MANIFEST_CSV, PDF_ROOT


def _import_pymupdf():
    """Import pymupdf (preferred) or fall back to legacy fitz alias."""
    try:
        import pymupdf  # type: ignore

        return pymupdf
    except ImportError:
        try:
            import fitz  # type: ignore

            return fitz
        except ImportError as exc:
            raise ImportError(
                "PyMuPDF is required for PDF rendering. "
                "Use the venv that has PyMuPDF installed, e.g. "
                r"C:\Users\Administrator\dse_scan\.venv\Scripts\python.exe"
            ) from exc


@dataclass(frozen=True)
class ManifestEntry:
    id: str
    subject: str
    year: str
    paper_type: str
    title: str
    language: str
    rel_path: str
    bytes: int
    slug: str

    def resolve_path(self, pdf_root: Path = PDF_ROOT) -> Path:
        # Normalize both Windows and POSIX separators in manifest.csv
        normalized = self.rel_path.replace("\\", "/")
        return pdf_root / Path(normalized)


@dataclass(frozen=True)
class RenderedPage:
    page: int  # 1-based page number
    path: str
    width: int
    height: int
    dpi: int
    max_side: int
    cached: bool


def load_manifest(manifest_csv: Path = MANIFEST_CSV) -> list[ManifestEntry]:
    """Load all rows from dsepaper_hk/manifest.csv."""
    if not manifest_csv.exists():
        raise FileNotFoundError(f"manifest.csv not found: {manifest_csv}")
    entries: list[ManifestEntry] = []
    with manifest_csv.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            entries.append(
                ManifestEntry(
                    id=str(row.get("id", "")).strip(),
                    subject=str(row.get("subject", "")).strip(),
                    year=str(row.get("year", "")).strip(),
                    paper_type=str(row.get("paperType", "")).strip(),
                    title=str(row.get("title", "")).strip(),
                    language=str(row.get("language", "")).strip(),
                    rel_path=str(row.get("path", "")).strip(),
                    bytes=int(row.get("bytes") or 0),
                    slug=str(row.get("slug", "")).strip(),
                )
            )
    return entries


def lookup_manifest_by_id(
    manifest_id: str | int,
    manifest_csv: Path = MANIFEST_CSV,
) -> ManifestEntry:
    """Find a unique manifest entry by its numeric/string id."""
    target = str(manifest_id).strip()
    for entry in load_manifest(manifest_csv):
        if entry.id == target:
            return entry
    raise KeyError(f"Manifest id {target!r} not found in {manifest_csv}")


def parse_page_spec(spec: str, total_pages: int) -> list[int]:
    """Parse 1-based page spec like '2,4-6,10' into sorted unique page numbers."""
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_str, b_str = part.split("-", 1)
            a, b = int(a_str.strip()), int(b_str.strip())
            if a > b:
                a, b = b, a
            for p in range(a, b + 1):
                if 1 <= p <= total_pages:
                    pages.add(p)
        else:
            p = int(part)
            if 1 <= p <= total_pages:
                pages.add(p)
    return sorted(pages)


def _read_png_dimensions(png_path: Path) -> tuple[int, int]:
    """Read (width, height) directly from a PNG IHDR header (zero extra deps)."""
    with png_path.open("rb") as f:
        header = f.read(24)
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a valid PNG file: {png_path}")
    width = int.from_bytes(header[16:20], "big")
    height = int.from_bytes(header[20:24], "big")
    return width, height


def render_pdf_pages(
    pdf_path: Path,
    out_dir: Path,
    pages: Iterable[int] | None = None,
    dpi: int = DEFAULT_DPI,
    max_side: int = DEFAULT_MAX_SIDE,
    force: bool = False,
) -> list[RenderedPage]:
    """Render selected (or all) 1-based pages of a PDF to PNG files.

    Output filenames follow `p01.png`, `p02.png`, ...
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    out_dir.mkdir(parents=True, exist_ok=True)

    pymupdf = _import_pymupdf()
    results: list[RenderedPage] = []

    with pymupdf.open(str(pdf_path)) as doc:
        total = len(doc)
        if pages is None:
            target_pages = list(range(1, total + 1))
        else:
            target_pages = sorted({int(p) for p in pages})
            for p in target_pages:
                if p < 1 or p > total:
                    raise ValueError(
                        f"Page {p} out of range for {pdf_path.name} (1..{total})"
                    )

        for pno in target_pages:
            out_path = out_dir / f"p{pno:02d}.png"
            if out_path.exists() and not force:
                try:
                    w, h = _read_png_dimensions(out_path)
                    if max_side <= 0 or max(w, h) <= max_side + 2:
                        results.append(
                            RenderedPage(
                                page=pno,
                                path=str(out_path),
                                width=w,
                                height=h,
                                dpi=dpi,
                                max_side=max_side,
                                cached=True,
                            )
                        )
                        continue
                except ValueError:
                    pass  # Corrupt cache file; re-render

            page = doc[pno - 1]
            rect = page.rect
            zoom = dpi / 72.0
            if max_side and max_side > 0:
                long_edge_pt = max(rect.width, rect.height)
                if long_edge_pt > 0:
                    zoom = min(zoom, max_side / long_edge_pt)

            mat = pymupdf.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            pix.save(str(out_path))
            results.append(
                RenderedPage(
                    page=pno,
                    path=str(out_path),
                    width=pix.width,
                    height=pix.height,
                    dpi=dpi,
                    max_side=max_side,
                    cached=False,
                )
            )

    return results


def render_svg_to_png(
    svg_path: Path,
    out_png: Path,
    *,
    max_side: int = 1400,
    force: bool = False,
) -> Path:
    """Render an SVG vector diagram to a white-background PNG via PyMuPDF."""
    svg_path = Path(svg_path)
    out_png = Path(out_png)
    if not svg_path.exists():
        raise FileNotFoundError(f"SVG not found: {svg_path}")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    if out_png.exists() and not force:
        try:
            _read_png_dimensions(out_png)
            return out_png
        except ValueError:
            pass

    pymupdf = _import_pymupdf()
    with pymupdf.open(str(svg_path)) as svg_doc:
        pdf_bytes = svg_doc.convert_to_pdf()
    with pymupdf.open("pdf", pdf_bytes) as pdf_doc:
        page = pdf_doc[0]
        rect = page.rect
        long_edge = max(rect.width, rect.height, 1.0)
        zoom = min(3.0, max_side / long_edge) if max_side > 0 else 2.0
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        pix.save(str(out_png))
    return out_png


def encode_png_base64(png_path: Path) -> str:
    """Read a PNG file and return its raw base64 string."""
    data = Path(png_path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError(f"Expected PNG bytes in {png_path}")
    return base64.b64encode(data).decode("ascii")


def encode_png_data_url(png_path: Path) -> str:
    """Return an OpenAI-compatible data URL for a PNG image."""
    return f"data:image/png;base64,{encode_png_base64(png_path)}"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render HKDSE PDF pages to PNG via PyMuPDF."
    )
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--pdf", type=Path, help="Direct path to a PDF file.")
    src.add_argument(
        "--manifest-id",
        type=str,
        help="Manifest id from dsepaper_hk/manifest.csv.",
    )
    ap.add_argument(
        "--pdf-root",
        type=Path,
        default=PDF_ROOT,
        help="Root directory of dsepaper_hk (contains manifest.csv).",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Directory to write p01.png, p02.png, ...",
    )
    ap.add_argument(
        "--pages",
        type=str,
        default=None,
        help="Optional 1-based page list/ranges, e.g. '2-5,10'. Default: all.",
    )
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI, help=f"Target render DPI (default {DEFAULT_DPI}).")
    ap.add_argument(
        "--max-side",
        type=int,
        default=DEFAULT_MAX_SIDE,
        help=f"Cap PNG long edge in pixels (0 = no cap). Default {DEFAULT_MAX_SIDE}.",
    )
    ap.add_argument(
        "--force",
        action="store_true",
        help="Re-render even if PNG already exists.",
    )
    ap.add_argument("--json", action="store_true", help="Output JSON summary.")
    args = ap.parse_args(argv)

    if args.manifest_id:
        entry = lookup_manifest_by_id(
            args.manifest_id, manifest_csv=args.pdf_root / "manifest.csv"
        )
        pdf_path = entry.resolve_path(args.pdf_root)
    else:
        pdf_path = args.pdf

    pages_list: list[int] | None = None
    if args.pages:
        pymupdf = _import_pymupdf()
        with pymupdf.open(str(pdf_path)) as doc:
            pages_list = parse_page_spec(args.pages, len(doc))

    rendered = render_pdf_pages(
        pdf_path=pdf_path,
        out_dir=args.out_dir,
        pages=pages_list,
        dpi=args.dpi,
        max_side=args.max_side,
        force=args.force,
    )

    if args.json:
        print(
            json.dumps(
                {
                    "pdf": str(pdf_path),
                    "out_dir": str(args.out_dir),
                    "count": len(rendered),
                    "pages": [asdict(r) for r in rendered],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        n_cached = sum(1 for r in rendered if r.cached)
        n_new = len(rendered) - n_cached
        dims = f"{rendered[0].width}x{rendered[0].height}" if rendered else "n/a"
        print(
            f"Rendered {pdf_path.name} -> {args.out_dir} "
            f"({len(rendered)} pages: {n_new} new, {n_cached} cached; sample {dims})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
