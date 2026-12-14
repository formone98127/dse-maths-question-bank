#!/usr/bin/env python3
"""審全站內部連結：docs/**/*.html 內所有 href="/..." 是否對應真實檔案。

用途：每週 SEO 檢視跑一次，捉「批量字串替換改壞路徑」呢類死連結
（歷史上試過 /math/ → /hub/math/ 全站替換，連 /questions/math/、/papers/math/
一齊改成 /questions/hub/math/、/papers/hub/math/，做成 3,000+ 條 404）。

用法：
  python3 scripts/audit_internal_links.py            # 只報告
  python3 scripts/audit_internal_links.py --fix      # 自動修可確定的（/math/<x>/ → /hub/math/<x>/、
                                                    # /hub/math/<y>/paper-N/qX/ → paper-N-en|zh）

/papers/*.pdf 係伺服器上的二進位檔（唔在 repo），改為對 deploy_manifest.tsv 驗。
"""
import collections
import os
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
MANIFEST = REPO / "deploy_manifest.tsv"


def pdf_set():
    s = set()
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            if "\t" in line:
                s.add("/" + line.split("\t", 1)[1].strip())
    return s


PDFS = pdf_set()


def exists(h):
    if h.startswith("/papers/"):
        return h in PDFS
    cand = [DOCS / (h.lstrip("/") + "index.html")] if h.endswith("/") else [
        DOCS / h.lstrip("/"), DOCS / (h.lstrip("/") + "/index.html")]
    return any(c.exists() for c in cand)


def suggest(h):
    if exists(h):
        return h
    if h.startswith("/math/"):
        alt = "/hub" + h
        if exists(alt):
            return alt
    m = re.match(r"^/hub/math/([^/]+)/paper-(\d+)([a-z]?)/(q\d+)/$", h)
    if m:
        y, p, _sfx, q = m.groups()
        for s in ("-en", "-zh", "m-en", "m-zh", ""):
            c = f"/hub/math/{y}/paper-{p}{s}/{q}/"
            if exists(c):
                return c
    return None


def main():
    fix = "--fix" in sys.argv
    dead = collections.Counter()
    sample = {}
    fixed = collections.Counter()
    for p in DOCS.rglob("*.html"):
        # 本地預覽快取（例如 .hyperframes）唔係公開頁，唔計入死連結。
        if any(part.startswith(".") for part in p.relative_to(DOCS).parts):
            continue
        s = p.read_text(encoding="utf-8", errors="ignore")
        hrefs = set(re.findall(r'href="(/[^"#?]*)"', s))
        bad = [h for h in hrefs if not h.startswith("//") and not exists(h)]
        if not bad:
            continue
        out = s
        for h in bad:
            n = suggest(h) if fix else None
            if n:
                out = out.replace(f'href="{h}"', f'href="{n}"')
                fixed[(h, n)] += 1
            else:
                key = re.sub(r"/[0-9]{4}/", "/<y>/", h)
                dead[key] += 1
                sample.setdefault(key, (str(p.relative_to(REPO)), h))
        if out != s:
            p.write_text(out, encoding="utf-8")
    if fixed:
        print(f"已修 {sum(fixed.values())} 條（{len(fixed)} 個 pattern）")
        for (a, b), c in fixed.most_common(10):
            print(f"  {c:4d} {a} -> {b}")
    print(f"仍然死連結：{sum(dead.values())} 條（{len(dead)} 個 pattern）")
    for k, c in dead.most_common(20):
        print(f"  {c:5d} {k}   e.g. {sample[k]}")
    return 1 if dead else 0


if __name__ == "__main__":
    sys.exit(main())
