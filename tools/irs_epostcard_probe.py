import io, urllib.request, zipfile, sys
u = "https://apps.irs.gov/pub/epostcard/data-download-epostcard.zip"
raw = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=300).read()
print("bytes", len(raw))
z = zipfile.ZipFile(io.BytesIO(raw)); print(z.namelist())
with z.open(z.namelist()[0]) as f:
    n = 0; web = 0
    for line in f:
        n += 1
        parts = line.decode("latin-1").rstrip("\n").split("|")
        if n <= 3: print(len(parts), [ (i, p[:14]) for i, p in enumerate(parts)])
        if any(p.lower().startswith(("http", "www.")) for p in parts): web += 1
    print("rows", n, "with a web address", web)
