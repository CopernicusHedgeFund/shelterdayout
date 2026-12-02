#!/usr/bin/env python3
"""On-demand page reader for monthly upkeep runs that have no WebFetch.
Reads the given URLs (shelters' own sites / government pages) with the same polite fetcher as
phone_fill.py (robots.txt respected, per-site pacing, directories blocked) and saves each page's
text and links to out/pages.json on the page-reader branch. Read-only: never edits listings.
Usage: python3 tools/page_reader.py URL [URL ...]   (or URLS env var, whitespace-separated)"""
import json, os, re, sys, concurrent.futures as cf
from urllib.parse import urljoin, urlparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phone_fill as pf
from program_scan import text_of


def page_links(base, html):
    out = []
    for m in re.finditer(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        u = urljoin(base, m.group(1).strip())
        if u.startswith("http"):
            label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()[:80]
            out.append([label, u])
    seen, uniq = set(), []
    for l in out:
        if l[1] not in seen:
            seen.add(l[1]); uniq.append(l)
    return uniq[:250]


def read(u):
    if pf.BLOCK.search(u):
        return {"url": u, "ok": False, "why": "blocked source"}
    r = pf.get(u)
    if not r:
        return {"url": u, "ok": False, "why": getattr(pf._why, "last", "did not load")}
    final, html = r
    tels = sorted(set(re.findall(r'href=["\']tel:([^"\']+)', html, re.I)))
    mails = sorted(set(re.findall(r'href=["\']mailto:([^"\'?]+)', html, re.I)))
    return {"url": u, "final": final, "ok": True, "text": text_of(html)[:20000],
            "tel_links": tels[:20], "mailto": mails[:20], "links": page_links(final, html)}


def main():
    urls = sys.argv[1:] or os.environ.get("URLS", "").split()
    urls = list(dict.fromkeys(u for u in urls if u.startswith("http")))[:120]
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(read, urls))
    Path("out").mkdir(exist_ok=True)
    Path("out/pages.json").write_text(json.dumps(res, indent=1))
    print(sum(r["ok"] for r in res), "of", len(res), "pages read")


if __name__ == "__main__":
    main()
