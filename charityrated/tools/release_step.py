"""Weekly release step for charityrated.com: grow the number of charity pages offered to Google, but only when Google has
indexed most of the pages released earlier (an "earn the next batch" gate).

Rule (Ward, Dec 24 2026, after launch: "20% per week is too high"):
  - Look at charity pages that were released at least 21 days ago.
  - Ask Search Console (URL Inspection API, read-only gsc-reader) about a random sample of up to 60 of them.
  - If at least 60% are indexed, add 10% more pages, at most 10,000 in one week. Otherwise hold this week.
Writes the decision to release.json ("released", "history", "last_gate") and prints old/new for the workflow.
"""
import datetime as dt, json, os, random, re, sys, urllib.parse, urllib.request
P = "charityrated/release.json"
r = json.load(open(P))
old = int(r.get("released", 0)); today = dt.date.today()
hist = r.setdefault("history", [{"date": "2026-12-24", "released": 5000}] if old else [])
def out(new, why):
    r["released"] = new; r["last_gate"] = {"date": str(today), "decision": why}
    if new != old: hist.append({"date": str(today), "released": new})
    json.dump(r, open(P, "w"), indent=1)
    print(why); print("released", old, "->", new)
    if os.environ.get("GITHUB_OUTPUT"): open(os.environ["GITHUB_OUTPUT"], "a").write(f"old={old}\nnew={new}\n")
    sys.exit(0)
PROBE = "--probe" in sys.argv   # check Search Console access on 3 pages, change nothing
if PROBE: hist = [{"date": "2000-01-01", "released": old}]
if not r.get("launched") or r.get("paused"): out(old, "not launched or paused: no change")
if old < 5000: out(5000, "first release: 5,000 pages")
cutoff = today - dt.timedelta(days=21)
mature = max([h["released"] for h in hist if dt.date.fromisoformat(h["date"]) <= cutoff] or [0])
if mature == 0: out(old, f"hold: no batch is 21+ days old yet (first batch {hist[0]['date'] if hist else '?'})")
# charity URLs in release order, from the live sitemaps
UA = {"user-agent": "CharityRatedBot/1.0 (+https://charityrated.com/bot/)"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode()
urls = []
for sm in re.findall(r"<loc>([^<]+)</loc>", get("https://charityrated.com/sitemap.xml")):
    if "charities-" in sm: urls += re.findall(r"<loc>([^<]+)</loc>", get(sm))
pool = urls[:mature]
recent = pool[max(0, mature - 20000):]          # weight the sample toward the newest mature batch
sample = random.sample(recent, min(3 if PROBE else 60, len(recent)))
import google.auth
from google.auth.transport.requests import AuthorizedSession
creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
s = AuthorizedSession(creds)
idx = checked = 0; states = {}
for u in sample:
    try:
        j = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", json={"inspectionUrl": u, "siteUrl": "sc-domain:charityrated.com"}, timeout=60).json()
        st = j["inspectionResult"]["indexStatusResult"].get("coverageState", "?")
    except Exception as e:
        st = "error"
    states[st] = states.get(st, 0) + 1
    if st != "error":
        checked += 1; idx += st.startswith("Submitted and indexed") or st.startswith("Indexed")
share = idx / checked if checked else 0
print("inspection results:", states)
if PROBE: print(f"probe ok: {checked} of {len(sample)} checked, {idx} indexed"); sys.exit(0)
if checked < 20: out(old, f"hold: only {checked} pages could be checked in Search Console")
if share < 0.60: out(old, f"hold: {idx} of {checked} sampled pages released 21+ days ago are indexed ({share:.0%}), below 60%")
new = min(old + max(1, int(old * 0.10)), old + 10000, 491396)
out(new, f"grow: {idx} of {checked} sampled pages indexed ({share:.0%}); +{new - old} pages")
