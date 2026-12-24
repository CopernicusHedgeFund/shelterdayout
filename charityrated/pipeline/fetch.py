#!/usr/bin/env python3
"""charityrated.com data pull, step 1: download the official IRS public files (US government works, free to reuse).
Every source used here is listed in ../SOURCES.md with its terms. No other site is ever scraped.
Writes the raw files to $RAW (default /tmp/cr/raw) and a discovery report (sizes, row counts, column names) to out/discovery.json."""
import concurrent.futures as cf, csv, io, json, os, sys, time, urllib.request, zipfile

RAW = os.environ.get("RAW", "/tmp/cr/raw"); os.makedirs(RAW, exist_ok=True); os.makedirs("out", exist_ok=True)
UA = {"User-Agent": "charityrated.com data job (Charity Good, a 501(c)(3)); contact hello@charityrated.com"}
STATES = "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy pr".split()
SOI = "https://www.irs.gov/pub/irs-soi/"
FILES = {f"bmf_{s}.csv": f"{SOI}eo_{s}.csv" for s in STATES}
FILES.update({
    "pub78.zip": "https://apps.irs.gov/pub/epostcard/data-download-pub78.zip",
    "revocation.zip": "https://apps.irs.gov/pub/epostcard/data-download-revocation.zip",
    "epostcard.zip": "https://apps.irs.gov/pub/epostcard/data-download-epostcard.zip",
})
for yy in ("23", "24", "25"):
    FILES[f"soi{yy}_990.zip"] = f"{SOI}{yy}eoextract990.zip"
    FILES[f"soi{yy}_doc.xlsx"] = f"{SOI}{yy}eofinextractdoc.xlsx"
FILES["soi23_ez.zip"] = f"{SOI}23eoextractez.zip"
FILES["soi24_ez.zip"] = f"{SOI}24eoextract990EZ.zip"
FILES["soi25_ez.zip"] = f"{SOI}25eoextract990EZ.zip"

def get(name, url):
    dest = os.path.join(RAW, name)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=900) as r, open(dest, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b: break
                    f.write(b)
            return name, os.path.getsize(dest), None
        except Exception as e:
            err = str(e); time.sleep(5 * (attempt + 1))
    return name, 0, err

def peek_text(fh, delim):
    """Header + up to 3 rows + row count of a delimited text stream."""
    rd = csv.reader(io.TextIOWrapper(fh, encoding="latin-1", newline=""), delimiter=delim)
    head = next(rd, []); rows = []; n = 0
    for r in rd:
        n += 1
        if len(rows) < 3: rows.append(r)
    return {"columns": head, "rows": n, "sample": rows}

if __name__ == "__main__":
    rep = {"started": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "files": {}}
    with cf.ThreadPoolExecutor(8) as ex:
        for name, size, err in ex.map(lambda kv: get(*kv), FILES.items()):
            rep["files"][name] = {"bytes": size, **({"error": err} if err else {})}
            print(name, size, err or "")
    for name, info in rep["files"].items():
        p = os.path.join(RAW, name)
        if info.get("error") or not os.path.exists(p): continue
        try:
            if name.startswith("bmf_"):
                if name in ("bmf_co.csv", "bmf_ny.csv"):
                    with open(p, "rb") as fh: info.update(peek_text(fh, ","))
                    info["sample"] = []   # BMF rows hold street addresses; keep columns only in the report
            elif name.endswith(".zip"):
                z = zipfile.ZipFile(p); info["members"] = [(m.filename, m.file_size) for m in z.infolist()]
                m = max(z.infolist(), key=lambda x: x.file_size)
                with z.open(m) as fh:
                    first = fh.readline().decode("latin-1")
                delim = "|" if first.count("|") > first.count(",") else ("\t" if first.count("\t") > first.count(",") else ",")
                with z.open(m) as fh: info.update(peek_text(fh, delim)); info["delimiter"] = delim
                if not name.startswith("soi"): info["sample"] = []   # postcard/revocation rows can hold home addresses and officer names
        except Exception as e:
            info["peek_error"] = str(e)
    rep["finished"] = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    json.dump(rep, open("out/discovery.json", "w"), indent=1)
    bad = [k for k, v in rep["files"].items() if v.get("error")]
    print("FAILED:", bad)
    sys.exit(1 if len(bad) > 10 else 0)
