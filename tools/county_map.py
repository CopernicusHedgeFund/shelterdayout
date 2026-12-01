#!/usr/bin/env python3
"""Work out which county each shelter is in, for the county pages.
Uses the shelter's ZIP code when its own website gave one (data/shelter_details.json), otherwise its city and
state, looked up in the US ZIP code table that ships with the `zipcodes` Python package (USPS/Census data).
Nothing is guessed: a shelter whose city is not in the table gets no county and simply isn't on a county page.
Writes data/county_map.json: {"org|city|ST": {"c": "Brooke County", "ll": [lat, lon]}} (ll = the ZIP code's
approximate centre, used only for "shelters near here" distances when the city isn't in the places table).  Needs: pip install zipcodes"""
import json, re, glob, collections
from pathlib import Path
import zipcodes

ROOT = Path(__file__).resolve().parent.parent


def variants(c):
    c = c.lower().strip()
    return [c, re.sub(r"^(city of|town of|village of)\s+", "", c), re.sub(r"\s+(city|township|twp\.?|village|town)$", "", c),
            c.replace("saint ", "st. "), c.replace("st. ", "saint "), c.replace("st. ", "st "), c.replace("mount ", "mt. "), c.replace("mt. ", "mount "),
            c.replace("ft. ", "fort "), c.replace("fort ", "ft. ")]


def main():
    idx = collections.defaultdict(collections.Counter); cll = {}; in_state = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for z in zipcodes.list_all():
        if not z.get("county"): continue
        in_state[z["state"]][z["county"].lower()][z["county"]] += 1
        idx[(z["city"].lower(), z["state"])][z["county"]] += 1
        try: cll.setdefault((z["city"].lower(), z["state"]), [round(float(z["lat"]), 3), round(float(z["long"]), 3)])
        except (TypeError, ValueError): pass
        for a in z.get("acceptable_cities") or []:
            idx[(a.lower(), z["state"])][z["county"]] += 0.5
    def canon(st, name):      # one spelling per county (the table has "DeKalb" and "Dekalb"): the commonest, capitals preferred
        c = in_state[st].get(name.lower())
        return max(c, key=lambda n: (sum(ch.isupper() for ch in n), c[n])) if c else None
    dp = ROOT / "data" / "shelter_details.json"
    det = json.loads(dp.read_text()) if dp.exists() else {}
    out = {}; miss = 0
    for f in sorted(glob.glob(str(ROOT / "data" / "sweep" / "*.json"))):
        for r in json.loads(Path(f).read_text()):
            st = (r.get("state") or "").upper(); city = (r.get("city") or "").strip()
            k = f"{(r.get('org') or '').strip().lower()}|{city.lower()}|{st}"
            county = None; ll = None
            z = (det.get(k) or {}).get("zip")
            if z:
                m = zipcodes.matching(z)
                if m and m[0]["state"] == st and m[0].get("county"):
                    county = m[0]["county"]
                    try: ll = [round(float(m[0]["lat"]), 3), round(float(m[0]["long"]), 3)]
                    except (TypeError, ValueError): pass
            if not county:
                for c in variants(city):
                    if (c, st) in idx:
                        county = idx[(c, st)].most_common(1)[0][0]; ll = cll.get((c, st)); break
            # a shelter named after a county in its own state belongs to that county ("Harrison County Dog Warden")
            m = re.search(r"\b([A-Z][A-Za-z.'\- ]{1,30}? (?:County|Parish|Borough))\b", r.get("org") or "")
            if m:
                named = canon(st, re.sub(r"^(?:the|of|city of|humane society of|spca of|animal shelter of|friends of)\s+", "", m.group(1).strip(), flags=re.I))
                if named: county = named
            if county: county = canon(st, county) or county
            if county: out[k] = {"c": county, **({"ll": ll} if ll else {})}
            else: miss += 1
    (ROOT / "data" / "county_map.json").write_text(json.dumps(dict(sorted(out.items())), indent=0, ensure_ascii=False) + "\n")
    print(f"county found for {len(out)} shelters, not found for {miss}")


if __name__ == "__main__":
    main()
