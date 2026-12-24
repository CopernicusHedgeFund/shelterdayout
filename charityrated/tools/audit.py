"""Pre-launch / monthly audit of charityrated.com: crawls the live site from the home page and checks every page it reaches.

Checks: HTTP status, broken internal links, one <h1>, <title> and meta description present and sane, canonical points to itself,
structured data (JSON-LD) parses, page weight, duplicate titles. Prints a summary and writes audit.json.
Usage: python3 audit.py [max_pages]
"""
import asyncio, json, re, sys, time, collections, urllib.parse, html
import aiohttp

BASE = "https://charityrated.com"
MAX = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
UA = "CharityRatedAudit/1.0 (+https://charityrated.com/bot/)"
SKIP = re.compile(r"^/(search|api|compare|my-list|claim|follow|badge)/|\.(svg|png|jpg|xml|txt)$")

def norm(href, cur):
    u = urllib.parse.urljoin(cur, href.split("#")[0])
    p = urllib.parse.urlparse(u)
    if p.netloc != "charityrated.com": return None
    return p.path + (("?" + p.query) if p.query else "")

async def main():
    seen, queue, pages, broken, issues = set(["/"]), collections.deque(["/"]), {}, [], collections.defaultdict(list)
    titles = collections.defaultdict(list)
    sem = asyncio.Semaphore(8)
    t0 = time.time()
    async with aiohttp.ClientSession(headers={"user-agent": UA}, timeout=aiohttp.ClientTimeout(total=30)) as s:
        async def fetch(path):
            async with sem:
                t = time.time()
                try:
                    async with s.get(BASE + path, allow_redirects=False) as r:
                        body = await r.text() if r.status == 200 else ""
                        return path, r.status, r.headers.get("location", ""), body, time.time() - t
                except Exception as e:
                    return path, 0, str(e)[:80], "", time.time() - t
        while queue and len(pages) < MAX:
            batch = [queue.popleft() for _ in range(min(len(queue), 40))]
            for path, st, loc, body, dt in await asyncio.gather(*(fetch(p) for p in batch)):
                pages[path] = {"status": st, "ms": int(dt * 1000), "kb": len(body) // 1024}
                if st in (301, 302):
                    nxt = norm(loc, BASE + path)
                    if nxt and nxt not in seen: seen.add(nxt); queue.append(nxt)
                    continue
                if st != 200: broken.append((path, st, loc)); continue
                h1 = len(re.findall(r"<h1[\s>]", body)); title = html.unescape((re.search(r"<title>(.*?)</title>", body, re.S) or [None, ""])[1])
                desc = html.unescape((re.search(r'<meta name="description" content="([^"]*)"', body) or [None, ""])[1])
                canon = (re.search(r'<link rel="canonical" href="([^"]+)"', body) or [None, ""])[1]
                if h1 != 1: issues["h1 count != 1"].append(path)
                if not title or len(title) > 70: issues["title missing or over 70 chars"].append(f"{path} ({len(title)})")
                if not desc or len(desc) < 50 or len(desc) > 160: issues["description missing or not 50-160 chars"].append(f"{path} ({len(desc)})")
                if canon and urllib.parse.urlparse(canon).path != urllib.parse.urlparse(path).path: issues["canonical points elsewhere"].append(f"{path} -> {canon}")
                for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', body, re.S):
                    try: json.loads(blob)
                    except Exception: issues["bad JSON-LD"].append(path)
                if len(body) > 200_000: issues["page over 200 KB"].append(f"{path} ({len(body)//1024} KB)")
                titles[title].append(path)
                for href in re.findall(r'href="([^"]+)"', body):
                    if href.startswith(("mailto:", "tel:", "javascript:")): continue
                    n = norm(href, BASE + path)
                    if n and n not in seen and not SKIP.search(n.split("?")[0]):
                        seen.add(n); queue.append(n)
    dups = {t: ps for t, ps in titles.items() if len(ps) > 1}
    kinds = collections.Counter(re.sub(r"^/([^/]+)/.*", r"\1", p) if p != "/" else "home" for p in pages)
    ms = sorted(v["ms"] for v in pages.values() if v["status"] == 200)
    out = {"pages": len(pages), "seconds": int(time.time() - t0), "by_type": kinds, "broken": broken[:200], "broken_count": len(broken),
           "issues": {k: v[:40] for k, v in issues.items()}, "issue_counts": {k: len(v) for k, v in issues.items()},
           "duplicate_titles": dict(list(dups.items())[:30]), "duplicate_title_count": len(dups),
           "median_ms": ms[len(ms) // 2] if ms else None, "p95_ms": ms[int(len(ms) * 0.95)] if ms else None,
           "max_kb": max((v["kb"] for v in pages.values()), default=0)}
    json.dump(out, open("audit.json", "w"), indent=1, default=list)
    print(json.dumps({k: out[k] for k in ("pages", "seconds", "by_type", "broken_count", "issue_counts", "duplicate_title_count", "median_ms", "p95_ms", "max_kb")}, indent=1, default=list))
    for k, v in out["issues"].items(): print("\n##", k, out["issue_counts"][k]); print("\n".join(map(str, v[:15])))
    print("\n## broken", out["broken_count"]); print("\n".join(map(str, out["broken"][:40])))
    print("\n## duplicate titles", out["duplicate_title_count"]); [print(t, "->", ps[:4]) for t, ps in list(dups.items())[:15]]

asyncio.run(main())
