#!/usr/bin/env python3
"""Find each shelter's street address and opening hours on the shelter's OWN website, for the listing pages.

Rules (same as the sweeps): only the shelter's own site or government page, robots.txt respected, one request
at a time per site with a pause, nothing guessed.
  Address: taken from the site's own structured data (schema.org PostalAddress), or from a printed
    "123 Main St, City, ST 12345" on its pages. It is used only when the state matches the listing and either
    the city matches too or the same address is printed more than once. PO boxes are skipped.
  Hours: taken from the site's structured data, or from printed lines that pair a day name with a time range
    ("Mon-Fri 11am-5pm", "Sunday: Closed"). Lines next to words like clinic, vet or spay are skipped.
    They are kept as the shelter wrote them; the page tells people to confirm before visiting.
Shelters checked in the last 60 days are skipped, so the weekly run only looks at new or stale ones.
Writes data/shelter_details.json: {"org|city|ST": {"street","city","zip","hours":[...],"src","checked"}}.
Usage: python3 tools/shelter_details.py [STATE ...]"""
import json, re, sys, glob, collections, datetime
import concurrent.futures as cf
from html import unescape
from urllib.parse import urlparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phone_fill as pf   # polite fetcher (robots.txt, per-site lock, pauses)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "shelter_details.json"
STREET_WORD = r"(?:st|street|ave|avenue|rd|road|blvd|boulevard|dr|drive|ln|lane|hwy|highway|way|pkwy|parkway|ct|court|pl|place|cir|circle|trl|trail|pike|route|rte|sq|square|ter|terrace|loop|run|row|plaza|broadway|fm|cr|sr|us|county road|state road)"
ADDR = re.compile(
    r"(?<![\w#$])(\d{1,6}(?:-\d{1,4})?[A-Za-z]?\s+(?:[NSEW]\.?\s+|North\s+|South\s+|East\s+|West\s+)?[A-Za-z0-9.' \-]{2,48}?\b" + STREET_WORD + r"\b\.?(?:\s+(?:[NSEW]{1,2}|North|South|East|West)\b\.?)?(?:,?\s+(?:suite|ste|unit|bldg|building|#)\.?\s*[A-Za-z0-9\-]{1,6})?)"
    r"\s*[,|•·]?\s+([A-Za-z][A-Za-z .'\-]{1,28}?),?\s+([A-Z]{2}|[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)\.?,?\s+(\d{5})(?:-\d{4})?(?!\d)", re.I)
DAY = r"(?:mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)(?:day|sday|nesday|rsday|urday)?s?\.?"
TIME = r"(?:\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)|noon|midnight)"
HOURS = re.compile(
    r"\b(" + DAY + r"(?:\s*(?:-|–|—|to|through|thru|&|and|,)\s*" + DAY + r"){0,6})\s*[:\-–|]?\s*"
    r"((?:" + TIME + r"|\d{1,2}(?::\d{2})?)\s*(?:-|–|—|to)\s*" + TIME + r"(?:\s*(?:,|&|and)\s*" + TIME + r"\s*(?:-|–|—|to)\s*" + TIME + r")?|closed|by appointment(?: only)?)", re.I)
BADCTX = re.compile(r"clinic|vet\b|veterinar|spay|neuter|vaccin|thrift|store|boutique|intake|surrender|food bank|pantry|groom|boarding|daycare|training class", re.I)
STATES = {"AL":"Alabama","AK":"Alaska","AZ":"Arizona","AR":"Arkansas","CA":"California","CO":"Colorado","CT":"Connecticut","DE":"Delaware","DC":"District of Columbia","FL":"Florida","GA":"Georgia","HI":"Hawaii","ID":"Idaho","IL":"Illinois","IN":"Indiana","IA":"Iowa","KS":"Kansas","KY":"Kentucky","LA":"Louisiana","ME":"Maine","MD":"Maryland","MA":"Massachusetts","MI":"Michigan","MN":"Minnesota","MS":"Mississippi","MO":"Missouri","MT":"Montana","NE":"Nebraska","NV":"Nevada","NH":"New Hampshire","NJ":"New Jersey","NM":"New Mexico","NY":"New York","NC":"North Carolina","ND":"North Dakota","OH":"Ohio","OK":"Oklahoma","OR":"Oregon","PA":"Pennsylvania","RI":"Rhode Island","SC":"South Carolina","SD":"South Dakota","TN":"Tennessee","TX":"Texas","UT":"Utah","VT":"Vermont","VA":"Virginia","WA":"Washington","WV":"West Virginia","WI":"Wisconsin","WY":"Wyoming"}
NAME2ST = {v.lower(): k for k, v in STATES.items()}


def key(r):
    return f"{(r.get('org') or '').strip().lower()}|{(r.get('city') or '').strip().lower()}|{(r.get('state') or '').strip().upper()}"


def clean(s, n=90):
    return re.sub(r"\s+", " ", unescape(str(s))).strip(" ,;|")[:n]


def text_of(html):
    body = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", html)
    body = re.sub(r"(?i)<br\s*/?>|</(p|div|li|tr|td|th|h\d|span|address)>", " \n ", body)
    return unescape(re.sub(r"(?s)<[^>]+>", " ", body))


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def from_ld(html):
    """(address dicts, hours lines) from the page's own schema.org data."""
    addrs, hours = [], []
    for m in re.finditer(r'(?is)<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:
            continue
        for o in walk(data):
            a = o.get("address")
            if isinstance(a, dict) and a.get("streetAddress") and a.get("postalCode"):
                addrs.append({"street": clean(a["streetAddress"], 80), "city": clean(a.get("addressLocality", ""), 40),
                              "st": clean(a.get("addressRegion", ""), 20), "zip": clean(a["postalCode"], 10)[:5]})
            oh = o.get("openingHours")
            if isinstance(oh, str): oh = [oh]
            if isinstance(oh, list):
                hours += [clean(x, 60) for x in oh if isinstance(x, str) and re.search(r"\d", x)]
            spec = o.get("openingHoursSpecification")
            if isinstance(spec, dict): spec = [spec]
            if isinstance(spec, list):
                for s in spec:
                    if not isinstance(s, dict) or not s.get("opens") or not s.get("closes"): continue
                    d = s.get("dayOfWeek"); d = d if isinstance(d, list) else [d]
                    d = ", ".join(str(x).rsplit("/", 1)[-1][:3] for x in d if x)
                    if d: hours.append(clean(f"{d}: {ampm(s['opens'])} to {ampm(s['closes'])}", 60))
    return addrs, list(dict.fromkeys(hours))[:8]


def ampm(t):
    m = re.match(r"(\d{1,2}):(\d{2})", str(t))
    if not m: return str(t)[:8]
    h, mi = int(m.group(1)), m.group(2)
    return f"{(h % 12) or 12}{'' if mi == '00' else ':' + mi}{'am' if h < 12 else 'pm'}"


def st_code(s):
    s = s.strip().rstrip(".")
    return s.upper() if len(s) == 2 else NAME2ST.get(s.lower(), "")


def from_text(text):
    addrs = []
    flat = re.sub(r"[ \t\r\f\v]*\n[ \t\n\r]*", ", ", text); flat = re.sub(r"\s+", " ", flat); flat = re.sub(r"(,\s*)+", ", ", flat)
    for m in ADDR.finditer(flat):
        street, city, st, z = clean(m.group(1), 80), clean(m.group(2), 40), st_code(m.group(3)), m.group(4)
        if not st or re.search(r"p\.?\s*o\.?\s*box", flat[max(0, m.start() - 12):m.end()], re.I): continue
        addrs.append({"street": street, "city": city.title() if city.isupper() or city.islower() else city, "st": st, "zip": z,
                      "ctx": flat[max(0, m.start() - 160):m.end() + 60]})
    hours = []
    for line in text.split("\n"):
        line = re.sub(r"\s+", " ", line).strip()
        if not line or len(line) > 160: continue
        for m in HOURS.finditer(line):
            if BADCTX.search(line[max(0, m.start() - 60):m.start()]): continue
            hours.append(clean(m.group(0), 70))
    return addrs, hours


def look(r):
    urls = [u for u in dict.fromkeys([(r.get("contact_url") or "").strip(), (r.get("url") or "").strip()]) if u.startswith("http") and not pf.BLOCK.search(u)]
    if not urls:
        return key(r), None
    gov = bool(pf.GOV.search(urlparse(urls[0]).netloc))
    if not gov:      # a private site: its home page too (address is usually in the footer); a government home page is not the shelter's
        p = urlparse(urls[-1]); urls.append(f"{p.scheme}://{p.netloc}/")
    st, city = (r.get("state") or "").upper(), (r.get("city") or "").strip().lower()
    cand = collections.Counter(); keep = {}; hours = []; src = ""; ld_hours = []
    for u in list(dict.fromkeys(urls))[:3]:
        got = pf.get(u)
        if not got: continue
        html = got[1]
        la, lh = from_ld(html); ta, th = from_text(text_of(html))
        for a, w in [(x, 3) for x in la] + [(x, 1) for x in ta]:
            if st_code(a["st"]) != st: continue
            # on a government site an address counts only when it is printed next to the shelter itself
            # (a city hall or county office address is not where the animals are)
            if gov and "ctx" in a and not pf.ANIMAL.search(a["ctx"]): continue
            k = (re.sub(r"[^a-z0-9]", "", a["street"].lower()), a["zip"])
            cand[k] += w; keep.setdefault(k, (a, got[0]))
        if lh and not ld_hours: ld_hours = lh
        if th and not hours: hours = th; src = src or got[0]
    out = {}
    best = [(v, k) for k, v in cand.items() if keep[k][0]["city"].strip().lower() == city or v >= 2]
    best.sort(key=lambda x: (-(keep[x[1]][0]["city"].strip().lower() == city), -x[0]))
    if best and (len(best) == 1 or keep[best[0][1]][0]["city"].strip().lower() == city):
        a, s = keep[best[0][1]]
        out.update(street=a["street"], city=a["city"], zip=a["zip"], src=s)
    hrs = ld_hours or list(dict.fromkeys(hours))
    # keep printed hours only when they look like one tidy weekly table: at most 7 lines and no day listed with two different times
    if hrs and not ld_hours:
        days = collections.Counter(re.match(DAY, h, re.I).group(0).lower()[:3] for h in hrs if re.match(DAY, h, re.I))
        if len(hrs) > 7 or any(v > 1 for v in days.values()): hrs = []
    if hrs:
        out["hours"] = hrs[:7]; out.setdefault("src", src)
    return key(r), out


def norm_city(c):
    c = re.sub(r"[^a-z ]", "", c.lower().replace("-", " "))
    c = re.sub(r"\b(mt|mount)\b", "mount", c); c = re.sub(r"\b(st|saint)\b", "saint", c); c = re.sub(r"\b(ft|fort)\b", "fort", c)
    return re.sub(r"\b(city|town|township|village|creek) of\b|\s+", " ", c).strip()


def tidy(have):
    """Drop anything doubtful before it is saved: PO boxes, addresses in a different city than the listing (usually a
    head office shared by several branches), one address claimed by several listings, garbled streets, and hours in
    the compact machine format that reads badly."""
    used = collections.Counter((v["street"].lower(), v["zip"]) for v in have.values() if v.get("street"))
    for k, v in have.items():
        if v.get("street"):
            city = k.split("|")[1]; a, b = norm_city(v.get("city", "")), norm_city(city)
            same = bool(a) and (a == b or a in b or b in a)
            bad = (re.search(r"p\.?\s*o\.?\s*box|\b[ap]\.?m\b|located|\d{5}", v["street"], re.I) or len(v["street"]) > 45
                   or not same or used[(v["street"].lower(), v["zip"])] > 1 and a != b)
            if bad:
                for f in ("street", "city", "zip"): v.pop(f, None)
        if v.get("hours"):
            hrs = [h for h in v["hours"] if not re.match(r"(Mo|Tu|We|Th|Fr|Sa|Su)\b", h) and len(h) < 70]
            if len(hrs) != len(v["hours"]): hrs = []
            if hrs: v["hours"] = hrs
            else: v.pop("hours", None)
    return have


def main():
    force = "--all" in sys.argv
    states = {s.upper() for s in sys.argv[1:] if not s.startswith("--")}
    have = json.loads(OUT.read_text()) if OUT.exists() else {}
    today = datetime.date.today(); stale = (today - datetime.timedelta(days=60)).isoformat()
    rows, seen = [], set()
    for f in sorted(glob.glob(str(ROOT / "data" / "sweep" / "*.json"))):
        if states and Path(f).stem.upper() not in states: continue
        for r in json.loads(Path(f).read_text()):
            k = key(r)
            if k in seen or (not force and have.get(k, {}).get("checked", "") >= stale): continue
            seen.add(k); rows.append(r)
    print(f"checking {len(rows)} shelters")
    n = collections.Counter()
    with cf.ThreadPoolExecutor(16) as ex:
        for k, res in ex.map(look, rows):
            if res is None: continue
            res["checked"] = today.isoformat(); have[k] = res
            n["addr"] += "street" in res; n["hours"] += "hours" in res
    have = tidy(have)
    OUT.write_text(json.dumps(dict(sorted(have.items())), indent=0, ensure_ascii=False) + "\n")
    print(f"kept after checks: address {sum('street' in v for v in have.values())}, hours {sum('hours' in v for v in have.values())}")
    print(f"found address {n['addr']}, hours {n['hours']}; on file {len(have)}")


if __name__ == "__main__":
    main()
