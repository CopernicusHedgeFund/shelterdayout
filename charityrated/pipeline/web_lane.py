#!/usr/bin/env python3
"""charityrated.com website check (one lane of N). For each charity's OWN website (as the charity gave it to the IRS):
  1) read robots.txt; skip the site if it disallows CharityRatedBot or all bots for "/"
  2) fetch the home page once (max 1.5 MB, 20 s), following redirects
  3) keep ONLY organization facts: final URL, whether it loads over https, and links on the page to the charity's donate page,
     privacy policy, financials/annual report/990, and its official social profiles.
Never kept: page text, images, logos, people's names, email addresses, phone numbers. No logins, no forms.
Usage: web_lane.py <websites.csv.gz> <lane index> <lane count> <out.jsonl.gz>"""
import asyncio, csv, gzip, io, json, re, sys, time
from urllib.parse import urljoin, urlparse
from urllib import robotparser
import aiohttp

UA = "CharityRatedBot/1.0 (+https://charityrated.com/bot/; hello@charityrated.com)"
src, lane, lanes, outp = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
SOCIAL = {"facebook": r"facebook\.com/(?!sharer|share|dialog|plugins|tr\b)[A-Za-z0-9._%-]{2,}", "instagram": r"instagram\.com/(?!p/|explore)[A-Za-z0-9._]{2,}",
          "x": r"(?:twitter|x)\.com/(?!intent|share|home)[A-Za-z0-9_]{2,}", "linkedin": r"linkedin\.com/(?:company|school)/[A-Za-z0-9._%-]{2,}",
          "youtube": r"youtube\.com/(?:@|channel/|c/|user/)[A-Za-z0-9._-]{2,}", "tiktok": r"tiktok\.com/@[A-Za-z0-9._]{2,}"}
A_RE = re.compile(r"<a\b[^>]*?href\s*=\s*[\"']([^\"'#>]+)[\"'][^>]*>(.*?)</a>", re.I | re.S)
TAG = re.compile(r"<[^>]+>")

def norm(u):
    try: return _norm(u)
    except Exception: return None      # malformed address in the IRS data: skip it
def _norm(u):
    u = (u or "").strip().strip("/")
    if not u or " " in u or "@" in u: return None
    if not re.match(r"^https?://", u, re.I): u = "http://" + u
    p = urlparse(u)
    if not p.netloc or "." not in p.netloc: return None
    if re.search(r"facebook\.|instagram\.|twitter\.|linkedin\.|youtube\.|gofundme|paypal|guidestar|charitynavigator|google\.|yahoo\.", p.netloc, re.I): return None
    return f"{p.scheme.lower()}://{p.netloc.lower()}/"

def classify(base, html):
    out = {"donate": None, "privacy": None, "financials": None, "social": {}}
    for href, inner in A_RE.findall(html[:1_500_000]):
        text = TAG.sub(" ", inner).strip().lower()[:80]; h = href.strip()
        if h.lower().startswith(("mailto:", "tel:", "javascript:")): continue
        full = urljoin(base, h); low = full.lower()
        for k, pat in SOCIAL.items():
            if k not in out["social"]:
                m = re.search(pat, full, re.I)
                if m: out["social"][k] = "https://www." + m.group(0).split("?")[0].rstrip("/")
        if not out["donate"] and (re.search(r"\b(donate|donation|give now|give today|make a gift|support us)\b", text) or re.search(r"/(donate|donation|give)(/|$|\?)", low)):
            out["donate"] = full.split("#")[0][:300]
        if not out["privacy"] and ("privacy" in text or "/privacy" in low): out["privacy"] = 1
        if not out["financials"] and (re.search(r"\b(annual report|financials?|form 990|990s?|audit(ed)? financial|financial statements?|transparency)\b", text) or re.search(r"(annual-?report|financials|form-?990|/990)", low)):
            out["financials"] = 1
    return out

async def check(sess, sem, ein, url):
    async with sem:
        r = {"ein": ein, "given": url, "t": time.strftime("%Y-%m-%d")}
        try:
            rp = robotparser.RobotFileParser()
            try:
                async with sess.get(urljoin(url, "/robots.txt"), timeout=aiohttp.ClientTimeout(total=12), allow_redirects=True) as rr:
                    rp.parse((await rr.text(errors="ignore"))[:200_000].splitlines() if rr.status == 200 else [])
            except Exception:
                rp.parse([])
            if not rp.can_fetch("CharityRatedBot", url):
                r["robots_blocked"] = 1; return r
            async with sess.get(url, timeout=aiohttp.ClientTimeout(total=20), allow_redirects=True, max_redirects=5) as resp:
                r["status"] = resp.status; final = str(resp.url); r["final"] = final[:300]; r["https"] = int(final.lower().startswith("https://"))
                ctype = resp.headers.get("content-type", "")
                if resp.status == 200 and "html" in ctype.lower():
                    body = await resp.content.read(1_500_000)
                    r.update({k: v for k, v in classify(final, body.decode("utf-8", "ignore")).items() if v})
        except asyncio.TimeoutError:
            r["error"] = "timeout"
        except Exception as e:
            r["error"] = type(e).__name__
        except BaseException as e:      # never let one site stop the lane
            r["error"] = "fatal:" + type(e).__name__
        return r

async def main():
    rows = []
    with gzip.open(src, "rt", encoding="utf-8") as fh:
        for i, row in enumerate(csv.reader(fh)):
            if i % lanes != lane: continue
            u = norm(row[1]) if len(row) > 1 else None
            if u: rows.append((row[0], u))
    print("lane", lane, "sites", len(rows))
    sem = asyncio.Semaphore(120)    # different sites in parallel; each site gets at most 2 requests total
    conn = aiohttp.TCPConnector(limit=200, limit_per_host=1, ttl_dns_cache=300, ssl=False)
    async with aiohttp.ClientSession(connector=conn, headers={"User-Agent": UA, "Accept": "text/html"}) as sess:
        done = 0
        with gzip.open(outp, "wt", encoding="utf-8") as out:
            for chunk in range(0, len(rows), 2000):
                for r in await asyncio.gather(*(check(sess, sem, e, u) for e, u in rows[chunk:chunk + 2000])):
                    out.write(json.dumps(r, separators=(",", ":")) + "\n"); done += 1
                print("done", done, flush=True)

asyncio.run(main())
