"""Collect candidate photos for the daily social posts (quarterly refill; see tools/photo_refill.md).

Runs on a GitHub runner (.github/workflows/photo_candidates.yml). Finds public-domain photos (CC0 or
Public Domain Mark: free to use, no attribution needed) of dogs and cats through the Openverse catalog's
public API (no account or key), downloads them, crops each to Instagram's 4:5 portrait (1080x1350) into
src/social_new/, writes data/photo_candidates.json and numbered contact sheets for review.
Nothing here is posted: a reviewer moves the good ones into src/social/ afterwards.

usage: photo_candidates.py <how many candidates>
"""
import hashlib, json, os, random, subprocess, sys, time, urllib.parse, urllib.request

WANT = int(sys.argv[1]) if len(sys.argv) > 1 else 260
API = "https://api.openverse.org/v1/images/"
UA = {"User-Agent": "ShelterDayOutPhotoRefill/1.0 (+https://shelterdayout.com; hello@shelterdayout.com)"}
QUERIES = {
    "dog": ["happy dog", "dog portrait", "puppy", "dog walk park", "dog hiking", "dog smiling", "rescue dog",
            "dog playing fetch", "dog beach", "dog grass", "old dog", "mixed breed dog", "dog car ride",
            "dog leash walk", "dog snow", "dog sleeping", "dog running", "puppy playing", "dog face", "dog tongue",
            "dog close up", "labrador", "golden retriever", "terrier", "dog field", "dog autumn leaves"],
    "cat": ["cat portrait", "kitten", "tabby cat", "cat sleeping", "cat window", "black cat", "orange cat",
            "cat playing", "cat face", "kitten playing", "cat sunbathing", "cat couch", "white cat", "calico cat",
            "grey cat", "cat garden", "cat yawning", "fluffy cat"],
}
SHARE = {"dog": 0.62, "cat": 0.38}


def get(url, timeout=40):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()


def main():
    known = set()
    try:
        d = json.load(open("data/social_photos.json"))
        for p in d.get("photos", []):
            known.add(str(p.get("id")))
        known.update(str(x) for x in d.get("rejected", []))
    except Exception:
        pass
    os.makedirs("src/social_new", exist_ok=True)
    rnd = random.Random(time.strftime("%Y-%m"))
    found, seen, calls = [], set(known), 0
    for kind, qs in QUERIES.items():
        need = int(WANT * SHARE[kind]) + 1
        got = []
        qs = qs[:]
        rnd.shuffle(qs)
        for q in qs:
            if calls >= 90:
                break
            for page in (1, 2):
                params = {"q": q, "license": "cc0,pdm", "page_size": 20, "page": page, "category": "photograph",
                          "size": "large", "mature": "false"}
                try:
                    calls += 1
                    res = json.loads(get(API + "?" + urllib.parse.urlencode(params)))
                except Exception as e:
                    print("search failed", q, page, str(e)[:120])
                    time.sleep(8)
                    break
                time.sleep(3.2)
                rows = res.get("results", [])
                for r in rows:
                    oid = "ov" + hashlib.sha1(r["id"].encode()).hexdigest()[:10]
                    w, h = r.get("width") or 0, r.get("height") or 0
                    if oid in seen or r["id"] in seen or min(w, h) < 1080 or r.get("mature"):
                        continue
                    if r.get("license") not in ("cc0", "pdm"):
                        continue
                    seen.add(oid)
                    got.append({"id": oid, "kind": kind, "openverse_id": r["id"], "title": (r.get("title") or "")[:120],
                                "creator": (r.get("creator") or "")[:80], "license": r["license"],
                                "source": r.get("source") or "", "page": r.get("foreign_landing_url") or "",
                                "url": r.get("url") or "", "query": q})
                if len(rows) < 20:
                    break
        # variety: take turns between the searches, and at most 5 photos from any one photographer
        # (one photo shoot can otherwise fill the whole batch)
        byq = {}
        for c in got:
            byq.setdefault(c["query"], []).append(c)
        mixed, per_creator = [], {}
        while any(byq.values()):
            for q in list(byq):
                if byq[q]:
                    c = byq[q].pop(0)
                    who = (c["source"], c["creator"].lower())
                    if per_creator.get(who, 0) < 5:
                        per_creator[who] = per_creator.get(who, 0) + 1
                        mixed.append(c)
        found += mixed
        print(kind, "matches", len(got), "wanted", need)
    out, per = [], {"dog": 0, "cat": 0}
    for c in found:
        need = int(WANT * SHARE[c["kind"]]) + 1
        if per[c["kind"]] >= need:
            continue
        dest = f"src/social_new/{c['kind']}-{c['id']}.jpg"
        try:
            data = get(c["url"], 60)
            if len(data) < 40000:
                raise ValueError("too small")
            open("/tmp/in.img", "wb").write(data)
            subprocess.run(["convert", "/tmp/in.img[0]", "-auto-orient", "-resize", "1080x1350^", "-gravity", "center",
                            "-extent", "1080x1350", "-strip", "-quality", "84", dest], check=True, capture_output=True)
        except Exception as e:
            print("skip", c["id"], str(e)[:100])
            continue
        per[c["kind"]] += 1
        c["n"] = len(out) + 1
        c["file"] = os.path.basename(dest)
        out.append(c)
        time.sleep(0.4)
    # numbered contact sheets, 20 photos each, so a reviewer can look at the whole batch quickly
    for i in range(0, len(out), 20):
        args = ["montage"]
        for c in out[i:i + 20]:
            args += ["-label", str(c["n"]), "src/social_new/" + c["file"]]
        args += ["-tile", "5x4", "-geometry", "300x375+6+6", "-pointsize", "26", "-background", "white",
                 f"src/social_new/sheet-{i // 20 + 1:02d}.jpg"]
        subprocess.run(args, check=True)
    json.dump({"made": time.strftime("%Y-%m-%d"), "source": "Openverse catalog, CC0 / Public Domain Mark only",
               "candidates": out}, open("data/photo_candidates.json", "w"), indent=1)
    print("candidates", len(out), per, "api calls", calls)


main()
