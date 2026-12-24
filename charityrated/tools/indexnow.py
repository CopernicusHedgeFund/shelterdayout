"""Tell IndexNow (Bing, Yandex, Seznam, Naver) about newly released charityrated.com pages.
Usage: python3 indexnow.py OLD NEW   -> hub pages when OLD == 0, plus charity pages ranked OLD+1..NEW in the sitemaps."""
import json, re, sys, time, urllib.request, urllib.error
old, new = int(sys.argv[1]), int(sys.argv[2])
key = re.search(r'INDEXNOW_KEY = "([0-9a-f]+)"', open("charityrated/worker/src/index.js").read()).group(1)
UA = {"user-agent": "CharityRatedBot/1.0 (+https://charityrated.com/bot/)"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode()
kf = get(f"https://charityrated.com/{key}.txt").strip()
print("key file ok" if kf == key else f"KEY FILE MISMATCH: {kf[:60]!r}")
urls = []
for sm in re.findall(r"<loc>([^<]+)</loc>", get("https://charityrated.com/sitemap.xml")):
    locs = re.findall(r"<loc>([^<]+)</loc>", get(sm))
    if "sitemap-hubs" in sm: urls += locs if old == 0 else []
    else:
        i = int(re.search(r"charities-(\d+)", sm).group(1)); start = (i - 1) * 40000
        urls += [u for k, u in enumerate(locs, start + 1) if old < k <= new]
print(len(urls), "urls to submit")
ok = True
for i in range(0, len(urls), 9000):
    body = json.dumps({"host": "charityrated.com", "key": key, "keyLocation": f"https://charityrated.com/{key}.txt", "urlList": urls[i:i + 9000]}).encode()
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8", **UA}), timeout=60) as r:
                print("IndexNow", r.status, len(urls[i:i + 9000])); break
        except urllib.error.HTTPError as e:
            print("IndexNow", e.code, e.read()[:300], "attempt", attempt)
            if attempt == 3: ok = False
            time.sleep(60)
sys.exit(0 if ok else 1)
