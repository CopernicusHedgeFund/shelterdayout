#!/usr/bin/env python3
"""Rank metro areas for the weekly local press pitch.

Usage: python3 tools/press_targets.py [N]
Prints the next N areas (default 3) not pitched in the last 180 days, with the local facts a pitch needs:
open day-out programs (name, shelter, city) and upcoming adoption events in the same state's nearby cities.
Areas = a state + the cities in data/sweep/<STATE>.json, grouped by the listed city.
"""
import glob, json, sys, os, re
from datetime import date, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 3
today = date.today().isoformat()
log_path = os.path.join(ROOT, "data", "outreach", "press_log.json")
log = json.load(open(log_path)) if os.path.exists(log_path) else []
recent = {(x["city"], x["state"]) for x in log if x.get("date", "") >= (date.today() - timedelta(days=180)).isoformat()}

areas = {}
for f in sorted(glob.glob(os.path.join(ROOT, "data", "sweep", "*.json"))):
    try:
        rows = json.load(open(f))
    except Exception:
        continue
    for r in rows if isinstance(rows, list) else []:
        key = (r.get("city", ""), r.get("state", ""))
        a = areas.setdefault(key, {"programs": [], "events": [], "shelters": 0})
        a["shelters"] += 1
        if r.get("status") in ("Open to public", "Volunteers only") and r.get("program"):
            a["programs"].append({"program": r["program"], "org": r["org"], "status": r["status"], "offers": r.get("offers", ""), "url": r.get("url", "")})
        for e in r.get("events", []):
            if (e.get("end") or e.get("date") or "") >= today:
                a["events"].append({"date": e.get("date"), "title": e.get("title", ""), "org": r["org"]})

ranked = sorted(((k, v) for k, v in areas.items() if k not in recent and v["programs"]),
                key=lambda kv: (-len(kv[1]["programs"]), -len(kv[1]["events"]), -kv[1]["shelters"]))
out = []
for (city, st), v in ranked[:N]:
    out.append({"city": city, "state": st, "open_programs": len(v["programs"]), "programs": v["programs"][:8],
                "upcoming_events": sorted(v["events"], key=lambda e: e["date"] or "")[:8], "shelters_listed": v["shelters"],
                "page": f"https://shelterdayout.com/cities/{re.sub(r'[^a-z0-9]+', '-', (city + ' ' + st).lower().replace('&', ' and ')).strip('-')}/"})
print(json.dumps(out, indent=1))
