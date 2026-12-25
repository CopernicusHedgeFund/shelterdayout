"""Search Console snapshot for charityrated.com: sitemap status, a sample of page index states, and search clicks/impressions."""
import json, random, re, urllib.request, datetime as dt
import google.auth
from google.auth.transport.requests import AuthorizedSession
creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
s = AuthorizedSession(creds); site = "sc-domain:charityrated.com"; enc = "sc-domain%3Acharityrated.com"
sm = s.get(f"https://www.googleapis.com/webmasters/v3/sites/{enc}/sitemaps").json()
print("SITEMAPS", json.dumps([{k: x.get(k) for k in ("path", "lastSubmitted", "lastDownloaded", "isPending", "errors", "warnings", "contents")} for x in sm.get("sitemap", [])]))
q = {"startDate": "2026-12-20", "endDate": str(dt.date.today()), "dimensions": ["date"], "rowLimit": 100}
print("SEARCH", json.dumps(s.post(f"https://www.googleapis.com/webmasters/v3/sites/{enc}/searchAnalytics/query", json=q).json()))
UA = {"user-agent": "CharityRatedBot/1.0"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode()
hubs = re.findall(r"<loc>([^<]+)</loc>", get("https://charityrated.com/sitemap-hubs.xml"))
ch = re.findall(r"<loc>([^<]+)</loc>", get("https://charityrated.com/sitemap-charities-1.xml"))
states = {}
for u in ["https://charityrated.com/"] + random.sample(hubs, 9) + random.sample(ch, 20):
    try: st = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", json={"inspectionUrl": u, "siteUrl": site}).json()["inspectionResult"]["indexStatusResult"]
    except Exception as e: st = {"coverageState": "error"}
    k = ("hub " if u in hubs or u.endswith(".com/") else "charity ") + st.get("coverageState", "?"); states[k] = states.get(k, 0) + 1
    if u.endswith(".com/"): print("HOME", json.dumps({x: st.get(x) for x in ("coverageState", "lastCrawlTime", "crawledAs", "googleCanonical")}))
print("INSPECT", json.dumps(states))
