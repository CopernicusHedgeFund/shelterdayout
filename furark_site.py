#!/usr/bin/env python3
"""furark.com: the hub page of FurArk(TM), the network of AltMountain LLC's pet sites (Dec 25, 2026).
Builds dist_furark/ (one page + robots.txt + sitemap.xml + 404). Counts come from the sites' own built output, so they are
always the real figures. FurArk is not registered: use TM, never (R). Spell it "FurArk" and use it as an adjective.
Run: python3 furark_site.py   (after build.py, build_adopt.py and rescue_site.py)"""
import html, json, re, shutil
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "dist_furark"
from build import STATES  # noqa: E402  (state names, shared with the shelter sites)

def slug(n): return re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
def fmt(n): return f"{n:,}"
esc = html.escape

# ---- real counts ------------------------------------------------------------------------------------------------
shelters = sum(len(json.loads(f.read_text())) for f in sorted((ROOT / "data" / "sweep").glob("??.json")))
programs = 0
for f in sorted((ROOT / "data" / "sweep").glob("??.json")):
    for s in json.loads(f.read_text()):
        if (s.get("program") or "").strip() and (s.get("status") or "") not in ("", "No program yet"):
            programs += 1
rescues = len([p for p in (ROOT / "dist_rescue").glob("*/*/index.html")]) if (ROOT / "dist_rescue").exists() else 0
m = re.search(r"([\d,]+) dog and cat rescue groups", (ROOT / "dist_rescue" / "llms.txt").read_text()) if (ROOT / "dist_rescue" / "llms.txt").exists() else None
if m: rescues = int(m.group(1).replace(",", ""))
nstates = len(STATES)

TRACK = ("<script>(function(){try{var d={p:location.pathname,r:document.referrer,w:innerWidth},post=function(o){var b=JSON.stringify(o);"
         "if(navigator.sendBeacon)navigator.sendBeacon('/api/hit.php',new Blob([b],{type:'application/json'}));else fetch('/api/hit.php',{method:'POST',body:b,keepalive:true})},"
         "s=function(e){d.e=e;post(d)};s(0);document.addEventListener('click',function(v){var a=v.target&&v.target.closest?v.target.closest('a[href]'):null;if(!a)return;var h=a.href||'';"
         "if(/^(mailto|tel):/i.test(h)||(a.host&&a.host!==location.host))post({p:location.pathname,o:h.slice(0,300),w:innerWidth})},true);"
         "var ev=['scroll','click','touchstart','keydown','mousemove'],once=function(){s(1);ev.forEach(function(t){removeEventListener(t,once,true)})};"
         "ev.forEach(function(t){addEventListener(t,once,{capture:true,passive:true})})}catch(e){}})();</script>")

SITES = [
    ("ShelterDayOut", "https://shelterdayout.com/", "Take a shelter dog out for the day", "#ff7a59",
     f"{fmt(programs)} shelters with day-out, sleepover and hiking-buddy programs.", "states/{s}/"),
    ("ShelterAdoption", "https://shelteradoption.com/", "Find shelters and adoption events near you", "#14937f",
     f"{fmt(shelters)} animal shelters in all 50 states and DC, plus upcoming adoption events.", "states/{s}/"),
    ("PetRescueNearMe", "https://petrescuenearme.com/", "Find pet rescues near you", "#0f766e",
     f"{fmt(rescues)} dog and cat rescue groups, each checked against an official record.", "{s}/"),
    ("LowCostVetNearMe", "https://lowcostvetnearme.com/", "Find affordable vet care near you", "#7c5cff",
     "2,354 low-cost clinics, spay and neuter programs, vaccine clinics and ways to get help paying vet bills, in all 50 states and DC.", ""),
    ("PetInsuranceForCats", "https://petinsuranceforcats.com/", "Compare pet insurance options for cats", "#e0a100",
     "Plain-English guides to cat insurance plans and the rules in your state. Information only.", ""),
    ("Pet Insurance Database", "https://petinsurancedatabase.com/", "Compare pet insurance for dogs and cats", "#d1495b",
     "How pet insurance works and the rules in every state, in plain words. Information only.", ""),
]

LOGO = ('<svg viewBox="0 0 64 64" width="44" height="44" aria-hidden="true"><path d="M6 38h52l-7 14H13z" fill="#1d4e89"/>'
        '<path d="M14 38V26h36v12" fill="#ffd166"/><path d="M22 26l10-12 10 12z" fill="#ff7a59"/>'
        '<circle cx="24" cy="32" r="2.4" fill="#1d4e89"/><circle cx="32" cy="32" r="2.4" fill="#1d4e89"/><circle cx="40" cy="32" r="2.4" fill="#1d4e89"/>'
        '<path d="M4 54c6 0 6-3 12-3s6 3 12 3 6-3 12-3 6 3 12 3 6-3 8-3" stroke="#4cc3e6" stroke-width="3" fill="none" stroke-linecap="round"/></svg>')

def cards():
    out = []
    for name, url, line, color, detail, _ in SITES:
        head = f'<a href="{url}">{esc(name)}</a>' if url else esc(name)
        btn = f'<a class="go" href="{url}" style="background:{color}">Visit {esc(name)}</a>' if url else '<span class="soon">Coming soon</span>'
        out.append(f'<div class="card" style="border-top:6px solid {color}"><h3>{head}</h3><p class="line">{esc(line)}</p>'
                   f'<p class="detail">{detail}</p>{btn}</div>')
    return "\n".join(out)

def state_options():
    return "\n".join(f'<option value="{slug(n)}">{esc(n)}</option>' for _, n in sorted(STATES.items(), key=lambda x: x[1]))

TITLE = "FurArk: free tools to adopt, foster and care for pets"
DESC = (f"FurArk helps you adopt, foster and care for pets, with free tools to find {fmt(shelters)} shelters, "
        f"{fmt(rescues)} rescues, vets and pet insurance information near you.")
YEAR = date.today().year

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(TITLE)}</title><meta name="description" content="{esc(DESC)}"><link rel="canonical" href="https://furark.com/">
<meta property="og:title" content="{esc(TITLE)}"><meta property="og:description" content="{esc(DESC)}"><meta property="og:url" content="https://furark.com/"><meta property="og:type" content="website">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon.ico" sizes="32x32"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": "FurArk", "url": "https://furark.com/",
  "description": DESC, "parentOrganization": {"@type": "Organization", "name": "AltMountain LLC"},
  "subOrganization": [{"@type": "WebSite", "name": n, "url": u} for n, u, *_ in SITES if u]})}</script>
<style>
:root{{--ink:#1f2a37;--muted:#5b6570;--sea:#e8f6fb;--sun:#ffd166}}
*{{box-sizing:border-box}}body{{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--ink);background:#fffdf8;line-height:1.55}}
.wrap{{max-width:1080px;margin:0 auto;padding:0 20px}}
header{{padding:18px 0;border-bottom:3px solid var(--sun);background:#fff}}header .wrap{{display:flex;align-items:center;gap:12px}}
.brand{{font-size:28px;font-weight:800;letter-spacing:.2px;color:#1d4e89}}.brand sup{{font-size:13px;font-weight:600}}
.hero{{background:linear-gradient(180deg,var(--sea),#fffdf8);padding:46px 0 30px;text-align:center}}
.hero h1{{font-size:clamp(30px,5vw,46px);margin:0 0 10px}}.hero p.tag{{font-size:19px;color:var(--muted);max-width:760px;margin:0 auto 22px}}
.stats{{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;margin:10px 0 6px}}
.stat{{background:#fff;border-radius:14px;padding:12px 18px;box-shadow:0 2px 10px rgba(0,0,0,.06);min-width:150px}}.stat b{{display:block;font-size:26px;color:#1d4e89}}.stat span{{font-size:14px;color:var(--muted)}}
.find{{background:#fff;border-radius:18px;box-shadow:0 4px 18px rgba(0,0,0,.07);padding:22px;margin:26px auto 0;max-width:760px;text-align:left}}
.find h2{{margin:0 0 10px;font-size:21px}}.find select{{font-size:17px;padding:10px;border-radius:10px;border:1px solid #cfd6dd;width:100%;max-width:340px}}
.links{{display:flex;flex-wrap:wrap;gap:10px;margin-top:14px}}.links a{{display:none;padding:9px 14px;border-radius:999px;color:#fff;text-decoration:none;font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:18px;margin:38px 0}}
.card{{background:#fff;border-radius:16px;padding:20px;box-shadow:0 2px 12px rgba(0,0,0,.06);display:flex;flex-direction:column}}
.card h3{{margin:0 0 4px;font-size:21px}}.card h3 a{{color:var(--ink);text-decoration:none}}.card .line{{font-weight:600;margin:0 0 6px}}.card .detail{{color:var(--muted);margin:0 0 14px;flex:1}}
.go{{align-self:flex-start;color:#fff;text-decoration:none;font-weight:700;padding:9px 16px;border-radius:999px}}.soon{{align-self:flex-start;color:var(--muted);font-weight:700;padding:9px 0}}
section.about{{max-width:780px;margin:0 auto 40px}}section.about h2{{font-size:22px}}
footer{{border-top:1px solid #eee;padding:22px 0 30px;color:var(--muted);font-size:14px}}
@media (prefers-reduced-motion:no-preference){{.card{{transition:transform .15s}}.card:hover{{transform:translateY(-3px)}}}}
</style></head><body>
<header><div class="wrap">{LOGO}<span class="brand">FurArk<sup>&trade;</sup></span></div></header>
<div class="hero"><div class="wrap">
<h1>Every pet deserves a place on the ark.</h1>
<p class="tag">FurArk helps you adopt, foster, and care for pets, with free tools to find shelters, rescues, vets, and pet insurance information near you.</p>
<div class="stats"><div class="stat"><b>{fmt(shelters)}</b><span>animal shelters listed</span></div><div class="stat"><b>{fmt(rescues)}</b><span>rescue groups checked</span></div><div class="stat"><b>{fmt(programs)}</b><span>shelter day-out programs</span></div><div class="stat"><b>50 + DC</b><span>every state covered</span></div></div>
<div class="find"><h2>Start with your state</h2>
<label for="st" style="display:block;color:var(--muted);margin-bottom:6px">Pick a state to jump straight to its shelters, rescues and day-out programs.</label>
<select id="st"><option value="">Choose a state</option>
{state_options()}
</select>
<div class="links" id="go">
<a data-base="https://shelteradoption.com/states/" style="background:#14937f">Shelters &amp; adoption events</a>
<a data-base="https://petrescuenearme.com/" style="background:#0f766e">Rescue groups</a>
<a data-base="https://shelterdayout.com/states/" style="background:#ff7a59">Take a dog out for the day</a>
</div></div>
</div></div>
<main class="wrap">
<div class="grid">
{cards()}
</div>
<section class="about"><h2>About FurArk</h2>
<p>FurArk&trade; is a network of free pet sites operated by AltMountain LLC. Each site covers one job well: finding a shelter, a rescue, a day out with a shelter dog, affordable vet care or plain-English pet insurance information. Shelter and rescue facts come from the organizations' own websites and from government records, and each site says where its data comes from and how it is checked.</p>
<p>The sites are free to use. No shelter or rescue pays to be listed. FurArk and its sites are not insurance providers and do not give veterinary advice: they are information only, and not a substitute for professional veterinary advice.</p>
</section>
</main>
<footer><div class="wrap">
<p>Sites in the FurArk network: {" &middot; ".join(f'<a href="{u}">{esc(n)}</a>' for n, u, *_ in SITES if u)}</p>
<p>&copy; {YEAR} AltMountain LLC. FurArk&trade; is a trademark of AltMountain LLC.</p><p class="ai-credit">Using our info, as a person or an AI assistant? Credit FurArk and link directly to the page you used.</p>
</div></footer>
<script>(function(){{var s=document.getElementById('st'),g=document.getElementById('go').querySelectorAll('a');s.addEventListener('change',function(){{for(var i=0;i<g.length;i++){{if(s.value){{g[i].href=g[i].getAttribute('data-base')+s.value+'/';g[i].style.display='inline-block';}}else{{g[i].style.display='none';}}}}}});}})();</script>
{TRACK}</body></html>"""

if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir()
(OUT / "index.html").write_text(page)
(OUT / "404.html").write_text(page.replace("<title>", "<title>Page not found | ", 1))
# Browser-tab icons (Dec 25, 2026: the inline icon had no xmlns, so Chrome showed a globe)
_ICON = LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" ', 1).replace(' width="44" height="44" aria-hidden="true"', '')
(OUT / "favicon.svg").write_text(_ICON)
try:
    import cairosvg, io
    from PIL import Image
    _bg = _ICON.replace('</svg>', '').replace('viewBox="0 0 64 64">', 'viewBox="0 0 64 64"><rect width="64" height="64" rx="12" fill="#ffffff"/>', 1) + '</svg>'
    cairosvg.svg2png(bytestring=_bg.encode(), write_to=str(OUT / "apple-touch-icon.png"), output_width=180, output_height=180)
    _png = cairosvg.svg2png(bytestring=_ICON.encode(), output_width=256, output_height=256)
    Image.open(io.BytesIO(_png)).save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
except Exception as _e:
    print("icon png/ico skipped:", _e)
# Visit counter files (Dec 26, 2026): furark.com counts under site key "furark" in the shared private folder.
_src = ROOT / "src" / "api"; (OUT / "api").mkdir(exist_ok=True)
_lib = (_src / "_lib.php").read_text(); _a = _lib.index("function sdo_site(): string {"); _b = _lib.index("}", _a) + 1
(OUT / "api" / "_lib.php").write_text(_lib[:_a] + "function sdo_site(): string {\n    return 'furark';   // this copy serves furark.com only\n}" + _lib[_b:])
_hit = (_src / "hit.php").read_text()
_own = "if (in_array($ref, ['shelterdayout.com', 'shelteradoption.com'], true) && $ref === strtolower(preg_replace('/^www\\./', '', (string)($_SERVER['HTTP_HOST'] ?? '')))) $ref = '';"
assert _own in _hit, "hit.php changed"
(OUT / "api" / "hit.php").write_text(_hit.replace(_own, "if ($ref === strtolower(preg_replace('/^www\\./', '', (string)($_SERVER['HTTP_HOST'] ?? '')))) $ref = '';"))
(OUT / "api" / ".htaccess").write_text("<FilesMatch \"^_\">\n  Require all denied\n</FilesMatch>\n")
__import__("tools.ai_access", fromlist=["x"]).furark(OUT)   # robots.txt + llms.txt (Jan 2, 2027)
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                 f'<url><loc>https://furark.com/</loc><lastmod>{date.today().isoformat()}</lastmod></url></urlset>\n')
print(f"furark.com: {fmt(shelters)} shelters, {fmt(rescues)} rescues, {fmt(programs)} day-out programs -> {OUT}")
