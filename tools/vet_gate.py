"""Weekly Google index check for lowcostvetnearme.com (its code lives in CopernicusHedgeFund/dbsites, whose workflows cannot sign in
to Search Console; this repo can). Reads the site's public release list, inspects a random sample of up to 40 pages released 21+ days
ago with the read-only gsc-reader account, and writes counts only to data/vet_gate.json. dbsites' vet_release workflow reads that file
and releases the next batch only if 60%+ are indexed.  python3 tools/vet_gate.py [--probe]"""
import datetime as dt, json, random, sys, urllib.request
PROBE = "--probe" in sys.argv
r = json.loads(urllib.request.urlopen("https://raw.githubusercontent.com/CopernicusHedgeFund/dbsites/main/data/vet/release.json", timeout=60).read())
today = dt.date.today(); cut = today - dt.timedelta(days=21)
launched = dt.date.fromisoformat(r.get("launched", "2999-01-01"))
mature = set(r.get("launch_set", [])) if launched <= cut else set()
rel = r["released"]; total = 0
for e in r.get("log", []):   # later batches: pages beyond the launch set, in release order, become mature 21 days after their batch date
    if dt.date.fromisoformat(e["date"]) > launched and dt.date.fromisoformat(e["date"]) <= cut: total = max(total, e["total"])
pool = sorted(mature) if not total else rel   # once a later batch is mature, sample all released pages that are old enough
if PROBE and not pool: pool = rel
out = {"date": str(today), "mature_pages": len(pool), "checked": 0, "indexed": 0, "states": {}}
if pool:
    import google.auth
    from google.auth.transport.requests import AuthorizedSession
    s = AuthorizedSession(google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])[0])
    for p in random.sample(pool, min(3 if PROBE else 40, len(pool))):
        try:
            j = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", json={"inspectionUrl": "https://lowcostvetnearme.com" + p, "siteUrl": "https://lowcostvetnearme.com/"}, timeout=60).json()
            st = j["inspectionResult"]["indexStatusResult"].get("coverageState", "?")
        except Exception:
            st = "error"
        out["states"][st] = out["states"].get(st, 0) + 1
        if st != "error":
            out["checked"] += 1; out["indexed"] += st.startswith("Submitted and indexed") or st.startswith("Indexed")
print(out)
if not PROBE: open("data/vet_gate.json", "w").write(json.dumps(out, indent=1))
