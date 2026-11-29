#!/usr/bin/env python3
"""Ask Google how it sees a handful of pages on each site (Search Console URL Inspection, read-only).
Used when Search Console emails about an indexing problem. Prints one line per address: Google's verdict,
how the fetch went (e.g. SUCCESSFUL, ACCESS_FORBIDDEN, REDIRECT_ERROR) and the canonical it chose.
Usage: python3 tools/gsc_inspect.py [extra full URLs ...]"""
import sys, json
import google.auth
from google.auth.transport.requests import AuthorizedSession

SITES = {
    "sc-domain:shelteradoption.com": ["https://shelteradoption.com/", "https://shelteradoption.com/shelters/", "https://shelteradoption.com/states/",
        "https://shelteradoption.com/states/colorado/", "https://shelteradoption.com/shelters/2nd-chance-4-life-rescue-windsor/",
        "https://shelteradoption.com/events/", "https://shelteradoption.com/cities/", "https://shelteradoption.com/find-a-vet/",
        "https://shelteradoption.com/assets/", "https://shelteradoption.com/og.php", "https://www.shelteradoption.com/", "http://shelteradoption.com/"],
    "sc-domain:shelterdayout.com": ["https://shelterdayout.com/", "https://shelterdayout.com/listings/", "https://shelterdayout.com/states/",
        "https://shelterdayout.com/states/colorado/", "https://shelterdayout.com/forms/", "https://shelterdayout.com/find-a-vet/"],
}


def main():
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/webmasters.readonly"])
    s = AuthorizedSession(creds)
    for u in sys.argv[1:]:
        for prop in SITES:
            if prop.split(":")[1] in u:
                SITES[prop].append(u)
    for prop, urls in SITES.items():
        for u in urls:
            r = s.post("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", json={"inspectionUrl": u, "siteUrl": prop})
            if not r.ok:
                print(u, "| API", r.status_code, r.text[:160].replace("\n", " ")); continue
            i = r.json().get("inspectionResult", {}).get("indexStatusResult", {})
            print(u, "|", i.get("verdict"), "|", i.get("coverageState"), "| fetch:", i.get("pageFetchState"), "| robots:", i.get("robotsTxtState"),
                  "| last crawl:", (i.get("lastCrawlTime") or "never")[:16], "| google canonical:", i.get("googleCanonical"))


if __name__ == "__main__":
    main()
