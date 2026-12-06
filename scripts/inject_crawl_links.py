#!/usr/bin/env python3
"""喺 /hub/ 同 /hub/math/ 尾部加「網站地圖」靜態內鏈區塊（SEO，Kin 2026-12-06 批）。

目的：/hub/ 係唯一有機會被收錄嘅頁，但原本靜態連結只有 /math/ 一條；2092 個
/hub/math/** 頁冇任何可爬入口。呢個區塊一次過補上：
  - 單元入口：/math/、/math/core/、/math/m1/、/math/m2/
  - 必修逐年：/hub/math/<年>/（＋PP／SP）
  - M1／M2 逐年卷頁：/m1/<年>/paper-1-en/、/m2/<年>/paper-1-en/
  - 全科工具：/topics/、/stats/
冪等：SEO-CRAWL-LINKS:START/END 標記，重跑只會替換中間內容。
用法：python3 scripts/inject_crawl_links.py [--write]
"""
from __future__ import annotations

import argparse
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
START = "<!-- SEO-CRAWL-LINKS:START -->"
END = "<!-- SEO-CRAWL-LINKS:END -->"

YEAR_DIRS = sorted(p.name for p in (DOCS / "hub" / "math").iterdir()
                   if p.is_dir() and re.fullmatch(r"\d{4}", p.name))
M1_YEARS = sorted(p.name for p in (DOCS / "m1").iterdir()
                  if p.is_dir() and re.fullmatch(r"\d{4}", p.name))
M2_YEARS = sorted(p.name for p in (DOCS / "m2").iterdir()
                  if p.is_dir() and re.fullmatch(r"\d{4}", p.name))


def block() -> str:
    units = ["<strong>單元：</strong>",
             '<a href="/math/">數學總覽</a>', '<a href="/math/core/">必修（Core）</a>',
             '<a href="/math/m1/">M1</a>', '<a href="/math/m2/">M2</a>',
             '<a href="/hub/math/">必修研究站</a>', '<a href="/topics/">課題索引</a>',
             '<a href="/stats/">答對率統計</a>']
    core = ["<strong>必修逐年：</strong>"] + [f'<a href="/hub/math/{y}/">{y}</a>' for y in YEAR_DIRS]
    core += ['<a href="/hub/math/PP/">樣本試卷</a>', '<a href="/hub/math/SP/">練習卷</a>']
    m1 = ["<strong>M1 逐年：</strong>"] + [f'<a href="/m1/{y}/paper-1-en/">{y}</a>' for y in M1_YEARS]
    m2 = ["<strong>M2 逐年：</strong>"] + [f'<a href="/m2/{y}/paper-1-en/">{y}</a>' for y in M2_YEARS]
    rows = "\n".join(
        '<p style="margin:6px 0;font-size:13px;line-height:1.9;">' + " ".join(r) + "</p>"
        for r in (units, core, m1, m2)
    )
    return (
        f"{START}\n"
        '<section aria-label="網站地圖" style="margin:20px auto 30px;max-width:860px;padding:0 16px;color:#9fb0c9;">\n'
        "<h2 style=\"font-size:15px;margin:0 0 8px;\">網站地圖</h2>\n"
        f"{rows}\n"
        "</section>\n"
        f"{END}\n"
    )


def inject(path: pathlib.Path) -> bool:
    s = path.read_text(encoding="utf-8")
    orig = s
    body = block()
    s = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", s, flags=re.S)
    marker = "</body>"
    if marker not in s:
        return False
    s = s.replace(marker, body + marker, 1)
    if s != orig:
        path.write_text(s, encoding="utf-8")
        return True
    return False


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    targets = [DOCS / "hub" / "index.html", DOCS / "hub" / "math" / "index.html"]
    for t in targets:
        rel = t.relative_to(ROOT).as_posix()
        if not t.exists():
            print(rel, "不存在，跳過")
            continue
        if not a.write:
            print(rel, "（dry run）")
            continue
        print(rel, "→", "已更新" if inject(t) else "無變更")


if __name__ == "__main__":
    main()
