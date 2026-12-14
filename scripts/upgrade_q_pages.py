#!/usr/bin/env python3
"""升級 /hub/math/**/q*/index.html 題目頁（SEO，Kin 2026-12-06 批准全做）：

1. title / og:title / twitter:title / <h1> / meta description / JSON-LD headline
   改成 Kin 批准格式：`{year} DSE 數學 P{paper} Q{q} 答案＋詳解[｜答對率 N%]｜DSE Hub`
2. 有官方答對率（docs/data.js answer_pct，P2 為主）就在 h1 後插雙色 pct bar。
3. h1 後插入「上一題 / 返卷目錄 / 下一題」靜態導航（爬行鏈 + UX），冪等標記。

用法：
    python3 scripts/upgrade_q_pages.py            # dry run
    python3 scripts/upgrade_q_pages.py --write
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
QDIR = DOCS / "hub" / "math"
PCT_FILE = pathlib.Path("/tmp/q_pct.json")
BASE = "https://hkdse.exampaper.cloud"

NAV_START = "<!-- QNAV:START -->"
NAV_END = "<!-- QNAV:END -->"
PCT_START = "<!-- QPCT:START -->"
PCT_END = "<!-- QPCT:END -->"

PAPER_LABEL = {"paper-1": "P1", "paper-1-en": "P1", "paper-2": "P2", "paper-2-en": "P2"}


def load_pct() -> dict:
    if not PCT_FILE.exists():
        return {}
    raw = json.loads(PCT_FILE.read_text(encoding="utf-8"))
    out = {}
    for k, v in raw.items():
        y, p, q = k.split("|")
        out[(y, f"paper-{p}", q)] = int(v)
    return out


def pct_bar(pct: int) -> str:
    return (
        f'{PCT_START}<p class="pct" style="margin:6px 0 10px;font-size:14px;">歷年考生答對率：'
        f'<strong>{pct}%</strong>（官方統計）'
        f'<span class="pct-scale" style="display:inline-flex;width:90px;height:8px;border-radius:4px;overflow:hidden;margin-left:8px;vertical-align:middle;">'
        f'<span style="width:{pct}%;background:#33a852;"></span>'
        f'<span style="width:{100 - pct}%;background:#e5533d;"></span>'
        f"</span></p>{PCT_END}"
    )


def new_title(year: str, paper: str, q: str, pct: int | None) -> str:
    en = paper.endswith("-en")
    t = f"{year} DSE 數學 {PAPER_LABEL.get(paper, paper.upper())} Q{q} 答案＋詳解"
    if pct:
        t += f"｜答對率 {pct}%"
    if en:
        t += "（英文卷）"
    return t + "｜DSE Hub"


def page_is_rich(html: str) -> bool:
    """有完整解題步驟同常錯分析，而且正文夠長，先准搜尋引擎收錄。"""
    m = re.search(r"<main\b[^>]*>(.*)</main>", html, re.S | re.I)
    chunk = m.group(1) if m else html
    has_steps = any(k in chunk for k in ("解題步驟", "逐步", "深度分析", "詳解"))
    has_traps = any(k in chunk for k in ("常錯", "常見錯誤", "常見失分", "陷阱", "誘答"))
    text = re.sub(r"<script\b[^>]*>.*?</script>", " ", chunk, flags=re.S | re.I)
    text = re.sub(r"<style\b[^>]*>.*?</style>", " ", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\s+", "", text)
    return len(text) >= 300 and has_steps and has_traps


def apply_robots(html: str, rich: bool) -> str:
    robots = "index, follow, max-image-preview:large" if rich else "noindex, follow"
    gbot = "index, follow" if rich else "noindex, follow"
    if re.search(r'<meta name="robots" content="', html):
        html = re.sub(r'(<meta name="robots" content=")[^"]*(")', rf"\g<1>{robots}\g<2>", html, count=1)
    else:
        html = html.replace("</title>", f'</title>\n<meta name="robots" content="{robots}">', 1)
    if re.search(r'<meta name="googlebot" content="', html):
        html = re.sub(r'(<meta name="googlebot" content=")[^"]*(")', rf"\g<1>{gbot}\g<2>", html, count=1)
    return html


def fill_empty_alts(html: str, year: str, paper: str, q: str) -> str:
    label = f"{year} DSE 數學 {PAPER_LABEL.get(paper, paper)} 第 {q} 題概念圖 concept diagram"
    n = {"i": 0}

    def repl(m):
        tag = m.group(0)
        n["i"] += 1
        alt = label if n["i"] == 1 else f"{label}（圖 {n['i']} figure {n['i']}）"
        if re.search(r'\balt\s*=\s*""', tag):
            return re.sub(r'\balt\s*=\s*""', f'alt="{alt}"', tag, count=1)
        if not re.search(r"\balt\s*=", tag):
            if tag.endswith("/>"):
                return tag[:-2] + f' alt="{alt}"/>'
            return tag[:-1] + f' alt="{alt}">'
        return tag

    return re.sub(r"<img\b[^>]*>", repl, html, flags=re.I)


def process(path: pathlib.Path, pct_map: dict, write: bool) -> tuple[bool, str]:
    rel = path.parent.relative_to(DOCS).as_posix()
    m = re.match(r"hub/math/([A-Za-z0-9]{2,4})/(paper-[a-z0-9-]+)/q(\d+)$", rel)
    if not m:
        return False, "路徑唔合格式"
    year, paper, q = m.group(1), m.group(2), m.group(3)
    pct = pct_map.get((year, paper, q))
    year_label = year if year.isdigit() else {"PP": "樣本試卷", "SP": "練習卷"}.get(year, year)
    title = new_title(year_label, paper, q, pct)
    s = path.read_text(encoding="utf-8")
    orig = s

    # 1) title / og / twitter / h1 / description / JSON-LD headline
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1, flags=re.S)
    s = re.sub(r'(<meta property="og:title" content=")[^"]*(")', rf"\g<1>{title}\g<2>", s, count=1)
    s = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")', rf"\g<1>{title}\g<2>", s, count=1)
    s = re.sub(r"<h1>.*?</h1>", f"<h1>{title.replace('｜DSE Hub', '')}</h1>", s, count=1, flags=re.S)
    desc = f"{year_label} DSE 數學 {PAPER_LABEL.get(paper, paper.upper())} Q{q}：逐步詳解、正確答案、考點分析與常見錯誤"
    if pct:
        desc += f"，官方答對率 {pct}%"
    if paper.endswith("-en"):
        desc += "（英文卷版本）"
    s = re.sub(r'(<meta name="description" content=")[^"]*(")', rf"\g<1>{desc}\g<2>", s, count=1)
    s = re.sub(r'("headline"\s*:\s*")[^"]*(")', rf"\g<1>{title.replace('｜DSE Hub', '')}\g<2>", s, count=1)

    # 2) pct bar（插喺 </header> 之前；冪等：先移除舊 marker）
    s = re.sub(re.escape(PCT_START) + r".*?" + re.escape(PCT_END) + r"\n?", "", s, flags=re.S)
    if pct:
        s = s.replace("</header>", pct_bar(pct) + "</header>", 1)

    # 3) prev / 卷目錄 / next 導航（插喺 </header> 之後；冪等）
    s = re.sub(re.escape(NAV_START) + r".*?" + re.escape(NAV_END) + r"\n?", "", s, flags=re.S)
    siblings = sorted([p for p in path.parent.parent.glob("q*") if re.fullmatch(r"q\d+", p.name)], key=lambda p: int(p.name[1:]))
    nums = [str(int(p.name[1:])) for p in siblings]
    qn = str(int(q))
    i = nums.index(qn)
    parts = ['<nav aria-label="題目導航" style="margin:10px 0 18px;font-size:14px;display:flex;gap:14px;flex-wrap:wrap;">']
    if i > 0:
        parts.append(f'<a href="../q{nums[i - 1]}/">← 第 {nums[i - 1]} 題</a>')
    parts.append(f'<a href="../">返 {year_label} {PAPER_LABEL.get(paper, paper.upper())} 卷目錄</a>')
    if i < len(nums) - 1:
        parts.append(f'<a href="../q{nums[i + 1]}/">第 {nums[i + 1]} 題 →</a>')
    parts.append("</nav>")
    nav = NAV_START + "".join(parts) + NAV_END
    s = s.replace("</header>", "</header>\n" + nav, 1)

    s = apply_robots(s, page_is_rich(orig))
    s = fill_empty_alts(s, year, paper, q)

    if s != orig:
        if write:
            path.write_text(s, encoding="utf-8")
        return True, title
    return False, title


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    pct_map = load_pct()
    pages = sorted(QDIR.glob("*/*/q*/index.html"))
    changed = 0
    for p in pages:
        ok, title = process(p, pct_map, a.write)
        if ok:
            changed += 1
        if changed <= 3 or not ok:
            print(("改" if ok else "跳"), p.parent.relative_to(DOCS).as_posix(), "|", title[:70])
    print(f"\n共 {len(pages)} 頁，將改 {changed} 頁")
    if not a.write:
        print("(dry run — 加 --write 才寫入)")


if __name__ == "__main__":
    main()
