#!/usr/bin/env python3
"""Google Search numbers for both sites, read from Search Console (read-only).

Run by .github/workflows/gsc_daily.yml with keyless Google sign-in as the read-only
gsc-reader account (the same one AltMountain uses). That account must be a "Restricted"
user on both Search Console properties. Writes out/data/gsc_daily.json, which the
workflow saves to the "gsc-data" branch.

Contents: clicks and impressions per day per site (last 90 days), plus the top searches
and top pages for the last 28 days. Google's last 2-3 days are preliminary and usually
rise. Dates are Pacific time (Google's).
"""
import datetime as dt, json, os, urllib.parse
import google.auth
from google.auth.transport.requests import AuthorizedSession

PROPS = {"shelterdayout.com": "sc-domain:shelterdayout.com",
         "shelteradoption.com": "sc-domain:shelteradoption.com",
         "petrescuenearme.com": "sc-domain:petrescuenearme.com"}
DAYS = 90
TOP_DAYS = 28


def query(s, prop, body):
    url = f"https://www.googleapis.com/webmasters/v3/sites/{urllib.parse.quote(prop, safe='')}/searchAnalytics/query"
    r = s.post(url, json=body)
    if not r.ok:
        raise RuntimeError(f"{r.status_code} {r.text[:300]}")
    return r.json().get("rows", [])


def main():
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    s = AuthorizedSession(creds)
    end = dt.date.today()
    out = {"generated": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "note": "Google's last 2-3 days are preliminary and usually rise. Dates are Pacific time (Google's).",
           "properties": PROPS, "errors": {}, "sites": {}}
    for site, prop in PROPS.items():
        try:
            daily = query(s, prop, {"startDate": str(end - dt.timedelta(days=DAYS)), "endDate": str(end),
                                    "dimensions": ["date"], "rowLimit": 1000, "dataState": "all"})
            top_start = str(end - dt.timedelta(days=TOP_DAYS))
            queries = query(s, prop, {"startDate": top_start, "endDate": str(end), "dimensions": ["query"],
                                      "rowLimit": 50, "dataState": "all"})
            pages = query(s, prop, {"startDate": top_start, "endDate": str(end), "dimensions": ["page"],
                                    "rowLimit": 50, "dataState": "all"})
            # searches where we already show up just below the top (positions 4-25): the ones a better title or
            # fuller page can move. Used by the monthly search tune-up (tools/seo_tuneup.md).
            qp = query(s, prop, {"startDate": top_start, "endDate": str(end), "dimensions": ["query", "page"],
                                 "rowLimit": 5000, "dataState": "all"})
            # Before/after comparison (Dec 13 2026): where did impressions go? The last 4 full days against the 5 days
            # that ended 9 days ago, per day, by search, page, device, country and kind of search. Read-only.
            a0, a1 = str(end - dt.timedelta(days=5)), str(end - dt.timedelta(days=2))
            b0, b1 = str(end - dt.timedelta(days=13)), str(end - dt.timedelta(days=9))
            cmp = {"after": [a0, a1, 4], "before": [b0, b1, 5], "by": {}, "types": {}}
            for dim, lim in (("query", 5000), ("page", 5000), ("device", 10), ("country", 60)):
                A = {r["keys"][0]: r for r in query(s, prop, {"startDate": a0, "endDate": a1, "dimensions": [dim], "rowLimit": lim, "dataState": "all"})}
                B = {r["keys"][0]: r for r in query(s, prop, {"startDate": b0, "endDate": b1, "dimensions": [dim], "rowLimit": lim, "dataState": "all"})}
                rows = []
                for k in set(A) | set(B):
                    a, b = A.get(k, {}), B.get(k, {})
                    rows.append({"key": k, "before_impr_day": round(b.get("impressions", 0) / 5, 2), "after_impr_day": round(a.get("impressions", 0) / 4, 2),
                                 "before_clicks_day": round(b.get("clicks", 0) / 5, 2), "after_clicks_day": round(a.get("clicks", 0) / 4, 2),
                                 "before_pos": round(b["position"], 2) if b else None, "after_pos": round(a["position"], 2) if a else None})
                rows.sort(key=lambda r: r["after_impr_day"] - r["before_impr_day"])
                cmp["by"][dim] = {"keys_before": len(B), "keys_after": len(A),
                                  "listed_impr_day_before": round(sum(r["impressions"] for r in B.values()) / 5, 2),
                                  "listed_impr_day_after": round(sum(r["impressions"] for r in A.values()) / 4, 2),
                                  "biggest_losers": rows[:60], "biggest_gainers": rows[::-1][:25]}
            for typ in ("web", "image", "video", "news", "discover"):
                try:
                    ta = query(s, prop, {"startDate": a0, "endDate": a1, "dimensions": ["date"], "type": typ, "dataState": "all"})
                    tb = query(s, prop, {"startDate": b0, "endDate": b1, "dimensions": ["date"], "type": typ, "dataState": "all"})
                    cmp["types"][typ] = {"before_impr_day": round(sum(r["impressions"] for r in tb) / 5, 2), "after_impr_day": round(sum(r["impressions"] for r in ta) / 4, 2),
                                         "before_clicks_day": round(sum(r["clicks"] for r in tb) / 5, 2), "after_clicks_day": round(sum(r["clicks"] for r in ta) / 4, 2)}
                except Exception as e:
                    cmp["types"][typ] = {"error": str(e)[:120]}
        except Exception as e:  # keep the other site's numbers if one fails
            out["errors"][site] = str(e)
            continue
        out["sites"][site] = {
            "daily": [{"date": r["keys"][0], "clicks": int(r["clicks"]), "impressions": int(r["impressions"]),
                       "position": round(r["position"], 2)} for r in daily],
            "top_queries_28d": [{"query": r["keys"][0], "clicks": int(r["clicks"]),
                                 "impressions": int(r["impressions"]), "position": round(r["position"], 2)}
                                for r in queries],
            "top_pages_28d": [{"page": r["keys"][0], "clicks": int(r["clicks"]),
                               "impressions": int(r["impressions"])} for r in pages],
            "opportunities_28d": sorted(
                [{"query": r["keys"][0], "page": r["keys"][1], "clicks": int(r["clicks"]), "impressions": int(r["impressions"]),
                  "position": round(r["position"], 2)} for r in qp if 4 <= r["position"] <= 25 and r["impressions"] >= 2],
                key=lambda x: -x["impressions"])[:600],
            "compare": cmp,
        }
    os.makedirs("out/data", exist_ok=True)
    json.dump(out, open("out/data/gsc_daily.json", "w"), indent=1)
    print("errors:", out["errors"])
    for site, d in out["sites"].items():
        print(site, "days:", len(d["daily"]), "clicks:", sum(x["clicks"] for x in d["daily"]),
              "impressions:", sum(x["impressions"] for x in d["daily"]))
    if len(out["errors"]) == len(PROPS):
        raise SystemExit("both properties failed")


if __name__ == "__main__":
    main()
