#!/usr/bin/env python3
"""Find each shelter's Instagram and Facebook handles on the shelter's OWN website, so the daily social posts
can tag the shelter they spotlight (an @mention on Instagram).

Rules: only the shelter's own site (the listed page and its home page), robots.txt respected, one request at
a time per site with a pause. A handle is used only when the site links to it (the usual social icons in the
header or footer); share buttons, post links and Meta's own pages are ignored. Nothing is guessed.
Shelters checked in the last 90 days are skipped, so the weekly run only looks at new or stale ones.
Writes data/social_handles.json: {"org|city|ST": {"ig": "handle", "fb": "page", "checked": "YYYY-MM-DD"}}.
Usage: python3 tools/social_handles.py [STATE ...]"""
import json, re, sys, glob, collections, datetime
import concurrent.futures as cf
from urllib.parse import urlparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phone_fill as pf   # reuse its polite fetcher (robots.txt, per-site lock, pauses)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "social_handles.json"
IG = re.compile(r"""href=["']https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{2,30})/?(?:\?[^"']*)?["']""", re.I)
FB = re.compile(r"""href=["']https?://(?:www\.|m\.|web\.)?facebook\.com/([A-Za-z0-9.\-]{3,60})/?(?:\?[^"']*)?["']""", re.I)
IG_SKIP = {"p", "explore", "accounts", "reel", "reels", "stories", "tv", "direct", "about", "developer", "legal", "instagram", "share"}
FB_SKIP = {"sharer", "sharer.php", "share", "share.php", "dialog", "plugins", "tr", "pages", "groups", "events", "photo.php",
           "profile.php", "watch", "login", "help", "policies", "privacy", "facebook", "home.php", "people", "hashtag", "story.php"}


def key(r):
    return f"{(r.get('org') or '').strip().lower()}|{(r.get('city') or '').strip().lower()}|{(r.get('state') or '').strip().upper()}"


def handles(html):
    ig = collections.Counter(h for h in IG.findall(html) if h.lower() not in IG_SKIP and not h.endswith("."))
    fb = collections.Counter(h for h in FB.findall(html) if h.lower() not in FB_SKIP)
    return ig, fb


def look(r):
    url = (r.get("url") or "").strip()
    if not url.startswith("http") or pf.BLOCK.search(url):
        return key(r), None
    p = urlparse(url); home = f"{p.scheme}://{p.netloc}/"
    ig, fb = collections.Counter(), collections.Counter()
    for u in dict.fromkeys([url, home]):
        got = pf.get(u)
        if got:
            a, b = handles(got[1]); ig += a; fb += b
    soc = (r.get("url_social") or "")
    m = re.search(r"facebook\.com/([A-Za-z0-9.\-]{3,60})", soc)
    if m and m.group(1).lower() not in FB_SKIP:
        fb[m.group(1)] += 1
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]{2,30})", soc)
    if m and m.group(1).lower() not in IG_SKIP:
        ig[m.group(1)] += 1
    out = {}
    if ig: out["ig"] = ig.most_common(1)[0][0]
    if fb: out["fb"] = fb.most_common(1)[0][0]
    return key(r), out


def main():
    states = {s.upper() for s in sys.argv[1:]}
    have = json.loads(OUT.read_text()) if OUT.exists() else {}
    today = datetime.date.today()
    stale = (today - datetime.timedelta(days=90)).isoformat()
    rows, seen = [], set()
    for f in sorted(glob.glob(str(ROOT / "data" / "sweep" / "*.json"))):
        if states and Path(f).stem.upper() not in states:
            continue
        for r in json.loads(Path(f).read_text()):
            k = key(r)
            if k in seen or (have.get(k, {}).get("checked", "") >= stale):
                continue
            seen.add(k); rows.append(r)
    print(f"checking {len(rows)} shelters")
    found = collections.Counter()
    with cf.ThreadPoolExecutor(12) as ex:
        for k, res in ex.map(look, rows):
            if res is None:
                continue
            res["checked"] = today.isoformat()
            have[k] = res
            found["ig"] += "ig" in res; found["fb"] += "fb" in res
    OUT.write_text(json.dumps(dict(sorted(have.items())), indent=0, ensure_ascii=False) + "\n")
    print(f"found Instagram {found['ig']}, Facebook {found['fb']}; total on file {len(have)}")


if __name__ == "__main__":
    main()
