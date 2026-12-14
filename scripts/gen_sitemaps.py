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
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
BASE = "https://hkdse.exampaper.cloud"
TODAY = datetime.date.today().isoformat()

HEAD = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
TAIL = "</urlset>\n"


def git_lastmod_map() -> dict[str, str]:
    """repo 相對路徑 → 最後一次 commit 日期（新→舊一次過掃 git log）。

    lastmod 必須反映真實內容改動：舊版一律寫「今日」，令 1968 條 URL 每日都
    自稱更新，Google 會學識忽略 lastmod，重新提交亦變成無意義嘅噪音。
    """
    out = subprocess.run(
        ["git", "-C", str(ROOT), "log", "--pretty=format:%cs", "--name-only", "--"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout or ""
    m: dict[str, str] = {}
    date = TODAY
    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", line):
            date = line
        elif line not in m:  # 新→舊，所以第一次見到就係最新
            m[line] = date
    return m


LASTMOD: dict[str, str] = {}


def url_entry(loc: str, priority: str, changefreq: str = "monthly", src: str = "") -> str:
    lastmod = LASTMOD.get(src, TODAY)
    return (
        "  <url>\n"
        f"    <loc>{loc}</loc>\n"
        f"    <lastmod>{lastmod}</lastmod>\n"
        f"    <changefreq>{changefreq}</changefreq>\n"
        f"    <priority>{priority}</priority>\n"
        "  </url>\n"
    )


def question_urls() -> list[tuple[str, str]]:
    out = []
    skipped = 0
    for f in sorted(DOCS.glob("hub/math/*/paper-*/q*/index.html")):
        head = f.read_text(encoding="utf-8")[:4000]
        if re.search(r'name="robots" content="[^"]*noindex', head):
            skipped += 1
            continue
        rel = f.parent.relative_to(DOCS).as_posix()
        out.append((f"{BASE}/{rel}/", f.relative_to(ROOT).as_posix()))
    print(f"略過 noindex 單題頁 {skipped} 條")
    return out


def topic_urls() -> list[tuple[str, str]]:
    out = []
    for d in sorted((DOCS / "topics").iterdir()):
        if d.is_dir() and (d / "index.html").exists() and re.fullmatch(r"[a-z0-9-]+", d.name):
            out.append((f"{BASE}/topics/{d.name}/", (d / "index.html").relative_to(ROOT).as_posix()))
    return out


def build(urls: list[tuple[str, str]], priority: str) -> str:
    return HEAD + "".join(url_entry(u, priority, src=s) for u, s in urls) + TAIL


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    q = question_urls()
    t = topic_urls()
    LASTMOD.clear()
    LASTMOD.update(git_lastmod_map())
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
