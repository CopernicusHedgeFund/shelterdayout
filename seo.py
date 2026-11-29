"""SEO extras shared by both sites: share images, website badges, the national report and the monthly
"new programs" pages. Called from build.py and build_adopt.py."""
import csv
import io
import json
import shutil
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "data" / "program_history.json"


# ---------- share images ----------
def og_title(title, brand):
    t = title.rsplit(" | ", 1)[0] if title.endswith(brand) else title
    return t.strip()


def write_og(dist, ogmap, brand, domain, accent):
    (dist / "assets").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "src" / "og" / "DejaVuSans-Bold.ttf", dist / "assets" / "og-bold.ttf")
    shutil.copy(ROOT / "src" / "og" / "DejaVuSans.ttf", dist / "assets" / "og-regular.ttf")
    (dist / "assets" / "og.json").write_text(json.dumps(ogmap, separators=(",", ":"), sort_keys=True))
    php = (ROOT / "src" / "og" / "og.php").read_text()
    php = php.replace("'__BRAND__'", json.dumps(brand)).replace("'__DOMAIN__'", json.dumps(domain)).replace("'__ACCENT__'", json.dumps(accent))
    (dist / "og.php").write_text(php)
    (dist / "BingSiteAuth.xml").write_text(BING_AUTH)


# ---------- website badge ----------
def badge_svg(line1, line2, accent):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="240" height="64" viewBox="0 0 240 64" role="img" aria-label="{line1} {line2}">
<rect width="240" height="64" rx="14" fill="{accent}"/>
<g fill="#ffd166"><ellipse cx="34" cy="38" rx="11" ry="9.5"/><ellipse cx="22" cy="25" rx="4.2" ry="5.4"/><ellipse cx="30" cy="20" rx="4.2" ry="5.4"/><ellipse cx="39" cy="20" rx="4.2" ry="5.4"/><ellipse cx="47" cy="25" rx="4.2" ry="5.4"/></g>
<text x="62" y="27" font-family="Verdana,Arial,Helvetica,sans-serif" font-size="12" fill="#fff">{line1}</text>
<text x="62" y="47" font-family="Verdana,Arial,Helvetica,sans-serif" font-size="19" font-weight="bold" fill="#fff">{line2}</text>
</svg>
"""


def build_badge_page(m, path, crumbs, listing_prefix, line1, line2, accent, h1, intro):
    """m = the site module (needs SITE, BRAND, DIST, page, write, esc, crumbs_ld or similar)."""
    (m.DIST / "assets").mkdir(parents=True, exist_ok=True)
    (m.DIST / "assets" / "badge.svg").write_text(badge_svg(line1, line2, accent))
    site = m.SITE
    js = """<script>(function(){var q=new URLSearchParams(location.search).get('listing')||'';q=/^[a-z0-9-]{2,120}$/.test(q)?q:'';
var u='SITE'+(q?'PREFIX'+q+'/':'/');var code='<a href="'+u+'"><img src="SITE/assets/badge.svg" alt="ALT" width="240" height="64"></a>';
var t=document.getElementById('bcode');t.value=code;document.getElementById('blink').href=u;var ul=document.getElementById('ulink');if(ul)ul.textContent=u;
document.getElementById('bcopy').addEventListener('click',function(){t.select();try{navigator.clipboard.writeText(t.value)}catch(e){document.execCommand('copy')}this.textContent='Copied';});
if(!q)document.getElementById('bnote').style.display='';})();</script>""".replace("SITE", site).replace("PREFIX", listing_prefix).replace("ALT", f"{line1} {line2}")
    png = "https://shelterdayout.com/assets/email/" + ("badge_adopt.png" if "Adoption" in line2 else "badge.png")
    body = f"""<div class="crumbs">{crumbs}</div>
<h1>{m.esc(h1)}</h1>
<p class="lede">{intro}</p>
<p><a id="blink" href="{site}/"><img src="/assets/badge.svg" alt="{line1} {line2}" width="240" height="64"></a></p>
<h2>Copy this code</h2>
<p>Paste it anywhere on your website: your adoption page, footer or volunteer page. It links straight to your listing.</p>
<p id="bnote" class="animal" style="display:none">Tip: open this page from your listing (the badge link at the bottom) and the code will link to your own listing instead of our home page.</p>
<textarea id="bcode" rows="4" style="width:100%;font-family:monospace;font-size:14px" readonly></textarea>
<p><button id="bcopy" class="btn" type="button">Copy code</button></p>
<h2>How to add it to your website (about 2 minutes)</h2>
<ol>
<li><b>Click "Copy code"</b> above.</li>
<li><b>Open your website editor</b> and go to the page where you want the badge (your adoption page, volunteer page or footer are great spots).</li>
<li><b>Add an HTML or embed block and paste the code:</b>
<ul>
<li><b>WordPress:</b> add a "Custom HTML" block (or a "Custom HTML" widget for the footer), paste, then Update.</li>
<li><b>Wix:</b> Add &rarr; Embed Code &rarr; Embed HTML, paste, then Publish.</li>
<li><b>Squarespace:</b> add a "Code" block, paste, then Save.</li>
<li><b>GoDaddy Website Builder:</b> Add Section &rarr; HTML, paste, then Publish.</li>
<li><b>Weebly / Square Online:</b> drag in an "Embed Code" element, paste, then Publish.</li>
<li><b>Shelterluv, Petstablished or a city/county site:</b> send this page to whoever manages your website; it's a two-minute job for them.</li>
</ul></li>
<li><b>Prefer an image?</b> <a href="BADGEPNG" download>Download the badge image</a>, add it like any picture, and link it to your listing: <span id="ulink" style="word-break:break-all"></span></li>
</ol>
<p>Stuck? Just reply to our email or write to <a href="mailto:CONTACT">CONTACT</a> and tell us which website platform you use. We'll walk you through it.</p>
<h2>Questions</h2>
<p>The badge is free and optional, and there's nothing to sign up for. Need a different size, or want to update your listing? Email <a href="mailto:{m.CONTACT}">{m.CONTACT}</a>.</p>
{js}""".replace("BADGEPNG", png).replace("CONTACT", m.CONTACT)
    m.write(path, m.page(f"Free Website Badge for Shelters | {m.BRAND}", f"A free {m.BRAND} badge for your shelter's website that links to your listing. Copy and paste the code.", body, path))


# ---------- program history + monthly new-programs pages (ShelterDayOut) ----------
def program_history(progs):
    try:
        h = json.loads(HISTORY.read_text()) if HISTORY.exists() else {}
    except Exception:
        h = {}
    month = date.today().strftime("%Y-%m")
    new = {r["slug"]: month for r in progs if r["slug"] not in h}
    if new:
        h.update(new)
        HISTORY.write_text(json.dumps(dict(sorted(h.items())), indent=0) + "\n")
    return h


def month_name(m):
    return datetime.strptime(m, "%Y-%m").strftime("%B %Y")


def build_new_programs(m, progs):
    h = program_history(progs)
    by = {}
    for r in progs:
        by.setdefault(h.get(r["slug"], date.today().strftime("%Y-%m")), []).append(r)
    months = sorted(by, reverse=True)
    first = min(h.values()) if h else date.today().strftime("%Y-%m")

    def items(rs):
        rs = sorted(rs, key=lambda r: (r["state_name"], r["city"], r["org"]))
        out, cur = "", None
        for r in rs:
            if r["state_name"] != cur:
                out += ("</ul>" if cur else "") + f'<h3>{m.esc(r["state_name"])}</h3><ul class="evlist">'
                cur = r["state_name"]
            out += (f'<li><a href="/listings/{r["slug"]}/">{m.esc(r["program"] or "Day-out program")}</a> at {m.esc(r["org"])} '
                    f'({m.esc(r["city"])}, {r["state"]}){(" · " + m.esc(r["offers"])) if r.get("offers") else ""}</li>')
        return out + ("</ul>" if cur else "")

    def note(mo):
        return (f'<p class="animal">{month_name(first)} is when we started keeping this list, so it includes every program in the directory at that time.</p>'
                if mo == first else "")

    arch = "".join(f'<li><a href="/new-programs/{mo}/">{month_name(mo)}</a>: {len(by[mo]):,} program{"s" if len(by[mo]) != 1 else ""}</li>' for mo in months)
    for mo in months:
        n = len(by[mo])
        p = f"/new-programs/{mo}/"
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/new-programs/">New programs</a> / {month_name(mo)}</div>
<h1>New shelter dog day-out programs: {month_name(mo)}</h1>
<p class="lede">{n:,} shelter day-out, field trip, sleepover and hiking program{"s" if n != 1 else ""} added to {m.BRAND} in {month_name(mo)}, by state. Each one comes from the shelter's own website.</p>
{note(mo)}
{items(by[mo])}
<p>See <a href="/new-programs/">all months</a> or the <a href="/report/">national report</a>.</p>"""
        m.write(p, m.page(f"New Shelter Dog Day-Out Programs, {month_name(mo)}: {n:,} Added | {m.BRAND}",
            f"{n:,} new shelter dog day-out, field trip and sleepover programs added in {month_name(mo)}, listed by state.",
            body, p, m.crumbs_ld([("Home", "/"), ("New programs", "/new-programs/"), (month_name(mo), p)])))
    latest = months[0] if months else None
    body = f"""<div class="crumbs"><a href="/">Home</a> / New programs</div>
<h1>New shelter dog day-out programs</h1>
<p class="lede">Every month we check shelters' own websites for new dog day-out, field trip, sleepover and hiking programs. Here's what we've added, newest first.</p>
<h2>By month</h2><ul>{arch}</ul>
{f"<h2>Added in {month_name(latest)}</h2>{note(latest)}{items(by[latest])}" if latest else ""}
<p>Run a program we're missing? <a href="/suggest/">Tell us</a> and we'll add it.</p>"""
    m.write("/new-programs/", m.page(f"New Shelter Dog Day-Out Programs by Month | {m.BRAND}",
        "New shelter dog day-out, field trip, sleepover and hiking programs added each month, from shelters' own websites.",
        body, "/new-programs/", m.crumbs_ld([("Home", "/"), ("New programs", "/new-programs/")])))
    return months


# ---------- national report (ShelterDayOut) ----------
TYPE_NAMES = [("day", "Day trips and outings"), ("sleep", "Sleepovers and short-term fosters"), ("hike", "Hikes, walks and runs"), ("visit", "Visits, lounges and cafés")]


def pct(a, b):
    return f"{a / b * 100:.2f}%" if b else "0.00%"


def build_report(m, rows):
    NOPROG = m.NOPROG
    progs = [r for r in rows if r["status"] != NOPROG]
    month = month_name(date.today().strftime("%Y-%m"))
    st = {}
    for r in rows:
        s = st.setdefault(r["state"], {"shelters": 0, "programs": 0, "open": 0, "vol": 0})
        s["shelters"] += 1
        if r["status"] != NOPROG:
            s["programs"] += 1
            s["open"] += r["status"] == "Open to public"
            s["vol"] += r["status"] == "Volunteers only"
    status = {}
    for r in progs:
        status[r["status"]] = status.get(r["status"], 0) + 1
    types = {k: sum(1 for r in progs if k in (r.get("types") or [])) for k, _ in TYPE_NAMES}
    cats = sum(1 for r in progs if "cat" in (r.get("animals") or "").lower())
    n_states = sum(1 for s in st.values() if s["programs"])
    # CSV
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["state", "state_name", "shelters_listed", "day_out_programs", "open_to_public", "volunteers_only", "share_with_program"])
    for k in sorted(st, key=lambda k: m.STATES[k]):
        s = st[k]
        w.writerow([k, m.STATES[k] + tracer("RPT", "/report/" + k), s["shelters"], s["programs"], s["open"], s["vol"], pct(s["programs"], s["shelters"])])
    (m.DIST / "report").mkdir(parents=True, exist_ok=True)
    (m.DIST / "report" / "programs-by-state.csv").write_text(buf.getvalue())
    trs = "".join(f'<tr><td><a href="/states/{m.slugify(m.STATES[k])}/">{m.STATES[k]}</a></td><td>{s["shelters"]:,}</td><td>{s["programs"]:,}</td><td>{s["open"]:,}</td><td>{pct(s["programs"], s["shelters"])}</td></tr>'
                  for k, s in sorted(st.items(), key=lambda kv: (-kv[1]["programs"], m.STATES[kv[0]])))
    stat_li = "".join(f"<li><b>{status[k]:,}</b> {k.lower()}</li>" for k in ["Open to public", "Volunteers only", "Needs check", "Paused"] if status.get(k))
    type_li = "".join(f"<li><b>{types[k]:,}</b> {nm.lower()} ({pct(types[k], len(progs))} of programs)</li>" for k, nm in TYPE_NAMES)
    ld = json.dumps({"@context": "https://schema.org", "@type": "Dataset",
                     "name": "Shelter dog day-out programs in the United States",
                     "description": f"Counts of animal shelters and shelter dog day-out, field trip, sleepover and hiking programs by U.S. state, from {m.BRAND}'s directory, {month}.",
                     "url": m.SITE + "/report/", "dateModified": date.today().isoformat(), "isAccessibleForFree": True,
                     "license": m.SITE + "/terms/#no-scraping",
                     "creator": {"@type": "Organization", "name": m.BRAND, "url": m.SITE + "/", "parentOrganization": {"@type": "NGO", "name": "Charity Good", "url": "https://charitygood.org"}},
                     "spatialCoverage": "United States", "variableMeasured": ["shelters listed", "day-out programs", "open to public", "volunteers only"],
                     "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": m.SITE + "/report/programs-by-state.csv"}]})
    body = f"""<div class="crumbs"><a href="/">Home</a> / Report</div>
<h1>Shelter dog day-out programs in the U.S.: {month} report</h1>
<p class="lede">How many animal shelters let the public take a dog out for the day, a hike or a sleepover? Here are the exact counts from our national directory, refreshed every month.</p>
<h2>Key numbers</h2>
<ul>
<li><b>{len(rows):,}</b> animal shelters, humane societies and SPCAs listed</li>
<li><b>{len(progs):,}</b> day-out, field trip, sleepover or hiking programs found ({pct(len(progs), len(rows))} of shelters listed)</li>
<li>Programs found in <b>{n_states}</b> of {len(m.STATES)} jurisdictions (the 50 states plus D.C.)</li>
<li><b>{cats:,}</b> programs that include cats</li>
</ul>
<h2>Programs by status</h2><ul>{stat_li}</ul>
<p class="animal">"Needs check" means we found a program but couldn't confirm it's still running on the shelter's website this month.</p>
<h2>Programs by type</h2><ul>{type_li}</ul>
<p class="animal">Many programs offer more than one kind of outing, so these add up to more than the total.</p>
<h2>By state</h2>
<div style="overflow-x:auto"><table class="facts-table" style="width:100%;border-collapse:collapse">
<thead><tr><th align="left">State</th><th align="left">Shelters listed</th><th align="left">Programs</th><th align="left">Open to public</th><th align="left">Share with a program</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<p><a class="btn alt" href="/report/programs-by-state.csv">Download the state totals (CSV)</a></p>
<h2>How we count</h2>
<p>We build the directory from shelters' own websites and public government pages, and re-check listings every month. A shelter counts as having a program when its own site describes a day-out, field trip, sleepover, hiking or similar outing program. Shelters we haven't found a program for are still listed, and visitors can ask them to start one. New this month? See <a href="/new-programs/">new programs</a>.</p>
<h2>Using this data</h2>
<p>You're welcome to quote these figures in articles and research. Please credit "{m.BRAND} (Charity Good)" with a link to this page. The CSV is provided for citing these state totals; copying or republishing the directory itself isn't allowed (see our <a href="/terms/#no-scraping">Terms</a>). Press questions: <a href="mailto:{m.CONTACT}">{m.CONTACT}</a>.</p>"""
    m.write("/report/", m.page(f"Shelter Dog Day-Out Programs in the U.S.: {month} Report | {m.BRAND}",
        f"{len(progs):,} shelter dog day-out, field trip and sleepover programs across {len(rows):,} U.S. animal shelters: exact counts by state and type, updated monthly.",
        body, "/report/", f'<script type="application/ld+json">{ld}</script>' + m.crumbs_ld([("Home", "/"), ("Report", "/report/")])))


BING_AUTH = '<?xml version="1.0"?>\n<users>\n\t<user>112FE28D876C615348E72ECA77A3A442</user>\n</users>\n'


def build_guides_hub(m, guides, more, h1, intro):
    def cards(items):
        return "".join(f'<div class="card"><h3><a href="{u}"{" rel=\"noopener\"" if u.startswith("http") else ""}>{m.esc(t)}</a></h3>{m.esc(d)}</div>' for u, t, d in items)
    ld = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": h1,
                     "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": m.SITE + u, "name": t} for i, (u, t, _) in enumerate(guides)]})
    body = f"""<div class="crumbs"><a href="/">Home</a> / Guides</div>
<h1>{m.esc(h1)}</h1>
<p class="lede">{m.esc(intro)}</p>
<div class="grid3">{cards(guides)}</div>
<h2>More from {m.BRAND}</h2>
<div class="grid3">{cards(more)}</div>"""
    m.write("/guides/", m.page(f"{h1} | {m.BRAND}", intro, body, "/guides/",
        f'<script type="application/ld+json">{ld}</script>' + m.crumbs_ld([("Home", "/"), ("Guides", "/guides/")])))


# Tracer: an invisible mark (zero-width characters) in the first paragraph of each page.
# It survives copy-paste and most scrapers, and identifies the site and page it came from.
# Decode a suspected copy with: python3 tools/find_tracer.py <file-or-url-text>
_ZW = "\u200b\u200c\u200d\u2062"  # 2 bits per invisible character
def tracer_id(site, path):
    import hashlib as _h
    return _h.sha1((site + path).encode()).hexdigest()[:8]
def tracer(site, path):
    n = int(tracer_id(site, path), 16)
    return "\u2060" + "".join(_ZW[(n >> s) & 3] for s in range(30, -1, -2)) + "\u2060"

def add_tracer(html, site, path):
    i = html.find("</h1>")
    if i < 0:
        return html
    j = html.find("<p", i)
    if j < 0:
        return html
    k = html.find(">", j)
    return html[:k + 1] + tracer(site, path) + html[k + 1:]

def fit_title(title, brand):
    """Keep titles inside what Google shows (~60 characters): drop the brand suffix when it would push past that."""
    suf = " | " + brand
    if len(title) > 60 and title.endswith(suf):
        title = title[: -len(suf)]
    return title


def fit_desc(desc, n=158):
    if len(desc) <= n:
        return desc
    cut = desc[:n].rsplit(" ", 1)[0].rstrip(",;:-")
    return cut + "…"


# ---------- daily social posts (read by api/feed.php, which dlvr.it turns into Facebook/Instagram posts) ----------
# assets/social.json holds: a weekly schedule of post types, the spotlights (programs or events) with hand-varied
# captions, the evergreen content (tips, facts, quotes from data/social_content.json) and the photo list. feed.php
# picks one post per day; its picture is a plain free Pexels photo (no text on it), copied to assets/social/.
def _short(t, n=170):
    t = " ".join((t or "").split())
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(". ", 1)[0]
    return (cut if len(cut) > 60 else t[:n].rsplit(" ", 1)[0]) + "."


def write_social(dist, rows, site, listing_prefix, kind):
    import hashlib
    from datetime import date as _d
    today = _d.today().isoformat()
    root = Path(__file__).resolve().parent
    content = json.loads((root / "data" / "social_content.json").read_text())
    photos = sorted(p.name for p in (root / "src" / "social").glob("*.jpg"))
    (dist / "assets" / "social").mkdir(parents=True, exist_ok=True)
    for name in photos:
        shutil.copy(root / "src" / "social" / name, dist / "assets" / "social" / name)
    h = lambda s: int(hashlib.md5(s.encode()).hexdigest(), 16)
    hp = root / "data" / "social_handles.json"
    handles = json.loads(hp.read_text()) if hp.exists() else {}
    def tag_org(r):
        # tag the shelter on Instagram when its own website links to its account (tools/social_handles.py)
        k = f"{(r.get('org') or '').strip().lower()}|{(r.get('city') or '').strip().lower()}|{(r.get('state') or '').strip().upper()}"
        ig = (handles.get(k) or {}).get("ig")
        return f" 📍 @{ig}" if ig else ""
    tag = lambda c: "#" + "".join(ch for ch in c.title() if ch.isalnum())
    spots = []
    if kind == "dayout":
        T = [
            "Ever wanted to borrow a shelter pet for the day? 🐾 {org} in {city}, {st} lets you do exactly that with \"{program}\". 🐾",
            "Weekend plans: sorted ☀️🐕 {org} ({city}, {st}) has a program called \"{program}\". You get a buddy, they get a break from the kennel 💛",
            "Big shoutout to {org} in {city}, {st} 🙌 Their \"{program}\" program ({offers}) gets shelter pets out and seen. 🐾",
            "Not ready to adopt? No problem 😊 {org} in {city}, {st} runs \"{program}\". Zero commitment, maximum tail wags 🐶",
            "{city} friends 👋 Did you know {org} lets you take a shelter pet out through \"{program}\"? Who's in? 🐕‍🦺",
        ]
        for r in rows:
            if r.get("status") != "Open to public" or not r.get("program"):
                continue
            animals = (r.get("animals") or "").lower()
            k = "cat" if ("cat" in animals and "dog" not in animals) or "cat" in (r.get("program") or "").lower() else "dog"
            t = T[h(r["slug"]) % len(T)].format(org=r["org"], city=r["city"], st=r["state"], program=r["program"],
                                               offers=(r.get("offers") or "day trips").lower(), notes=_short(r.get("notes")))
            spots.append({"id": "p-" + r["slug"], "label": "DAY OUT SPOTLIGHT", "headline": f"{r['org']}", "sub": f"{r['city']}, {r['state']} \u00b7 {r['program']}",
                          "text": t + tag_org(r) + " How to sign up 👉 shelterdayout.com", "kind": k,
                          "link": f"{site}{listing_prefix}{r['slug']}/", "tags": f"{tag(r['city'])} #ShelterDogs #AdoptDontShop"})
        schedule = ["spot", "funny", "outing_tips", "spot", "health_tips", "fun_facts", "spot", "quotes", "funny", "spot", "outing_tips", "spot", "adoption_tips", "funny"]
    else:
        T = [
            "Mark your calendar 📅 {title} at {org} in {city}, {st} on {nice}! Go meet some adoptable pets and maybe go home with a new best friend 🐶🐱",
            "{nice} in {city}, {st}: {title} at {org} 🐾 If you've been thinking about adopting, consider this your sign ❤️",
            "Adoption event alert for {city}, {st}! 🚨🐶 {org} is hosting {title} on {nice}. Tag someone who's been wanting a pet 👇",
            "{city} peeps 👋 {org} has {title} coming up {nice}. Lots of sweet faces looking for a couch to call home 🛋️🐾",
        ]
        for r in rows:
            for e in r.get("events", []):
                d = e.get("date") or ""
                if d < today:
                    continue
                nice = _d.fromisoformat(d).strftime("%A, %B %-d")
                title = (e.get("title") or "an adoption event").strip()
                t = T[h(r["slug"] + d) % len(T)].format(title=title, org=r["org"], city=r["city"], st=r["state"], nice=nice)
                spots.append({"id": f"e-{r['slug']}-{d}", "date": d, "label": "ADOPTION EVENT", "headline": title[:70],
                              "sub": f"{r['org']} \u00b7 {r['city']}, {r['state']} \u00b7 {_d.fromisoformat(d).strftime('%b %-d')}",
                              "text": t + tag_org(r) + " Details 👉 shelteradoption.com", "kind": "any",
                              "link": f"{site}{listing_prefix}{r['slug']}/", "tags": f"{tag(r['city'])} #AdoptDontShop #ShelterPets"})
        spots.sort(key=lambda x: x["date"])
        spots = spots[:600]
        schedule = ["spot", "funny", "adoption_tips", "spot", "health_tips", "quotes", "spot", "fun_facts", "funny", "spot", "adoption_tips", "spot", "health_tips", "funny"]
    labels = {"outing_tips": "DAY OUT TIP", "adoption_tips": "ADOPTION TIP", "health_tips": "HEALTHY PET TIP", "fun_facts": "DID YOU KNOW?", "quotes": ""}
    evergreen = {}
    for cat, items in content.items():
        if cat.startswith("_"):
            continue
        evergreen[cat] = [dict(it, text=it["text"] + ((" " + it["mention"]) if it.get("mention") else ""), id=f"{cat}-{n}", label=labels.get(cat, ""), link=f"{site}/",
                               tags={"funny": "#DogsOfInstagram #CatsOfInstagram #FunnyPets", "quotes": "#AdoptDontShop #ShelterLove"}.get(cat, "#AdoptDontShop #RescuePets #PetTips")) for n, it in enumerate(items)]
    out = {"schedule": schedule, "spots": spots, "evergreen": evergreen, "photos": photos, "brand": site.replace("https://", "")}
    (dist / "assets" / "social.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
