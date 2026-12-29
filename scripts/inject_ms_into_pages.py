#!/usr/bin/env python3
"""Inject official MS (解答) content into static question pages.

Reads docs/data.js (window.QB), matches 解答 entries by (year, paper, qno)
with String() semantics and bilingual preference (zh for paper-1/2, en for
paper-1-en/paper-2-en, falling back to any available MS), renders math via
build_seo.render_math_in_html, and injects an idempotent <!--MS-INJECT-->
section into docs/math/core/<year>/paper-<n>[-en]/q<q>/index.html.

Usage:
  python3 scripts/inject_ms_into_pages.py            # dry run, all years
  python3 scripts/inject_ms_into_pages.py --write    # write all
  python3 scripts/inject_ms_into_pages.py --write --year 2023
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
sys.path.insert(0, ROOT)
from build_seo import render_math_in_html  # noqa: E402

MARK_START = "<!--MS-INJECT:START-->"
MARK_END = "<!--MS-INJECT:END-->"

PAPER_BY_PATH = {
    "paper-1": "Paper 1", "paper-1-en": "Paper 1",
    "paper-2": "Paper 2", "paper-2-en": "Paper 2",
}


def detect_lang(s):
    raw = str(s.get("lang") or "").strip().lower()
    if raw in ("en", "英文", "eng"):
        return "en"
    if raw in ("zh", "中文", "chi"):
        return "zh"
    f = str(s.get("file") or "")
    if re.search(r"英文|_EN|\(ENG?\)", f, re.I):
        return "en"
    if re.search(r"中文|CHI|_ZH", f, re.I):
        return "zh"
    return "zh" if len(re.findall(r"[\u4e00-\u9fff]", str(s.get("html") or ""))) > 8 else "en"


def load_solutions():
    out = subprocess.run(
        ["node", "-e",
         "const fs=require('fs');"
         "const d=new Function('window',fs.readFileSync('docs/data.js','utf8')+';return window.QB;')({});"
         "const sol=d.questions.filter(q=>q.type==='解答');"
         "console.log(JSON.stringify(sol.map(s=>({year:String(s.year),paper:String(s.paper),qno:String(s.qno),lang:s.lang||'',file:s.file||'',html:s.html||''}))));"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    sol = json.loads(out.stdout.strip())
    index = {}
    for s in sol:
        if s["html"].strip():
            key = (s["year"], s["paper"], s["qno"])
            lang = detect_lang(s)
            bucket = index.setdefault(key, {})
            bucket.setdefault(lang, s["html"])
    return index


def page_dirs(only_year=None):
    base = os.path.join(DOCS, "math", "core")
    for year in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        ydir = os.path.join(base, year)
        if not os.path.isdir(ydir) or not year.isdigit():
            continue
        if only_year and year != only_year:
            continue
        for paper in sorted(os.listdir(ydir)):
            pdir = os.path.join(ydir, paper)
            label = PAPER_BY_PATH.get(paper)
            if not label or not os.path.isdir(pdir):
                continue
            want_lang = "en" if paper.endswith("-en") else "zh"
            for q in sorted(os.listdir(pdir)):
                qdir = os.path.join(pdir, q)
                page = os.path.join(qdir, "index.html")
                m = re.fullmatch(r"q(\d+)", q)
                if m and os.path.isfile(page):
                    yield page, year, label, m.group(1), want_lang


def build_section(ms_html):
    rendered, _, _ = render_math_in_html(ms_html)
    return (
        f'{MARK_START}\n'
        f'<section class="ms-inject" aria-label="評卷參考 Marking Scheme">\n'
        f'  <h2>評卷參考（官方 Marking Scheme）</h2>\n'
        f'  <p style="font-size:13px;color:#555;">以下為考評局官方評卷參考整理：每步得分位置（1M／1A 等）照錄，方便對照自己嘅做法喺邊步攞分。</p>\n'
        f'  {rendered}\n'
        f'</section>\n'
        f'{MARK_END}'
    )


def inject(page, ms_html):
    s = open(page, encoding="utf-8").read()
    s = re.sub(re.escape(MARK_START) + r".*?" + re.escape(MARK_END), "", s, flags=re.S)
    section = build_section(ms_html)
    if "</footer>" in s:
        return s.replace("</footer>", section + "\n</footer>", 1), True
    if s.rstrip().endswith("</html>"):
        return s.replace("</body>", section + "\n</body>", 1), True
    return None, False


def main():
    write = "--write" in sys.argv
    only_year = None
    if "--year" in sys.argv:
        only_year = sys.argv[sys.argv.index("--year") + 1]
    index = load_solutions()
    n_pages = n_hit = n_written = n_skip = n_exact = n_fallback = 0
    for page, year, paper, qno, want_lang in page_dirs(only_year):
        n_pages += 1
        bucket = index.get((year, paper, qno))
        if not bucket:
            n_skip += 1
            continue
        if want_lang in bucket:
            ms = bucket[want_lang]
            n_exact += 1
        else:
            ms = next(iter(bucket.values()))
            n_fallback += 1
        result, ok = inject(page, ms)
        if not ok:
            print(f"  !! 無 footer/body 錨點：{page}")
            continue
        n_hit += 1
        if write:
            open(page, "w", encoding="utf-8").write(result)
            n_written += 1
    mode = "WRITE" if write else "DRY-RUN"
    print(f"[{mode}] 頁數={n_pages} 有MS配對={n_hit} (同語={n_exact} fallback={n_fallback}) 無MS={n_skip} 已寫={n_written}")


if __name__ == "__main__":
    main()
