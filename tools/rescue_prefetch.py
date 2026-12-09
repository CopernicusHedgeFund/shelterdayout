#!/usr/bin/env python3
"""Pre-read rescue groups' own websites so research runs do not have to search or fetch.
For each state given, takes the IRS list (irs-data branch), keeps groups whose own website is in their IRS filing, reads the home
page and up to 6 inner pages (adopt, fees, application, about, foster, volunteer, events) with the polite fetcher (robots.txt
respected, directories refused), and writes out/<ST>/part-NNN.json (10 groups each) plus out/<ST>/index.json.
Read-only on the web; never keeps personal names or street addresses (the IRS list has none)."""
import json, os, re, sys, urllib.request, concurrent.futures as cf
from urllib.parse import urlparse
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import phone_fill as pf
from program_scan import text_of
from page_reader import page_links

RAW = "https://raw.githubusercontent.com/CopernicusHedgeFund/shelterdayout/irs-data/data/irs/{}.json"
PAGES = "https://raw.githubusercontent.com/CopernicusHedgeFund/shelterdayout/rescue-pages/{}/index.json"
NOT = re.compile(r"\b(HORSE|HORSES|EQUINE|EQUUS|PONY|DONKEY|MUSTANG|WILDLIFE|RAPTOR|BIRD|BIRDS|PARROT|AVIAN|REPTILE|TURTLE|TORTOISE|MARINE|SEA TURTLE|DOLPHIN|WHALE|ZOO|ZOOLOGICAL|AQUARIUM|PRIMATE|TIGER|WOLF|WOLVES|BEAR|BAT|BATS|BEE|BEES|FARM SANCTUARY|PIG|PIGS|GOAT|LIVESTOCK|CATTLE|K9 UNIT|POLICE|SHERIFF|SERVICE DOG|SERVICE DOGS|THERAPY|GUIDE DOG|SPAY|NEUTER|TNR|VETERINARY|KENNEL CLUB|BREEDERS|4-H|4H|FERRET|RABBIT|BUNNY|GUINEA PIG|RAT|HEDGEHOG)\b")
WANT = re.compile(r"adopt|available|our[-_ ]?(dogs|cats|animals|pets)|fee|appl|process|how[-_ ]?to|about|who[-_ ]?we|mission|foster|volunteer|donat|event|faq|contact", re.I)
ORDER = ["adopt", "appl", "fee", "process", "about", "foster", "faq", "event", "volunteer", "donat", "contact"]


def read_group(g):
    out = {"ein": g["ein"], "name": g["name"], "city": g["city"], "state": g["state"], "web": g["web"], "pages": []}
    w = re.sub(r"^https?://", "", g["web"]); bare = re.sub(r"^www\.", "", w)
    r = None
    for cand in ("https://" + w, "https://www." + bare, "http://" + bare, "http://www." + bare):   # many small sites answer only on www or plain http
        r = pf.get(cand)
        if r or getattr(pf._why, "last", "") == "robots.txt says no":
            break
    if not r:
        out["why"] = getattr(pf._why, "last", "did not load"); return out
    final, html = r
    host = urlparse(final).netloc.replace("www.", "")
    links = page_links(final, html)
    mails = sorted(set(re.findall(r'href=["\']mailto:([^"\'?]+)', html, re.I)))[:6]
    tels = sorted(set(re.findall(r'href=["\']tel:([^"\']+)', html, re.I)))[:6]
    out.update(final=final, mailto=mails, tel=tels)
    out["pages"].append({"url": final, "text": text_of(html)[:7000]})
    inner = [(l, u) for l, u in links if urlparse(u).netloc.replace("www.", "") == host and u.rstrip("/") != final.rstrip("/")
             and WANT.search(l + " " + urlparse(u).path) and not re.search(r"\.(pdf|jpg|png|docx?)$", u, re.I)]
    inner.sort(key=lambda lu: next((i for i, k in enumerate(ORDER) if k in (lu[0] + " " + lu[1]).lower()), 99))
    out["links"] = [[l, u] for l, u in inner[:25]]
    out["offsite"] = [[l, u] for l, u in links if urlparse(u).netloc.replace("www.", "") != host and re.search(r"adopt|appl|petfinder|adoptapet|shelterluv|petstablished|donat", l + u, re.I)][:8]
    seen = set()
    for l, u in inner:
        if len(out["pages"]) >= 7: break
        if u in seen: continue
        seen.add(u)
        rr = pf.get(u)
        if rr:
            out["pages"].append({"url": rr[0], "label": l, "text": text_of(rr[1])[:7000]})
    return out


STATE_NAMES = {"AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey",
    "NM": "New Mexico", "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming"}
LEGAL = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "LLC", "LTD", "NFP", "COMPANY", "NONPROFIT", "A", "THE"}
TAIL = {"RESCUE", "RESCUES", "CANINE", "FELINE", "ANIMAL", "ANIMALS", "PET", "PETS", "DOG", "DOGS", "CAT", "CATS", "SOCIETY", "ASSOCIATION", "FOUNDATION", "ORGANIZATION", "GROUP", "NETWORK",
        "SANCTUARY", "ADOPTION", "ADOPTIONS", "PROJECT", "LEAGUE", "ALLIANCE", "CENTER", "SHELTER", "FUND", "TRUST", "SERVICES", "PROGRAM", "TEAM", "CLUB", "FRIENDS", "OF", "AND", "FOR", "IN"}
PETWORD = re.compile(r"\b(rescue|rescued|adopt|adoption|adoptable|foster|dogs?|cats?|kittens?|pupp(y|ies)|animals?|pets?|spay|neuter)\b", re.I)


def guess_candidates(name):
    """Likely web addresses built from a group's registered name, e.g. ANIMAL LOVERS OF EDISTO CANINE RESCUE -> animalloversofedisto.org."""
    toks = [t for t in re.sub(r"[^A-Z0-9 ]", "", name.upper().replace("&", " AND ")).split()]
    while toks and toks[-1] in LEGAL: toks.pop()
    while toks and toks[0] in ("THE", "A"): toks.pop(0)
    stems, cur = [], list(toks)
    for _ in range(3):
        j = "".join(cur).lower()
        if len(j) >= 9 and len(cur) >= 2 and j not in stems: stems.append(j)
        if len(cur) > 2 and cur[-1] in TAIL: cur = cur[:-1]
        else: break
    return [f"{s}.{tld}" for s in stems for tld in ("org", "com")][:6]


_NUM = {"1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR", "5": "FIVE", "6": "SIX", "7": "SEVEN", "8": "EIGHT", "9": "NINE"}
_WORD = {v: k for k, v in _NUM.items()}
GUESS_V = os.environ.get("GUESS_V", "1")   # "2": the wider second pass (Dec 8 2026, after the audit missed fourpaws.org for 4 PAWS RESCUE TEAM)


def guess_candidates2(name):
    """Wider second pass: numbers spelled out or as digits, and shorter stems (4 PAWS RESCUE TEAM -> fourpaws.org, 4paws.org).
    Only addresses the first pass did not already try."""
    toks = [t for t in re.sub(r"[^A-Z0-9 ]", "", name.upper().replace("&", " AND ")).split()]
    while toks and toks[-1] in LEGAL: toks.pop()
    while toks and toks[0] in ("THE", "A"): toks.pop(0)
    forms = [toks, [_NUM.get(t, t) for t in toks], [_WORD.get(t, t) for t in toks]]
    stems = []
    for f in forms:
        cur = list(f)
        while cur:
            j = "".join(cur).lower()
            if len(j) >= 8 and j not in stems: stems.append(j)
            if len(cur) > 1 and cur[-1] in TAIL: cur = cur[:-1]
            else: break
    first = set(guess_candidates(name))
    return [c for c in (f"{s}.{tld}" for s in stems for tld in ("org", "com")) if c not in first][:10]


def guess_ok(g, text):
    """The page must be this group: most of its distinctive name words, its city or state, and pet words. A parked or unrelated page fails."""
    t = " " + re.sub(r"\s+", " ", text.lower()) + " "
    words = [w for w in re.sub(r"[^A-Z0-9 ]", "", g["name"].upper().replace("&", " AND ")).split() if w not in LEGAL and len(w) >= 3]
    key = [w for w in words if w not in TAIL] or words
    hit = sum(1 for w in key if re.search(r"\b" + re.escape(w.lower()), t))
    if not key or hit / len(key) < 0.75: return False
    place = (g.get("city") or "").lower()
    sname = STATE_NAMES.get(g["state"], "").lower()
    if not ((place and re.search(r"\b" + re.escape(place) + r"\b", t)) or (sname and sname in t) or re.search(r",\s*" + g["state"].lower() + r"\b", t)): return False
    if len(PETWORD.findall(t)) < 3: return False
    if re.search(r"domain (is )?for sale|buy this domain|parked free|this domain may be for sale|godaddy\.com/domainsearch", t): return False
    return True


def guess_group(g):
    for dom in (guess_candidates2(g["name"]) if GUESS_V == "2" else guess_candidates(g["name"])):
        r = pf.get("https://" + dom) or pf.get("https://www." + dom)
        if not r: continue
        if guess_ok(g, text_of(r[1])[:20000]):
            out = read_group(dict(g, web=dom))
            if out["pages"]:
                out["guessed"] = True
                return out
    return None


def guess_state(st, d):
    """Groups with no website on record (saved name-only, or still to do): try the address their name suggests. Hits are added as new
    parts, and listed in index.json `guessed` so research runs can write the full record from them."""
    recs = json.load(open(f"data/rescues/{st}.json")) if os.path.exists(f"data/rescues/{st}.json") else []
    has_url = {re.sub(r"\D", "", str(r.get("ein") or "")) for r in recs if r.get("url")}
    rows = json.load(open(f"data/rescues/{st}_registry.json"))
    want = [{"ein": re.sub(r"\D", "", str(r["ein"])), "name": r["name"], "city": r.get("city") or "", "state": st} for r in rows
            if r.get("ein") and r.get("status") in ("todo", "done") and re.sub(r"\D", "", str(r["ein"])) not in has_url and not NOT.search(r["name"].upper())]
    try: old = json.load(urllib.request.urlopen(PAGES.format(st), timeout=120))
    except Exception: old = {"state": st, "read": 0, "parts": 0, "not_loaded": [], "part_of": {}}
    TR = "guess_tried2" if GUESS_V == "2" else "guess_tried"
    want = [g for g in want if g["ein"] not in old["part_of"] and g["ein"] not in old.get(TR, [])]
    with cf.ThreadPoolExecutor(16) as ex:
        res = list(ex.map(guess_group, want))
    good = [r for r in res if r]
    # Second read (Dec 8 2026): records saved with a known website but "reread": true because the reader failed at the time.
    rr = [{"ein": re.sub(r"\D", "", str(r.get("ein") or "")), "name": r.get("org") or "", "city": r.get("city") or "", "state": st, "web": r["url"]}
          for r in recs if r.get("reread") and r.get("url") and r.get("ein")]
    rr = [g for g in rr if g["ein"] not in old.get("reread_tried", [])]
    with cf.ThreadPoolExecutor(16) as ex:
        res2 = [dict(r, reread=True) for r in ex.map(read_group, rr) if r["pages"]]
    old["reread"] = sorted(set(old.get("reread", [])) | {r["ein"] for r in res2})
    old["reread_tried"] = sorted(set(old.get("reread_tried", [])) | {g["ein"] for g in rr})
    print(st, "second reads tried", len(rr), "read", len(res2))
    good += res2
    parts = [good[i:i + 10] for i in range(0, len(good), 10)]
    for i, p in enumerate(parts, old["parts"] + 1):
        (d / f"part-{i:03d}.json").write_text(json.dumps(p, ensure_ascii=False))
        for r in p: old["part_of"][r["ein"]] = i
    old["guessed"] = dict(old.get("guessed", {}), **{r["ein"]: r["web"] for r in good if not r.get("reread")})
    old[TR] = sorted(set(old.get(TR, [])) | {g["ein"] for g in want})
    old["read"] = old.get("read", 0) + len(good); old["parts"] += len(parts)
    (d / "index.json").write_text(json.dumps(old, ensure_ascii=False))
    print(st, "guess tried", len(want), "found", len(good), "new parts", len(parts))


def main():
    states = (sys.argv[1:] or os.environ.get("STATES", "").split())
    for st in states:
        st = st.upper()
        if os.environ.get("RENDER") == "true":   # browser pass for sites the plain reader saw as empty (tools/rescue_render.py)
            import rescue_render
            d = Path("out") / st; d.mkdir(parents=True, exist_ok=True)
            try: rescue_render.render_state(st, d)
            except Exception as e: print(st, "browser read skipped:", repr(e)[:200]); d.rmdir() if not any(d.iterdir()) else None
            continue
        if os.environ.get("GUESS") == "true":
            d = Path("out") / st; d.mkdir(parents=True, exist_ok=True)
            try: guess_state(st, d)
            except Exception as e: print(st, "guess skipped:", repr(e)[:200]); d.rmdir() if not any(d.iterdir()) else None
            continue
        try: groups = json.load(urllib.request.urlopen(RAW.format(st), timeout=120))
        except Exception as e: print(st, "skipped, no IRS list:", repr(e)[:120]); continue
        todo = [g for g in groups if g.get("web") and not NOT.search(g["name"].upper())]
        d = Path("out") / st; d.mkdir(parents=True, exist_ok=True)
        if os.environ.get("RETRY") == "true":
            # second try for sites that did not load: new parts are added after the existing ones, nothing is renumbered
            old = json.load(urllib.request.urlopen(PAGES.format(st), timeout=120))
            miss = {x["ein"] for x in old["not_loaded"] if "robots" not in (x.get("why") or "")}
            with cf.ThreadPoolExecutor(12) as ex:
                res = list(ex.map(read_group, [g for g in todo if g["ein"] in miss]))
            good = [r for r in res if r["pages"]]
            parts = [good[i:i + 10] for i in range(0, len(good), 10)]
            for i, p in enumerate(parts, old["parts"] + 1):
                (d / f"part-{i:03d}.json").write_text(json.dumps(p, ensure_ascii=False))
                for r in p: old["part_of"][r["ein"]] = i
            got = {r["ein"] for r in good}; still = {r["ein"]: r.get("why", "") for r in res if not r["pages"]}
            old["not_loaded"] = [dict(x, why=still.get(x["ein"], x.get("why", ""))) for x in old["not_loaded"] if x["ein"] not in got]
            old["read"] += len(good); old["parts"] += len(parts); old["retried"] = True
            (d / "index.json").write_text(json.dumps(old, ensure_ascii=False))
            print(st, "retried", len(miss), "now read", len(good), "new parts", len(parts)); continue
        with cf.ThreadPoolExecutor(12) as ex:
            res = list(ex.map(read_group, todo))
        good = [r for r in res if r["pages"]]
        parts = [good[i:i + 10] for i in range(0, len(good), 10)]
        for i, p in enumerate(parts, 1):
            (d / f"part-{i:03d}.json").write_text(json.dumps(p, ensure_ascii=False))
        (d / "index.json").write_text(json.dumps({"state": st, "irs_groups": len(groups), "with_website": len(todo), "read": len(good), "parts": len(parts),
            "not_loaded": [{"ein": r["ein"], "name": r["name"], "web": r["web"], "why": r.get("why", "")} for r in res if not r["pages"]],
            "part_of": {r["ein"]: i for i, p in enumerate(parts, 1) for r in p}}, ensure_ascii=False))
        print(st, "groups", len(groups), "with website", len(todo), "read", len(good), "parts", len(parts))


if __name__ == "__main__":
    main()
