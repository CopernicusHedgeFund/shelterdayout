#!/usr/bin/env python3
"""Pull the IRS Exempt Organizations Business Master File (a public government record) for every state and keep
animal rescue / animal welfare charities. Output: out/<ST>.json with name, city, state, zip, ein, ntee, ruling.
Never keeps the street address or the 'in care of' name (those are often a volunteer's home and personal name)."""
import csv, io, json, os, re, sys, urllib.request
STATES = "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()
ANIMAL = re.compile(r"\b(RESCUE|HUMANE|SPCA|ANIMAL|ANIMALS|PAWS|PAW|DOG|DOGS|CAT|CATS|KITTEN|KITTENS|PUPPY|PUPPIES|K9|CANINE|FELINE|PET|PETS|TAILS|WHISKERS|MUTT|MUTTS|HOUND|HOUNDS|BULLY|PITBULL|GREYHOUND|RETRIEVER|SHEPHERD|TERRIER)\b")
os.makedirs("out", exist_ok=True)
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
                     "income_cd": (r.get("INCOME_CD") or "").strip(), "filing": (r.get("FILING_REQ_CD") or "").strip()})
    json.dump(keep, open(f"out/{st.upper()}.json", "w"), ensure_ascii=False)
    tot[st.upper()] = len(keep); print(st.upper(), len(keep))
json.dump(tot, open("out/_counts.json", "w"))
print("TOTAL", sum(v for v in tot.values() if isinstance(v, int)))
