#!/usr/bin/env python3
"""charityrated.com data build, step 2: join the IRS files from fetch.py into one SQLite database (out/charities.db) and
score each charity with methodology v1 (see ../METHODOLOGY.md). Writes out/stats.json (counts, score bands, column
mapping coverage) and out/top_sample.json (the 200 largest charities' computed profiles, for checking against filings).

Privacy rules (Master Plan, Data sources and legal rules):
- 501(c)(3) organizations only (charities a donor can give deductibly to or that apply for that status).
- Street address is kept ONLY for full 990 / 990-EZ filers (organizations with staff and offices). Small postcard filers
  get city + state only, because their address is often a volunteer's home. The 'in care of' name is never kept.
- No people's names are stored in this step."""
import csv, gc, glob, gzip, io, json, os, re, sqlite3, statistics, sys, time, zipfile
from collections import Counter, defaultdict

RAW = os.environ.get("RAW", "/tmp/cr/raw"); os.makedirs("out", exist_ok=True)
csv.field_size_limit(1 << 30)
DB = "out/charities.db"
if os.path.exists(DB): os.remove(DB)
con = sqlite3.connect(DB); cur = con.cursor()
stats = {"built": time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), "methodology": "v1.1", "mapping": {}, "warnings": []}

CITY_FIX = {"SPGS": "SPRINGS", "SPGS.": "SPRINGS", "SPRGS": "SPRINGS", "SPRNGS": "SPRINGS", "HTS": "HEIGHTS", "HGTS": "HEIGHTS",
            "BCH": "BEACH", "VLY": "VALLEY", "MTN": "MOUNTAIN", "FT": "FORT", "MT": "MOUNT", "PK": "PARK", "VLG": "VILLAGE",
            "LK": "LAKE", "CY": "CITY", "TWP": "TOWNSHIP", "JCT": "JUNCTION", "CTR": "CENTER", "GDNS": "GARDENS", "SPG": "SPRING"}
def fix_city(c):
    # IRS master file abbreviates long city names ("COLORADO SPGS"); expand the unambiguous abbreviations
    return " ".join(CITY_FIX.get(w, w) for w in c.upper().split())

def num(x):
    try: return float(str(x).replace(",", "").strip() or "nan")
    except: return float("nan")
def ok(x): return x == x  # not NaN

# ---------- 1. Business Master File (every IRS-recognized organization) ----------
orgs = {}
for p in sorted(glob.glob(f"{RAW}/bmf_*.csv")):
    with open(p, encoding="latin-1", newline="") as fh:
        for r in csv.DictReader(fh):
            if (r.get("SUBSECTION") or "").strip() not in ("03", "3"): continue
            ein = (r.get("EIN") or "").strip().zfill(9)
            orgs[ein] = {
                "ein": ein, "name": (r.get("NAME") or "").strip(), "sort_name": (r.get("SORT_NAME") or "").strip(),
                "street": (r.get("STREET") or "").strip(), "city": fix_city((r.get("CITY") or "").strip()).title(),
                "state": (r.get("STATE") or "").strip(), "zip": (r.get("ZIP") or "").strip()[:5],
                "ntee": (r.get("NTEE_CD") or "").strip().upper(), "ruling": (r.get("RULING") or "").strip(),
                "deductibility": (r.get("DEDUCTIBILITY") or "").strip(), "foundation": (r.get("FOUNDATION") or "").strip(),
                "status": (r.get("STATUS") or "").strip(), "filing_req": (r.get("FILING_REQ_CD") or "").strip(),
                "tax_period": (r.get("TAX_PERIOD") or "").strip(), "group": (r.get("GROUP") or "").strip(),
                "affiliation": (r.get("AFFILIATION") or "").strip(),
                "asset_amt": num(r.get("ASSET_AMT")), "income_amt": num(r.get("INCOME_AMT")), "revenue_amt": num(r.get("REVENUE_AMT")),
            }
stats["bmf_501c3"] = len(orgs); print("BMF 501(c)(3):", len(orgs))

def zrows(name):
    p = f"{RAW}/{name}"
    if not os.path.exists(p): stats["warnings"].append(f"missing {name}"); return
    z = zipfile.ZipFile(p); m = max(z.infolist(), key=lambda x: x.file_size)
    with z.open(m) as fh:
        first = ""
        for _ in range(5):
            first = fh.readline().decode("latin-1")
            if first.strip(): break
    delim = "|" if first.count("|") > first.count(",") else ("\t" if first.count("\t") > first.count(",") else ",")
    with z.open(m) as fh:
        rd = csv.reader(io.TextIOWrapper(fh, encoding="latin-1", newline=""), delimiter=delim, quoting=csv.QUOTE_NONE if delim == "|" else csv.QUOTE_MINIMAL)
        for row in rd:
            if row and any(c.strip() for c in row): yield row

# ---------- 2. Pub 78 (eligible to receive tax-deductible gifts) and auto-revocation list ----------
pub78 = set()
for r in zrows("pub78.zip") or []:
    if r and re.fullmatch(r"\d{9}", r[0].strip()): pub78.add(r[0].strip())
revoked = {}
for r in zrows("revocation.zip") or []:
    if len(r) > 11 and re.fullmatch(r"\d{9}", r[0].strip()):
        revoked[r[0].strip()] = {"revoked": r[9].strip(), "reinstated": r[11].strip()}
stats["pub78"] = len(pub78); stats["revocations"] = len(revoked)

# ---------- 3. SOI annual financial extracts (Form 990 and 990-EZ), newest year wins, older years kept for trends ----------
# Column names have changed between years, so each field lists the names it may appear under. stats.mapping records
# which name matched in each file so a missing field is visible instead of silently zero.
F990 = {
    "ein": ["EIN", "ein"], "tax_pd": ["TAX_PD", "tax_pd", "TAXPRD", "TAX_PRD"],
    "revenue": ["TOTREVENUE", "totrevenue", "TOTAL_REVENUE", "TotalRevenueCurrentYear"],
    "expenses": ["TOTFUNCEXPNS", "totfuncexpns", "TOTAL_EXPENSES", "TotalFunctionalExpenses"],
    "program_exp": ["TOTPRGMSRVCEXP", "PRGMSRVCEXPNS", "totprgmservexp", "PROGRAM_SERVICE_EXPENSES", "TOTPROGSRVCEXPNS", "PrgrmSrvcExpns"],
    "mgmt_exp": ["TOTMGMTGNRLEXP", "MGMTGNRLEXPNS", "totmgmtgnrlexp"],
    "fundraising_exp": ["TOTFNDRSNGEXP", "FNDRSNGEXPNS", "totfndrsngexp"],   # NOT profndraising: that is only outside fundraiser fees
    "contributions": ["TOTCNTRBGFTS", "totcntrbgfts", "TOTCNTRBS"],
    "program_rev": ["TOTPRGMREVNUE", "totprgmrevnue"],
    "assets_end": ["TOTASSETSEND", "totassetsend"], "liab_end": ["TOTLIABEND", "totliabend"],
    "net_assets_end": ["TOTNETASSETEND", "totnetassetend", "TOTNETASSETSEND"],
    "cash_end": ["NONINTCASHEND", "nonintcashend", "CASHNONINTEND"], "savings_end": ["SVNGSTEMPINVEND", "svngstempinvend"],
    "officer_comp": ["COMPNSATNCURROFCR", "compnsatncurrofcr"],
    "voting_members": ["NOVOTINGMEMBERS", "NBRVOTINGMEMBERS", "VOTINGMEMBERSCNT"],
    "independent_members": ["NOINDEPENDENTMEMBERS", "NBRINDEPENDENTMEMBERS", "INDEPVOTINGMEMBERSCNT"],
    "audited": ["FINSTMNTSAUDITEDIND", "AUDITEDFINSTMNTS", "AUDTDFINSTMNTS"],
    "coi_policy": ["CONFLICTOFINTRSTPLCYIND", "CONFLICTINTERESTPOLICY", "CNFLCTINTRSTPLCY"],
    "whistleblower": ["WHISTLEBLOWERPLCYIND", "WHISTLEBLOWERPOLICY", "WHSTLBLWRPLCY"],
    "doc_retention": ["DOCRETENTIONPLCYIND", "DOCUMENTRETENTIONPOLICY", "DCMNTRTNTNPLCY"],
    "website": ["WEBSITE", "WEBSITEADDRESSTXT", "WEBSITEADDRESS"],
}
FEZ = {
    "ein": ["EIN", "ein"], "tax_pd": ["TAX_PD", "tax_pd", "TAXPRD", "taxpd"],
    "revenue": ["TOTREVNUE", "TOTREVENUE", "totrevnue", "totrevenue"], "expenses": ["TOTEXPNS", "totexpns", "TOTALEXPENSES"],
    "contributions": ["TOTCNTRBS", "totcntrbs"], "program_exp": ["TOTPRGMSRVCEXP", "PRGMSRVCEXPNS"],
    "assets_end": ["TOTASSETSEND", "totassetsend", "TOTASSETSEOY"], "liab_end": ["TOTLIABEND", "totliabend", "TOTLIABEOY"],
    "net_assets_end": ["NETASSETSEND", "netassetsend", "TOTNETASSETSEND"], "website": ["WEBSITE", "WEBSITEADDRESSTXT"],
}
def load_extract(name, spec, form):
    it = zrows(name)
    if it is None: return {}
    head = next(it, None)
    if not head: return {}
    up = [h.strip().upper() for h in head]; idx = {}
    for k, names in spec.items():
        for n in names:
            if n.upper() in up: idx[k] = up.index(n.upper()); break
    stats["mapping"][name] = {"matched": {k: head[v] for k, v in idx.items()}, "missing": [k for k in spec if k not in idx], "columns": len(head)}
    out = {}
    if "ein" not in idx: stats["warnings"].append(f"{name}: no EIN column"); return out
    for r in it:
        if len(r) < len(head) - 2: continue
        ein = r[idx["ein"]].strip().zfill(9); d = {"form": form}
        for k, i in idx.items():
            if k == "ein" or i >= len(r): continue
            v = r[i].strip()
            d[k] = v if k in ("website", "tax_pd", "audited", "coi_policy", "whistleblower", "doc_retention") else num(v)
        prev = out.get(ein)
        if not prev or str(d.get("tax_pd", "")) >= str(prev.get("tax_pd", "")): out[ein] = d
    return out

years = defaultdict(dict)    # ein -> {tax_pd: record}
latest = {}
for yy in ("23", "24", "25"):
    for name, spec, form in ((f"soi{yy}_990.zip", F990, "990"), (f"soi{yy}_ez.zip", FEZ, "990EZ")):
        for ein, d in load_extract(name, spec, form).items():
            years[ein][str(d.get("tax_pd", yy))] = d
            if ein not in latest or str(d.get("tax_pd", "")) >= str(latest[ein].get("tax_pd", "")) or (d["form"] == "990" and latest[ein]["form"] != "990" and str(d.get("tax_pd","")) == str(latest[ein].get("tax_pd",""))):
                latest[ein] = d
stats["soi_orgs"] = len(latest)

# ---------- 3b. Full e-file returns from the XML lanes (preferred: functional expenses + governance answers) ----------
XML = os.environ.get("XML", "/tmp/cr/xml"); xml_ct = 0; xml_files = sorted(glob.glob(f"{XML}/**/*.jsonl.gz", recursive=True))
for xp in xml_files:
    with gzip.open(xp, "rt", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line); xml_ct += 1
            ein = d["ein"]; tp = (d.get("tax_end") or "").replace("-", "")[:6]
            if not tp: continue
            d["tax_pd"] = tp; d["src"] = "xml"
            old = years[ein].get(tp)
            if old and old.get("src") == "xml" and (old.get("amended", 0) > d.get("amended", 0) or (old["form"] == "990" and d["form"] != "990")): continue
            if old and old.get("src") != "xml":
                for k, v in old.items(): d.setdefault(k, v)   # SOI extract fills any gap in the same return
            years[ein][tp] = d
for ein, ys in years.items():
    tp = max(ys); latest[ein] = ys[tp]
    for k in list(ys):   # older years: keep only what the trend chart needs (memory)
        if k != tp: ys[k] = {"revenue": ys[k].get("revenue"), "expenses": ys[k].get("expenses")}
gc.collect()
stats["xml_files"] = len(xml_files); stats["xml_returns"] = xml_ct; stats["orgs_with_xml"] = sum(1 for d in latest.values() if d.get("src") == "xml")

# ---------- 4. Small-charity postcards (990-N): filing year + the website the charity gave, nothing else ----------
postcard = {}
for r in zrows("epostcard.zip") or []:
    if len(r) > 7 and re.fullmatch(r"\d{9}", r[0].strip()):
        yr = r[1].strip()
        if r[0] not in postcard or yr >= postcard[r[0]]["year"]:
            postcard[r[0].strip()] = {"year": yr, "website": r[7].strip()}
stats["postcards"] = len(postcard)

# ---------- 4b. Website check results (CharityRatedBot, robots.txt respected; organization facts only) ----------
webchk = {}
WEB = os.environ.get("WEB", "/tmp/cr/web")
for wp in sorted(glob.glob(f"{WEB}/*.jsonl.gz")):
    with gzip.open(wp, "rt", encoding="utf-8") as fh:
        for line in fh:
            w = json.loads(line); webchk[w["ein"]] = w
stats["web_checked"] = len(webchk); stats["web_ok"] = sum(1 for w in webchk.values() if w.get("status") == 200)
stats["web_donate"] = sum(1 for w in webchk.values() if w.get("donate")); stats["web_robots_blocked"] = sum(1 for w in webchk.values() if w.get("robots_blocked"))

# ---------- 5. Scoring, methodology v1 ----------
def yes(v): return str(v).strip().upper() in ("Y", "1", "X", "TRUE", "YES")
def clamp(x, a=0.0, b=100.0): return max(a, min(b, x))
def band(s):
    return "Exceptional" if s >= 85 else "Strong" if s >= 70 else "Fair" if s >= 50 else "Concerns"
def peer_key(o, f):
    rev = f.get("revenue", float("nan")); size = "s" if not ok(rev) or rev < 1e6 else "m" if rev < 1e7 else "l" if rev < 1e8 else "x"
    return (o["ntee"][:1] or "Z") + size

# efficiency peers: program share by cause letter x size
peer_prog = defaultdict(list)
for ein, f in latest.items():
    o = orgs.get(ein)
    if not o or f["form"] != "990": continue
    e, p = f.get("expenses", float("nan")), f.get("program_exp", float("nan"))
    if ok(e) and ok(p) and e > 0: peer_prog[peer_key(o, f)].append(p / e)
peer_med = {k: statistics.median(v) for k, v in peer_prog.items() if len(v) >= 20}
peer_comp = defaultdict(list)
for ein, f in latest.items():
    o = orgs.get(ein)
    if o and f.get("top_comp", 0) and f["top_comp"] > 0: peer_comp[peer_key(o, f)].append(f["top_comp"])
comp_med = {k: statistics.median(v) for k, v in peer_comp.items() if len(v) >= 20}

def score(o, f, ein):
    p = {}; flags = []
    # 1. Legitimacy (all)
    leg = 100.0
    rv = revoked.get(ein)
    if rv and not rv["reinstated"]: leg = 0; flags.append("revoked")
    elif rv: leg -= 25; flags.append("revoked_then_reinstated")
    if ein not in pub78 and o["deductibility"] not in ("1",): leg -= 30; flags.append("not_in_pub78")
    if o["status"] not in ("01", "1", ""): leg -= 20; flags.append(f"status_{o['status']}")
    p["legitimacy"] = clamp(leg)
    if not f: return p, flags
    rev, exp = f.get("revenue", float("nan")), f.get("expenses", float("nan"))
    # 2. Financial health: months of reserves, surplus, debt
    fh = []
    net = f.get("net_assets_end", float("nan"))
    if ok(net) and ok(exp) and exp > 0:
        months = 12 * net / exp
        fh.append(clamp(months / 12 * 100))  # 12+ months of net assets = full marks
    if ok(rev) and ok(exp) and exp > 0:
        margin = (rev - exp) / exp
        fh.append(clamp(70 + margin * 300))   # break-even 70, +10% margin = 100, -23% = 0
        if margin < -0.25: flags.append("large_deficit")
    a, l = f.get("assets_end", float("nan")), f.get("liab_end", float("nan"))
    if ok(a) and ok(l) and a > 0: fh.append(clamp(100 - max(0, l / a - 0.3) * 140))
    if fh: p["financial"] = sum(fh) / len(fh)
    # 3. Efficiency (990 only): program share vs peers + fundraising cost per $1 raised
    if f["form"] == "990":
        ef = []; pe = f.get("program_exp", float("nan"))
        if ok(pe) and ok(exp) and exp > 0:
            share = pe / exp; med = peer_med.get(peer_key(o, f), 0.75)
            ef.append(clamp(75 + (share - med) * 250))
            if share < 0.5: flags.append("program_share_under_50pct")
        fe, c = f.get("fundraising_exp", float("nan")), f.get("contributions", float("nan"))
        if ok(fe) and ok(c) and c > 0:
            cost = fe / c; ef.append(clamp(100 - max(0, cost - 0.1) * 250))
            if cost > 0.5: flags.append("fundraising_over_50c_per_dollar")
        if ef: p["efficiency"] = sum(ef) / len(ef)
        # 4. Accountability: governance answers on the 990
        ac = []
        vm, im = f.get("voting_members", float("nan")), f.get("independent_members", float("nan"))
        if ok(vm) and vm > 0 and ok(im): ac.append(clamp(100 * im / vm)); flags += ["board_under_3"] if vm < 3 else []
        for k in ("audited", "coi_policy", "whistleblower", "doc_retention"):
            if k in f: ac.append(100 if yes(f[k]) else 0)
        if f.get("material_diversion") == 1: ac.append(0); flags.append("material_diversion")
        if f.get("excess_benefit") == 1: ac.append(0); flags.append("excess_benefit")
        if ac: p["accountability"] = sum(ac) / len(ac)
    # 5. Transparency: website listed on the return (claimed profile adds later)
    listed = bool(f.get("website") and str(f["website"]).strip().upper() not in ("", "N/A", "NONE", "NA"))
    w = webchk.get(ein)
    if w and not w.get("robots_blocked"):
        # v1.2: checked website facts. Many sites draw their menus with scripts, so a missing link is not proof it's absent:
        # the site working is the main signal (listed 40, loads 30, https 15 = 85) and found links only add a bonus (5 each).
        t = 40 * listed + 30 * (w.get("status") == 200) + 15 * bool(w.get("https") and w.get("status") == 200) + 5 * bool(w.get("donate")) + 5 * bool(w.get("privacy")) + 5 * bool(w.get("financials"))
        p["transparency"] = float(max(t, 40 if listed else 0))
    else:
        p["transparency"] = 100 if listed else 40   # not checked yet (or the site's robots.txt says no): v1 rule
    return p, flags

W = {"financial": 30, "efficiency": 30, "accountability": 25, "transparency": 15}   # v1.1: legitimacy is a pass/fail gate, not points

cur.executescript("""
CREATE TABLE charity(ein TEXT PRIMARY KEY, name TEXT, city TEXT, state TEXT, zip TEXT, street TEXT, ntee TEXT, ruling TEXT,
  depth TEXT, form TEXT, tax_pd TEXT, revenue REAL, expenses REAL, program_exp REAL, fundraising_exp REAL, contributions REAL,
  assets REAL, liabilities REAL, net_assets REAL, website TEXT, pub78 INTEGER, revoked TEXT, score REAL, band TEXT,
  p_legit REAL, p_fin REAL, p_eff REAL, p_acct REAL, p_transp REAL, flags TEXT, years INTEGER, indexable INTEGER, release_rank INTEGER,
  mission TEXT, programs TEXT, employees REAL, volunteers REAL, top_comp REAL, top_comp_peer REAL, formation_yr TEXT, history TEXT,
  voting_members REAL, independent_members REAL, audited INTEGER, coi_policy INTEGER, whistleblower INTEGER, doc_retention INTEGER, peer_prog_share REAL,
  web_final TEXT, web_ok INTEGER, web_https INTEGER, donate_url TEXT, social TEXT, has_privacy INTEGER, has_financials INTEGER, web_checked TEXT);
""")
bands = Counter(); depth_ct = Counter(); by_state = Counter(); idx_ct = Counter(); rows = []
INS = f"INSERT INTO charity VALUES ({','.join('?'*56)})"
def web_cols(w):
    if not w or w.get('robots_blocked'): return (None,) * 7 + ((w or {}).get('t'),)
    return (w.get('final'), int(w.get('status') == 200), w.get('https'), w.get('donate'), json.dumps(w['social']) if w.get('social') else None, w.get('privacy'), w.get('financials'), w.get('t'))
for ein, o in orgs.items():
    f = latest.get(ein)
    # Full needs the Part IX functional expense split (program / management / fundraising); without it the efficiency
    # pillar can't be scored, so the charity is rated at Basic depth instead of getting a re-weighted Full score.
    parts_ok = True
    if f and f.get("func_total") and ok(f.get("program_exp", float("nan"))):
        parts = (f.get("program_exp") or 0) + (f.get("mgmt_exp") or 0) + (f.get("fundraising_exp") or 0)
        parts_ok = abs(parts - f["func_total"]) <= max(1.0, abs(f["func_total"]) * 0.02)
    if f and f["form"] == "990" and ok(f.get("program_exp", float("nan"))) and parts_ok: depth = "Full"
    elif f: depth = "Basic"
    else: depth = "Verified"
    if f and not parts_ok: f = {k: v for k, v in f.items() if k not in ("program_exp", "mgmt_exp", "fundraising_exp")}   # columns don't add up: don't use them
    pill, flags = score(o, f, ein)
    if depth == "Verified":
        s = None; b = "Verified" if pill["legitimacy"] >= 70 else "Not verified"
    else:
        sc = {k: v for k, v in pill.items() if k in W}
        tw = sum(W[k] for k in sc); s = round(sum(sc[k] * W[k] for k in sc) / tw, 1) if tw else None
        if s is not None and pill.get("legitimacy", 100) < 70: s = min(s, 49.0)   # failed legitimacy gate: capped at Concerns
        if pill.get("legitimacy", 100) == 0: s = 0.0
        b = band(s)
    F = f or {}
    pc = postcard.get(ein, {})
    web = (f or {}).get("website") or pc.get("website") or ""
    # Index only data-rich pages (research check, Dec 23 2026): Full and Basic filers. Postcard filers stay noindex.
    indexable = 1 if depth in ("Full", "Basic") else 0
    disp = (F.get("filer_name") or "").strip() or o["name"]
    rows.append((ein, disp, o["city"], o["state"], o["zip"], o["street"] if depth != "Verified" else "", o["ntee"], o["ruling"],
                 depth, (f or {}).get("form"), str((f or {}).get("tax_pd", "")),
                 *[(f or {}).get(k) if ok((f or {}).get(k, float("nan"))) else None for k in ("revenue", "expenses", "program_exp", "fundraising_exp", "contributions", "assets_end", "liab_end", "net_assets_end")],
                 web, int(ein in pub78), (revoked.get(ein) or {}).get("revoked"), s, b,
                 pill.get("legitimacy"), pill.get("financial"), pill.get("efficiency"), pill.get("accountability"), pill.get("transparency"),
                 ",".join(flags), len(years.get(ein, {})), indexable, None,
                 F.get("mission"), json.dumps(F["programs"]) if F.get("programs") else None, F.get("employees"), F.get("volunteers"), F.get("top_comp"),
                 comp_med.get(peer_key(o, F)) if F else None, F.get("formation_yr"),
                 json.dumps([[tp, y.get("revenue"), y.get("expenses")] for tp, y in sorted(years.get(ein, {}).items())]) if years.get(ein) else None,
                 F.get("voting_members"), F.get("independent_members"), *[(int(yes(F[k])) if k in F and F[k] not in (None, "") else None) for k in ("audited", "coi_policy", "whistleblower", "doc_retention")],
                 peer_med.get(peer_key(o, F)) if F and F.get("form") == "990" else None,
                 *web_cols(webchk.get(ein))))
    if len(rows) >= 50000: cur.executemany(INS, rows); rows = []
    bands[b] += 1; depth_ct[depth] += 1; by_state[o["state"]] += 1; idx_ct[indexable] += 1
cur.executemany(INS, rows); rows = []; con.commit()
# Release order for batch indexing: Full filers largest first, then Basic filers largest first (research check, Dec 23 2026).
cur.execute("""UPDATE charity SET release_rank = (SELECT rk FROM (SELECT ein e, ROW_NUMBER() OVER (ORDER BY (depth='Full') DESC, revenue DESC) rk
  FROM charity WHERE indexable=1) WHERE e=charity.ein) WHERE indexable=1""")
IDX_SQL = [
    "CREATE INDEX IF NOT EXISTS ix_state_rev ON charity(state, revenue)",
    "CREATE INDEX IF NOT EXISTS ix_state_city_rev ON charity(state, city, revenue)",
    "CREATE INDEX IF NOT EXISTS ix_cause_rev ON charity(substr(ntee,1,1), revenue)",
    "CREATE INDEX IF NOT EXISTS ix_state_cause_rev ON charity(state, substr(ntee,1,1), revenue)",
    "CREATE INDEX IF NOT EXISTS ix_state_cause_score ON charity(state, substr(ntee,1,1), score, revenue)",
    "CREATE INDEX IF NOT EXISTS ix_state_band ON charity(state, band)",
    "CREATE INDEX IF NOT EXISTS ix_band ON charity(band)",
    "CREATE INDEX IF NOT EXISTS ix_rev ON charity(revenue)",
]
cur.executescript("""
CREATE TABLE city_counts AS SELECT state, city, COUNT(*) n, SUM(score IS NOT NULL) rated FROM charity GROUP BY state, city;
CREATE TABLE state_counts AS SELECT state, COUNT(*) n, SUM(score IS NOT NULL) rated FROM charity GROUP BY state;
CREATE TABLE cause_counts AS SELECT substr(COALESCE(NULLIF(ntee,''),'Z'),1,1) letter, COUNT(*) n FROM charity GROUP BY 1;
CREATE INDEX ix_city ON city_counts(state);
CREATE INDEX ix_release ON charity(release_rank);
CREATE INDEX ix_name ON charity(name);
"""); con.commit()
cur.execute("CREATE INDEX IF NOT EXISTS ix_cc_city ON city_counts(city, state)")   # city search on /charities-near-me/
cur.execute("CREATE INDEX ix_state ON charity(state, city)"); cur.execute("CREATE INDEX ix_ntee ON charity(ntee)"); con.commit()
# Fast page queries on D1 (Dec 24 2026 audit: pages that scanned the whole table timed out under parallel crawling).
for ix in IDX_SQL: cur.execute(ix)
con.commit()

# Accuracy check (every build): Part IX columns must add up to the Part IX total, and the Part IX total must match the
# Part I total expenses, within $1 or 0.5%. Mismatches are counted and listed (first 50) in stats.json.
chk = {"checked": 0, "sum_mismatch": 0, "total_mismatch": 0, "examples": []}
for ein, f in latest.items():
    if ein not in orgs or f.get("src") != "xml" or f.get("form") != "990" or f.get("func_total") is None or f.get("program_exp") is None: continue
    chk["checked"] += 1
    parts = (f.get("program_exp") or 0) + (f.get("mgmt_exp") or 0) + (f.get("fundraising_exp") or 0); tot = f["func_total"]
    tol = max(1.0, abs(tot) * 0.005)
    if abs(parts - tot) > tol:
        chk["sum_mismatch"] += 1
        if len(chk["examples"]) < 50: chk["examples"].append([ein, "parts", parts, tot])
    if f.get("expenses") is not None and abs(f["expenses"] - tot) > tol:
        chk["total_mismatch"] += 1
        if len(chk["examples"]) < 50: chk["examples"].append([ein, "total", f["expenses"], tot])
stats["accuracy_check"] = chk
stats.update({"comp_peer_groups": len(comp_med), "depth": depth_ct, "bands": bands, "by_state": by_state, "indexable": idx_ct[1], "noindex": idx_ct[0],
              "peer_groups": len(peer_med)})
json.dump(stats, open("out/stats.json", "w"), indent=1, default=lambda x: dict(x))
top = cur.execute("SELECT * FROM charity WHERE depth='Full' ORDER BY revenue DESC LIMIT 200").fetchall()
cols = [d[0] for d in cur.description]
json.dump([dict(zip(cols, r)) for r in top], open("out/top_sample.json", "w"), indent=1)
print(json.dumps({k: stats[k] for k in ("bmf_501c3", "pub78", "revocations", "soi_orgs", "postcards", "depth", "bands", "indexable")}, default=dict))

# Website list for the website-check lanes: every charity with a website on its return or postcard
with gzip.open("out/websites.csv.gz", "wt", encoding="utf-8", newline="") as fh:
    wr = csv.writer(fh)
    for ein, wsite in cur.execute("SELECT ein, website FROM charity WHERE website IS NOT NULL AND website<>''"): wr.writerow([ein, wsite])

# QA sample (small, for local page checks): the 3,000 largest charities plus every charity in Colorado, with count tables.
qa = "out/qa_sample.db"
if os.path.exists(qa): os.remove(qa)
cur.execute(f"ATTACH DATABASE '{qa}' AS qa")
cur.execute("CREATE TABLE qa.charity AS SELECT * FROM charity WHERE ein IN (SELECT ein FROM charity ORDER BY revenue DESC LIMIT 3000) OR state='CO'")
for t in ("city_counts", "state_counts", "cause_counts"): cur.execute(f"CREATE TABLE qa.{t} AS SELECT * FROM {t}")
con.commit(); cur.execute("DETACH DATABASE qa"); print("qa sample", os.path.getsize(qa))
