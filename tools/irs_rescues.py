#!/usr/bin/env python3
"""Pull the IRS Exempt Organizations Business Master File (a public government record) for every state and keep
animal rescue / animal welfare charities. Output: out/<ST>.json with name, city, state, zip, ein, ntee, ruling.
Never keeps the street address or the 'in care of' name (those are often a volunteer's home and personal name)."""
import csv, io, json, os, re, sys, urllib.request
STATES = "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()
ANIMAL = re.compile(r"\b(RESCUE|HUMANE|SPCA|ANIMAL|ANIMALS|PAWS|PAW|DOG|DOGS|CAT|CATS|KITTEN|KITTENS|PUPPY|PUPPIES|K9|CANINE|FELINE|PET|PETS|TAILS|WHISKERS|MUTT|MUTTS|HOUND|HOUNDS|BULLY|PITBULL|GREYHOUND|RETRIEVER|SHEPHERD|TERRIER)\b")
os.makedirs("out", exist_ok=True)

FB = {}   # EIN -> the Facebook page the charity itself gave the IRS as its website (kept as a link only; never read)

def epostcard_sites():
    """EIN -> website, from the IRS Form 990-N (e-Postcard) file that small charities file themselves. Only the website
    column is read; the officer name and address columns are never kept."""
    import zipfile
    SKIP = re.compile(r"facebook\.|instagram\.|petfinder\.|adoptapet\.|twitter\.|x\.com|linkedin\.|gofundme|paypal|youtube\.|tiktok|rescuegroups|rescueme\.org|guidestar|yelp\.|google\.|gmail\.|yahoo\.|hotmail\.|aol\.|outlook\.|@", re.I)
    out = {}
    try:
        raw = urllib.request.urlopen(urllib.request.Request("https://apps.irs.gov/pub/epostcard/data-download-epostcard.zip", headers={"User-Agent": "Mozilla/5.0"}), timeout=600).read()
        z = zipfile.ZipFile(io.BytesIO(raw))
        with z.open(z.namelist()[0]) as f:
            for line in f:
                p = line.decode("latin-1").rstrip("\r\n").split("|")
                if len(p) < 8: continue
                w = p[7].strip().lower()
                m = re.search(r"facebook\.com/((?:groups/|pages/)?[a-z0-9._/-]{3,80})", w)
                if m and "profile.php" not in w and "/people/" not in w:
                    FB[p[0]] = "https://www.facebook.com/" + m.group(1).strip("/")
                if not w or " " in w or "." not in w or SKIP.search(w) or w in ("n/a", "none", "na"): continue
                w = re.sub(r"^https?://", "", w).strip("/")
                if not re.match(r"^[a-z0-9][a-z0-9.-]+\.[a-z]{2,}(/.*)?$", w): continue
                yr = p[1].strip()
                if p[0] not in out or yr >= out[p[0]][0]:
                    out[p[0]] = (yr, "https://" + w)
    except Exception as e:
        print("e-Postcard file FAILED", e)
    print("e-Postcard websites", len(out))
    return {k: v[1] for k, v in out.items()}

SITES = epostcard_sites()
tot = {}
for st in STATES:
    url = f"https://www.irs.gov/pub/irs-soi/eo_{st}.csv"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read().decode("latin-1")
    except Exception as e:
        print(st, "FAILED", e); tot[st] = "failed"; continue
    keep = []
    for r in csv.DictReader(io.StringIO(raw)):
        ntee = (r.get("NTEE_CD") or "").strip().upper(); name = (r.get("NAME") or "").strip().upper()
        if (r.get("SUBSECTION") or "").strip() not in ("03", "3"):
            continue
        d20 = ntee.startswith("D20")
        named = ("RESCUE" in name and ANIMAL.search(name.replace("RESCUE", " "))) and (ntee == "" or ntee.startswith("D"))
        if not (d20 or named):
            continue
        keep.append({"name": (r.get("NAME") or "").strip(), "city": (r.get("CITY") or "").strip().title(), "state": (r.get("STATE") or "").strip(),
                     "zip": (r.get("ZIP") or "").strip()[:5], "ein": (r.get("EIN") or "").strip(), "ntee": ntee, "ruling": (r.get("RULING") or "").strip(),
                     "income_cd": (r.get("INCOME_CD") or "").strip(), "filing": (r.get("FILING_REQ_CD") or "").strip(),
                     **({"web": SITES[(r.get("EIN") or "").strip()]} if (r.get("EIN") or "").strip() in SITES else {}),
                     **({"fb": FB[(r.get("EIN") or "").strip()]} if (r.get("EIN") or "").strip() in FB else {})})
    json.dump(keep, open(f"out/{st.upper()}.json", "w"), ensure_ascii=False)
    tot[st.upper()] = len(keep); print(st.upper(), len(keep), "with website", sum(1 for k in keep if k.get("web")))
json.dump(tot, open("out/_counts.json", "w"))
print("TOTAL", sum(v for v in tot.values() if isinstance(v, int)))
