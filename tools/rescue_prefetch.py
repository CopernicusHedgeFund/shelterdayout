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


def main():
    states = (sys.argv[1:] or os.environ.get("STATES", "").split())
    for st in states:
        st = st.upper()
        groups = json.load(urllib.request.urlopen(RAW.format(st), timeout=120))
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
