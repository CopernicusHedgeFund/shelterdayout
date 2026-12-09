#!/usr/bin/env python3
"""Monthly health check for the rescue site (free, no model): opens each listed rescue's own home page once and keeps a count
of consecutive months it failed. Result: out/health.json {slug_key: {"url", "fails", "last_ok", "last_err"}}.
robots.txt respected, one request per site, bot-check pages and blocks count as "could not check" (never as a failure)."""
import json, os, re, ssl, sys, urllib.request, urllib.robotparser, datetime
import concurrent.futures as cf
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
UA = "PetRescueNearMe-linkcheck/1.0 (+https://petrescuenearme.com/about/; hello@shelterdayout.com)"
ctx = ssl.create_default_context()
TODAY = datetime.date.today().isoformat()


def check(u):
    try:
        p = urlparse(u); rp = urllib.robotparser.RobotFileParser()
        try:
            with urllib.request.urlopen(urllib.request.Request(f"{p.scheme}://{p.netloc}/robots.txt", headers={"User-Agent": UA}), timeout=10, context=ctx) as r:
                rp.parse(r.read(200000).decode("utf-8", "replace").splitlines())
        except Exception:
            rp.parse([])
        if not rp.can_fetch(UA, u):
            return "skip"
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=20, context=ctx) as r:
            body = r.read(60000).decode("utf-8", "replace")
        if re.search(r"domain (is )?for sale|buy this domain|parked free|this domain has expired|account suspended", body, re.I):
            return "parked or suspended"
        return "ok"
    except urllib.error.HTTPError as e:
        return "skip" if e.code in (401, 403, 405, 406, 429, 503) else f"HTTP {e.code}"   # blocks and bot checks are not failures
    except Exception as e:
        s = str(e)
        return "no such site" if re.search(r"Name or service not known|nodename|No address", s) else ("skip" if "timed out" in s else s[:60])


def main():
    old = json.loads(Path(sys.argv[1]).read_text()) if len(sys.argv) > 1 and Path(sys.argv[1]).exists() else {}
    rows = []
    for f in sorted((ROOT / "data" / "rescues").glob("??.json")):
        for r in json.loads(f.read_text()):
            if r.get("url") and not r.get("removed"):
                rows.append((f"{f.stem}:{r.get('ein') or r.get('org')}", r["url"]))
    with cf.ThreadPoolExecutor(16) as ex:
        res = list(ex.map(lambda kv: check(kv[1]), rows))
    out = {}
    for (k, u), s in zip(rows, res):
        o = old.get(k, {})
        if s == "ok": out[k] = {"url": u, "fails": 0, "last_ok": TODAY}
        elif s == "skip": out[k] = {"url": u, "fails": o.get("fails", 0), "last_ok": o.get("last_ok", ""), "last_err": o.get("last_err", "")}
        else: out[k] = {"url": u, "fails": o.get("fails", 0) + 1, "last_ok": o.get("last_ok", ""), "last_err": s, "failed_on": TODAY}
    Path("out").mkdir(exist_ok=True)
    Path("out/health.json").write_text(json.dumps(out, indent=0))
    print(len(rows), "sites;", sum(1 for s in res if s == "ok"), "ok;", sum(1 for s in res if s == "skip"), "could not check;",
          sum(1 for v in out.values() if v["fails"] >= 2), "failed two months running")


if __name__ == "__main__":
    main()
