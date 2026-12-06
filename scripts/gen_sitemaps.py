#!/usr/bin/env python3
"""重建 sitemap-questions.xml 同 sitemap-topics.xml（由 repo 實檔生成，唔靠舊部署遺留）。

背景：呢兩個 sitemap 曾經只存在於伺服器（部署遺留），repo 冇檔 → 每次全站部署都漂移，
而且 sitemap-questions.xml 內含 896 條已 301 的舊 /questions/ URL（SEO 毒）。
現在一律指向 canonical /hub/math/<year>/paper-<n>/q<n>/ 同 /topics/<slug>/。

用法：
    python3 scripts/gen_sitemaps.py            # dry run
    python3 scripts/gen_sitemaps.py --write
"""
from __future__ import annotations

import argparse
import datetime
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://hkdse.exampaper.cloud"
TODAY = datetime.date.today().isoformat()

HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
TAIL = "</urlset>\n"


def url_entry(loc: str, priority: str, changefreq: str = "monthly") -> str:
    return (
        "  <url>\n"
        f"    <loc>{loc}</loc>\n"
        f"    <lastmod>{TODAY}</lastmod>\n"
        f"    <changefreq>{changefreq}</changefreq>\n"
        f"    <priority>{priority}</priority>\n"
        "  </url>\n"
    )


def question_urls() -> list[str]:
    out = []
    for f in sorted(DOCS.glob("hub/math/*/paper-*/q*/index.html")):
        rel = f.parent.relative_to(DOCS).as_posix()
        out.append(f"{BASE}/{rel}/")
    return out


def topic_urls() -> list[str]:
    out = []
    for d in sorted((DOCS / "topics").iterdir()):
        if d.is_dir() and (d / "index.html").exists() and re.fullmatch(r"[a-z0-9-]+", d.name):
            out.append(f"{BASE}/topics/{d.name}/")
    return out


def build(urls: list[str], priority: str) -> str:
    return HEAD + "".join(url_entry(u, priority) for u in urls) + TAIL


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    q = question_urls()
    t = topic_urls()
    jobs = {
        DOCS / "sitemap-questions.xml": build(q, "0.6"),
        DOCS / "sitemap-topics.xml": build(t, "0.7"),
    }
    for path, xml in jobs.items():
        print(f"{path.relative_to(ROOT)}  {len(xml)} bytes")
        if a.write:
            path.write_text(xml, encoding="utf-8")
    print(f"題目頁 {len(q)} 條、課題頁 {len(t)} 條")
    if not a.write:
        print("(dry run — 加 --write 才寫入)")


if __name__ == "__main__":
    main()
