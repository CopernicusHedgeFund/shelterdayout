#!/usr/bin/env python3
"""Google clicks and impressions by hour for the last few days, both sites (read-only, prints only).
Used to tell a real drop in Google traffic from a problem with our own visit counter. Hours are Pacific time."""
import datetime as dt, urllib.parse, collections
import google.auth
from google.auth.transport.requests import AuthorizedSession

PROPS = {"shelterdayout.com": "sc-domain:shelterdayout.com", "shelteradoption.com": "sc-domain:shelteradoption.com"}
creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
s = AuthorizedSession(creds)
end = dt.date.today()
for site, prop in PROPS.items():
    url = f"https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(prop, safe='')}/searchAnalytics/query"
    r = s.post(url, json={"startDate": str(end - dt.timedelta(days=3)), "endDate": str(end), "dimensions": ["hour"],
                          "rowLimit": 500, "dataState": "hourly_all"})
    print("==", site, r.status_code)
    if not r.ok:
        print(r.text[:300]); continue
    days = collections.OrderedDict()
    for row in r.json().get("rows", []):
        k = row["keys"][0]            # e.g. 2026-12-01T07:00:00-08:00
        days.setdefault(k[:10], []).append((k[11:13], int(row["clicks"]), int(row["impressions"]), round(row["position"], 1)))
    for d, hs in days.items():
        print(d, "clicks", sum(h[1] for h in hs), "impressions", sum(h[2] for h in hs))
        print("   ", " ".join(f"{h}h:{c}/{i}/p{p}" for h, c, i, p in hs))
    r = s.post(url, json={"startDate": str(end - dt.timedelta(days=1)), "endDate": str(end), "dimensions": ["date", "page"],
                          "rowLimit": 12, "dataState": "all"})
    if r.ok:
        for row in r.json().get("rows", []):
            print("   top page", row["keys"][0], row["keys"][1][-60:], int(row["clicks"]), int(row["impressions"]), round(row["position"], 1))

# County pages Google has shown at least once (28 days). Pages Google has already shown are never withdrawn.
for site, prop in PROPS.items():
    url = f"https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(prop, safe='')}/searchAnalytics/query"
    r = s.post(url, json={"startDate": str(end - dt.timedelta(days=28)), "endDate": str(end), "dimensions": ["page"], "rowLimit": 25000,
                          "dataState": "all", "dimensionFilterGroups": [{"filters": [{"dimension": "page", "operator": "contains", "expression": "/counties/"}]}]})
    rows = r.json().get("rows", []) if r.ok else []
    print("COUNTYSHOWN", site, len(rows), r.status_code)
    for row in rows:
        print("SHOWN", row["keys"][0], int(row["clicks"]), int(row["impressions"]))
