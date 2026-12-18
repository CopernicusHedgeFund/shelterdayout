#!/usr/bin/env python3
"""ShelterAdoption.com: sister site of ShelterDayOut, built from the same shelter data.
Run on its own or via build.py (which calls main() at the end). Output: dist_adopt/
"""
import hashlib
import json
import re
import shutil
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote
import sys
import seo
import rescues

import build as sdo
from build import esc, slugify, STATES, NOPROG, upcoming, fmt_date, ev_when, coords, contact_html, faq_block

ROOT = Path(__file__).parent
DIST = ROOT / "dist_adopt"
SITE = "https://shelteradoption.com"
SDO = "https://shelterdayout.com"
BRAND = "ShelterAdoption"
# County pages are offered to search engines only once released (data/county_release.json). Dec 1 2026: all 2,162 went
# live at once on Nov 30 and Google demoted the whole site four hours later, so they were pulled back to "noindex,follow"
# (still live and linked, out of the sitemap). Google had shown none of them. Release in small weekly batches, counties
# with the most shelters of their own first, and only while Google's numbers are healthy. Same rule as AltMountain.
try:
    COUNTY_RELEASED = set(json.loads((ROOT / "data" / "county_release.json").read_text())["adopt"]["released"])
except Exception:
    COUNTY_RELEASED = set()
_reg, _resc = rescues.load()
RESCUE_STATES = {r["state"] for r in _resc if rescues.ok(r)}  # states that have a /rescues/<state>/ page
CONTACT = "hello@shelteradoption.com"

CSS = sdo.CSS.replace("--accent:#ff7a59;--accent-d:#e55d3c", "--accent:#2a9d8f;--accent-d:#1f7a6f").replace(
    "--teal:#2a9d8f", "--teal:#1f7a6f").replace("--bg:#fffaf2", "--bg:#f7fbf9") + """
.adopt-hero{background:linear-gradient(135deg,#e6f6f0,#fff7e6);border-radius:24px;padding:34px 28px;margin:6px 0 18px}
.adopt-hero h1 .hl{color:#e76f51}
.grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin:12px 0}
.card{background:#fff;border:2px solid #dcebe5;border-radius:18px;padding:16px}
.card h3{margin:0 0 6px}
.cols{columns:2 300px;padding-left:18px;margin:0 0 8px}.cols li{break-inside:avoid;margin:0 0 4px}
.slist{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}
.slist li{background:#fff;border:2px solid #dcebe5;border-radius:16px;padding:14px}
.slist li b a{color:var(--ink);text-decoration:none}
.slist li .meta{color:var(--muted);font-size:.92rem}
.slist li .tags{margin-top:6px;font-size:.85rem}
.tagp{display:inline-block;background:#e6f6f0;color:#1d6b4f;border-radius:999px;padding:2px 9px;margin:2px 4px 0 0;font-weight:700}
.tago{background:#fff1e6;color:#9a4f12}
#res .hide,.slist li.hide{display:none!important}

.adopt-hero{display:grid;grid-template-columns:1.05fr 1fr;gap:24px;align-items:center}
.adopt-hero img{width:100%;height:auto;display:block}
@media (max-width:760px){.adopt-hero{grid-template-columns:1fr}.adopt-hero img{max-width:440px;margin:0 auto}}
.card .ic{width:64px;height:64px;display:block;margin-bottom:6px}
.card{transition:transform .15s ease, box-shadow .15s ease}
.card:hover{transform:translateY(-3px);box-shadow:0 8px 20px rgba(42,157,143,.15)}
.paws{display:block;width:100%;max-width:600px;height:34px;margin:22px auto 6px}
.head-art{display:grid;grid-template-columns:1fr 260px;gap:18px;align-items:center}
.head-art img{width:100%;height:auto}
@media (max-width:760px){.head-art{grid-template-columns:1fr}.head-art img{max-width:260px}}
.guide-ic{width:72px;height:72px;float:right;margin:0 0 8px 14px}
"""

LOGO = sdo.LOGO.replace("#ff7a59", "#2a9d8f")


def logo_html():
    return f'{LOGO}<span>Shelter<b>Adoption</b></span>'


OG = {}


def page(title, desc, body, path, extra_head="", canonical=True):
    title = seo.fit_title(title, BRAND); desc = seo.fit_desc(desc)
    url = SITE + path
    if canonical:
        OG[path] = seo.og_title(title, BRAND)
    can = f'<link rel="canonical" href="{url}">' if canonical else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{can}
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:image" content="{SITE}/og.php?p={quote(path, safe='/')}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600&family=Nunito:wght@400;600;700;800&display=swap">
<link rel="stylesheet" href="/assets/site.css">
{extra_head}
</head>
<body>
<header class="site"><div class="wrap">
<a class="logo" href="/">{logo_html()}</a>
<nav class="main"><a href="/#find">Find a shelter</a><a href="/events/">Adoption events</a><a href="/guides/">Guides</a><a href="/find-a-vet/">Find a vet</a><a href="/shop/">Shop</a><a href="https://petinsurancedatabase.com/" rel="noopener" target="_blank">Pet insurance</a><a href="{SDO}/" rel="noopener">Dog day outs</a></nav>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer class="site"><div class="wrap">
<div class="logo">{logo_html()}</div>
<p><a href="/guides/">All guides</a><a href="/adopt-a-shelter-pet/">Adopt a shelter pet</a><a href="/dogs-for-adoption/">Dogs for adoption</a><a href="/cats-for-adoption/">Cats for adoption</a><a href="/adoption-centers-near-me/">Adoption centers</a><a href="/help-shelter-animals/">Help shelter animals</a><a href="/how-to-adopt-a-dog/">How to adopt a dog</a><a href="/how-to-adopt-a-cat/">How to adopt a cat</a><a href="/adoption-checklist/">Adoption checklist</a><a href="/adoption-fees/">Adoption fees</a><a href="/fee-waived-adoption-events/">Fee-waived events</a><a href="/cities/">Browse by city</a></p>
<p><a href="/questions-to-ask-before-adopting/">Questions to ask</a><a href="/first-week-with-a-rescue-dog/">First week home</a><a href="/adopting-a-senior-dog/">Senior dogs</a><a href="/fostering-vs-adopting/">Fostering vs adopting</a><a href="/adopting-a-dog-with-kids/">Adopting with kids</a></p>
<p><a href="/puppy-adoption/">Puppy adoption</a><a href="/kitten-adoption/">Kitten adoption</a><a href="/rescue-dogs-near-me/">Rescue dogs</a><a href="/rescue-cats-near-me/">Rescue cats</a>{'<a href="/rescues/">Rescue groups</a>' if RESCUE_STATES else ''}<a href="/humane-society-near-me/">Humane societies</a><a href="/animal-control-near-me/">Animal control</a></p>
<p><a href="/about/">About</a><a href="/shop/">Shop</a><a href="/events/">Adoption events</a><a href="/events/this-weekend/">Events this weekend</a><a href="/counties/">Shelters by county</a><a href="{SDO}/suggest/" rel="noopener">Suggest a shelter</a><a href="/badge/">Website badge</a><a href="/terms/">Terms</a><a href="/privacy/">Privacy</a></p>
<p>Follow us: <a href="https://www.facebook.com/shelteradoption" rel="noopener">Facebook</a><a href="https://www.instagram.com/shelteradoptionhq/" rel="noopener">Instagram</a></p>
<p>{BRAND} is a free directory of animal shelters. We don't place animals or handle adoptions; each shelter runs its own adoption process. Listings are checked monthly, but details change, so confirm with the shelter before you go.</p>
<p>Not ready to adopt? <a href="{SDO}/" rel="noopener">ShelterDayOut</a>, our sister site, lists shelters that let you take a dog out for the day.</p>
<p class="fine">Some shelter locations: &copy; <a href="https://www.openstreetmap.org/copyright" rel="noopener">OpenStreetMap contributors</a>, available under the Open Database License. Distances use <a href="https://www.geonames.org/" rel="noopener">GeoNames</a> city data (CC BY 4.0).</p>
<p>💛 {BRAND} is free to use and always will be. It is run by Charity Good, a 501(c)(3) nonprofit, and needs your support. <a href="https://71f9a67c-ffd4-4eb1-b8d5-8a871022e9d6.paylinks.godaddy.com" rel="noopener" style="font-weight:700;text-decoration:underline">Please donate to help keep it running</a></p>
<p>{BRAND} is a program of <a href="https://charitygood.org" rel="noopener">Charity Good</a>. &copy; {date.today().year} Charity Good. All rights reserved. Scraping or copying this site's content is not allowed; see <a href="/terms/#no-scraping">Terms</a>.</p>
</div></footer>
<script>(function(){{try{{var d={{p:location.pathname,r:document.referrer,w:innerWidth}},s=function(e){{d.e=e;var b=JSON.stringify(d);if(navigator.sendBeacon)navigator.sendBeacon('/api/hit.php',new Blob([b],{{type:'application/json'}}));else fetch('/api/hit.php',{{method:'POST',body:b,keepalive:true}});}};s(0);document.addEventListener('click',function(v){{var a=v.target&&v.target.closest?v.target.closest('a[href]'):null;if(!a)return;var h=a.href||'';if(/^(mailto|tel):/i.test(h)||(a.host&&a.host!==location.host&&!/shelter(dayout|adoption)\\.com$/i.test(a.host))){{var b=JSON.stringify({{p:location.pathname,o:h.slice(0,300),w:innerWidth}});if(navigator.sendBeacon)navigator.sendBeacon('/api/hit.php',new Blob([b],{{type:'application/json'}}));else fetch('/api/hit.php',{{method:'POST',body:b,keepalive:true}});}}}},true);var once=function(){{s(1);['scroll','click','touchstart','keydown','mousemove'].forEach(function(t){{removeEventListener(t,once,true)}})}};['scroll','click','touchstart','keydown','mousemove'].forEach(function(t){{addEventListener(t,once,{{capture:true,passive:true}})}})}}catch(e){{}}}})();</script>
</body>
</html>
"""


def write(path, content):
    p = DIST / path.lstrip("/")
    if path.endswith("/"):
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    if len(content.encode()) > 900_000:  # GoDaddy's server returns 500 for HTML pages over about 1 MB
        raise SystemExit(f"Page too big for the host ({len(content.encode()):,} bytes, limit 900,000): {path}")
    if str(p).endswith('.html'):
        content = seo.add_tracer(content, 'SA', path)
    p.write_text(content)


def crumbs_ld(items):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items)]}) + "</script>"


def event_ld(r, e):
    d = sdo.event_ld(r, e)
    d["organizer"]["url"] = r.get("url") or SITE
    if not e.get("url") and not r.get("url"):
        d["url"] = SITE + f"/shelters/{r['slug']}/"
    return d


def animals_phrase(r):
    a = r.get("animals") or "Dogs and cats"
    return a.lower()


def has_program(r):
    return r["status"] != NOPROG


def tags(r):
    t = ""
    if upcoming(r):
        t += f'<span class="tagp">{len(upcoming(r))} upcoming event{"s" if len(upcoming(r)) != 1 else ""}</span>'
    if has_program(r):
        t += '<span class="tagp tago">Dog day outs</span>'
    return f'<div class="tags">{t}</div>' if t else ""


def shelter_li(r, show_state=True):
    loc = f"{esc(r['city'])}, {r['state']}" if show_state else esc(r["city"])
    q = esc((r["org"] + " " + r["city"] + " " + r["state_name"] + " " + r["state"]).lower())
    ll = coords(r["city"], r["state"])
    return (f'<li data-ll="{(str(ll[0]) + "," + str(ll[1])) if ll else ""}" data-q="{q}" data-state="{r["state"]}"><b><a href="/shelters/{r["slug"]}/">{esc(r["org"])}{seo.tracer("SA", "/shelters/" + r["slug"] + "/")}</a></b>'
            f'<div class="meta">{loc} &middot; {esc(r.get("animals") or "Dogs and cats")}</div>{tags(r)}</li>')


SEARCH_JS = """<script>
(function(){
 var q=document.getElementById('q'),st=document.getElementById('f-state'),cnt=document.getElementById('count'),f=document.getElementById('sform'),res=document.getElementById('res');
 var items=[];
 var lazy=!!(res&&res.dataset.src),loaded=!lazy;
 function load(){if(loaded||load.busy)return;load.busy=1;fetch(res.dataset.src).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(h){res.innerHTML=h;items=[].slice.call(document.querySelectorAll('#res li[data-q]'));loaded=true;run();}).catch(function(){load.busy=0;res.innerHTML='<li>Could not load the list. <a href="#states">Browse shelters by state</a>.</li>';});}
 function run(){var t=(q.value||'').trim().toLowerCase(),s=st?st.value:'',n=0;
  if(lazy){if(!t&&!s){items.forEach(function(li){li.classList.add('hide');});cnt.textContent='';if(box){box.hidden=true;box.innerHTML='';}return;}if(!loaded){cnt.textContent='Searching\u2026';load();return;}}
  items.forEach(function(li){var ok=(!t||li.dataset.q.indexOf(t)>=0)&&(!s||li.dataset.state===s);li.classList.toggle('hide',!ok);if(ok)n++;});
  cnt.textContent=n.toLocaleString()+(n===1?' shelter':' shelters');near(n,t,s);}
 var box=document.getElementById('nores'),SN=window.SDO_STATES||{};
 function esc(x){return String(x).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
 function near(n,t,s){if(!box)return;if(n>0||!t){box.hidden=true;box.innerHTML='';return;}
  box.hidden=false;box.innerHTML='<p><b>No shelters match &ldquo;'+esc(t)+'&rdquo;'+(s?' in '+esc(SN[s]||s):'')+' by name.</b> Looking for the nearest ones&hellip;</p>';
  var c=items.map(function(li){var l=li.dataset.ll;var a=li.querySelector('a');var m=li.querySelector('.meta');return {name:a.textContent,url:a.getAttribute('href'),loc:m?m.textContent.split(' \u00b7 ')[0]:'',ll:l?l.split(',').map(Number):null};});
  window.sdoNear(t,s,c,function(pl,list){
   if(!pl||!list.length){box.innerHTML='<p><b>No shelters match &ldquo;'+esc(t)+'&rdquo;'+(s?' in '+esc(SN[s]||s):'')+'.</b> Try a nearby city or county name'+(s?', or <a href="/states/'+esc((SN[s]||'').toLowerCase().replace(/[^a-z0-9]+/g,'-'))+'/">see every shelter in '+esc(SN[s]||s)+'</a>':'')+'.</p>';return;}
   box.innerHTML=window.sdoAlts(pl,t)+'<p><b>Nearest shelters to '+esc(pl.name)+', '+esc(pl.st)+':</b></p><ul>'+list.map(function(x){return '<li><a href="'+x.url+'">'+esc(x.name)+'</a> ('+esc(x.loc)+') &middot; about '+x.mi+' miles</li>';}).join('')+'</ul>';});}
 q.addEventListener('input',run);if(st)st.addEventListener('change',run);
 f.addEventListener('submit',function(e){e.preventDefault();run();q.blur();res.scrollIntoView({behavior:'smooth',block:'start'});});
 var u=new URLSearchParams(location.search);if(u.get('q'))q.value=u.get('q');if(u.get('state')&&st)st.value=u.get('state').toUpperCase();
 if(!lazy)items=[].slice.call(document.querySelectorAll('#res li[data-q]'));
 run();
})();
</script>"""


def state_search(code, name):
    return f"""<form class="search" id="sform" action="" method="get" role="search">
<div class="row"><div style="flex:1"><label for="q">Search {esc(name)} by city or shelter</label><input type="text" id="q" name="q" enterkeyhint="search" placeholder="Type a city or shelter name"></div>
<input type="hidden" id="f-state" value="{code}"><button type="submit" class="btn sbtn" style="align-self:flex-end">Search</button></div>
</form>
<p class="count" id="count" aria-live="polite"></p>
<div class="note" id="nores" hidden></div>
<script>window.SDO_STATES={json.dumps(STATES)};</script>"""


def search_form(states_present):
    opts = "".join(f'<option value="{k}">{v}</option>' for k, v in sorted(STATES.items(), key=lambda kv: kv[1]) if k in states_present)
    return f"""<form class="search" id="sform" action="" method="get" role="search">
<div class="row">
<div style="flex:1"><label for="q">City, county or shelter name</label><input type="text" id="q" name="q" enterkeyhint="search" placeholder="e.g. Denver, Maricopa, humane society"></div>
<div><label for="f-state">State</label><select id="f-state" name="state"><option value="">All states</option>{opts}</select></div>
</div>
<div class="row2"><span class="animal">Every shelter links to its own adoptable pets page.</span><button type="submit" class="btn sbtn">Search</button></div>
</form>
<p class="count" id="count" aria-live="polite"></p>
<div class="note" id="nores" hidden></div>
<script>window.SDO_STATES={json.dumps(STATES)};</script>"""


HOME_FAQ = [
    ("How do I adopt a pet from a shelter near me?", "Find a shelter below, look at its adoptable animals on its own website, then visit or apply. Most shelters ask for a photo ID, a short application and a meet-and-greet. See <a href=\"/how-to-adopt-a-dog/\">how to adopt a dog</a> and <a href=\"/how-to-adopt-a-cat/\">how to adopt a cat</a>."),
    ("Where can I see the animals available for adoption?", "On each shelter's own website. Shelters update their adoptable animals daily, so we link straight to them rather than copying listings that go out of date."),
    ("How much does it cost to adopt from a shelter?", "Fees vary by shelter, animal and age. They usually cover spay or neuter, vaccines and a microchip. Many shelters hold <a href=\"/fee-waived-adoption-events/\">reduced-fee or fee-waived adoption events</a>. See <a href=\"/adoption-fees/\">adoption fees</a>."),
    ("Are there adoption events near me?", "Yes. Our <a href=\"/events/\">adoption events calendar</a> lists upcoming adoption days, open houses and fee-waived events taken from shelters' own websites."),
    ("Can I spend time with a shelter dog before adopting?", "Often, yes. Many shelters let you take a dog out for the day or host a sleepover. Our sister site <a href=\"" + SDO + "/\">ShelterDayOut</a> lists those programs."),
    ("Where can I find rescue dogs, puppies or kittens near me?", "City and county shelters, humane societies and SPCAs all have rescue dogs, puppies, cats and kittens. Search by your city above; each shelter's website shows who is available today."),
    ("What's the difference between animal control, a humane society and an SPCA?", "Animal control is usually run by a city or county and takes in strays; many also adopt animals out. Humane societies and SPCAs are usually independent nonprofits, despite the shared names. All of them are listed here."),
    ("Is ShelterAdoption free?", "Yes. It's a free directory run by the nonprofit Charity Good. We don't charge shelters or adopters and we don't handle adoptions."),
]



# "Looking for a specific breed?" box (Ward, Dec 6 2026: ShelterAdoption only, once the rescue site is up). Links to the breed
# rescue pages on PetRescueNearMe; this is the only link from this site to that one.
RESCUE_SITE = "https://petrescuenearme.com"
BREEDS = ['australian-shepherd', 'basset-hound', 'beagle', 'border-collie', 'boston-terrier', 'boxer', 'bulldog', 'chihuahua', 'cocker-spaniel', 'collie-sheltie', 'dachshund', 'doberman', 'german-shepherd', 'golden-retriever', 'great-dane', 'great-pyrenees', 'greyhound', 'husky', 'labrador', 'mastiff', 'pit-bull', 'poodle-doodle', 'pug', 'rottweiler', 'senior-pet', 'shih-tzu', 'small-dog']
BREED_BOX = ('<h2>Looking for a specific breed?</h2><p>Most shelter dogs are mixed breeds. If your heart is set on one breed, a breed rescue group is the place to look: '
             'they take in that breed, know it well and adopt nationwide or by region. PetRescueNearMe lists them by breed.</p><p class="animal" style="line-height:2">'
             + " &middot; ".join(f'<a href="{RESCUE_SITE}/breeds/{b}-rescues/" rel="noopener">{b.replace("-", " ").title()} rescues</a>' for b in BREEDS)
             + f' &middot; <a href="{RESCUE_SITE}/breeds/" rel="noopener"><b>All breed rescues</b></a></p>')

def build_home(rows):
    by = {}
    for r in rows:
        by.setdefault(r["state"], []).append(r)
    evs = sorted(((e["date"], r, e) for r in rows for e in upcoming(r)), key=lambda x: x[0])
    ev_prev = "".join(f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}, {r["state"]}): {esc(e["title"])}</li>' for _, r, e in evs[:8])
    state_links = "".join(
        f'<a href="/states/{slugify(STATES[s])}/" style="color:#2a9d8f">{sdo.PAW}<div style="color:#2b2d42">{STATES[s]}<span>{len(by.get(s, [])):,} shelter{"" if len(by.get(s, [])) == 1 else "s"}</span></div></a>'
        for s in sorted(STATES, key=lambda k: STATES[k]))
    faq_html, faq_ld = faq_block(HOME_FAQ)
    ld = json.dumps({"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": SITE + "/",
        "potentialAction": {"@type": "SearchAction", "target": SITE + "/?q={search_term_string}", "query-input": "required name=search_term_string"}})
    org_ld = json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": BRAND, "url": SITE + "/", "logo": SITE + "/assets/og.png",
        "email": CONTACT, "parentOrganization": {"@type": "NGO", "name": "Charity Good", "url": "https://charitygood.org"}})
    lst = "".join(shelter_li(r) for r in sorted(rows, key=lambda r: (r["state_name"], r["city"], r["org"])))
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "home-list.json").write_text(json.dumps(lst, ensure_ascii=False))
    n_states = len({r["state"] for r in rows if r["state"] != "DC"})
    body = f"""<section class="adopt-hero"><div>
<h1>Animal shelters near you: <span class="hl">adopt a pet.</span></h1>
<p class="lede">Find animal shelters, humane societies and SPCAs in every state, see their adoptable dogs, puppies, cats and kittens, and catch upcoming adoption events and fee-waived days.</p>
<p class="tagline">The nationwide shelter adoption directory, updated monthly.</p>
<p style="margin-top:14px"><a class="btn" href="#find">Find a shelter</a> <a class="btn alt" href="/events/">Adoption events</a></p>
</div><img src="/assets/art/hero.svg" alt="A happy dog and cat in front of their new home, with balloons and an Adopted banner" width="560" height="400"></section>
<div class="stats">
<div><b>{len(rows):,}</b><span>shelters listed</span></div>
<div><b>{len(evs):,}</b><span>upcoming adoption events</span></div>
<div><b>{n_states}</b><span>states{" + DC" if "DC" in by else ""} covered</span></div>
<div><b>Monthly</b><span>updated {date.today().strftime("%B %Y")}</span></div>
</div>
<p id="impact" hidden style="text-align:center;margin:-12px 0 26px;font-weight:700;color:var(--muted)">🐾 Impact from all our sites: <b id="impact-n" style="font-family:Fredoka,sans-serif;font-size:1.35rem;color:var(--accent)"></b> people used them to reach a shelter or rescue group, and counting</p>
<p style="text-align:center;margin:-14px auto 26px;max-width:640px;color:var(--muted)">💛 This site is free to use, but it needs your support. <a href="https://71f9a67c-ffd4-4eb1-b8d5-8a871022e9d6.paylinks.godaddy.com" rel="noopener" style="font-weight:700">Please donate to help keep it running</a>. Gifts go to Charity Good, the 501(c)(3) nonprofit behind it.</p>
<script>fetch('/api/impact.php').then(function(r){{return r.json()}}).then(function(d){{if(d&&d.n>0){{document.getElementById('impact-n').textContent=d.n.toLocaleString('en-US');document.getElementById('impact').hidden=false}}}}).catch(function(){{}});</script>
<section id="find">
<h2>Find a shelter</h2>
{search_form(STATES.keys())}
<ul class="slist" id="res" data-src="/assets/home-list.json?v={hashlib.md5(lst.encode()).hexdigest()[:10]}"></ul>
<p class="animal">Type a city, county or shelter name, or pick a state, to see matching shelters. Or browse by state below.</p>
<noscript><p><a href="#states">Browse every shelter by state</a></p></noscript>
</section>
{f'<h2>Upcoming adoption events</h2><ul class="evlist">{ev_prev}</ul><p><a href="/events/">See all {len(evs):,} adoption events</a></p>' if evs else ""}
<img class="paws" src="/assets/art/paws.svg" alt="" width="600" height="40">
<h2 id="states">Browse shelters by state</h2>
<div class="states">{state_links}</div>
<img class="paws" src="/assets/art/paws.svg" alt="" width="600" height="40">
<h2>Before you adopt</h2>
<div class="grid3">
<div class="card"><img class="ic" src="/assets/art/puppy.svg" alt="" width="64" height="64"><h3><a href="/how-to-adopt-a-dog/">How to adopt a dog</a></h3>What shelters ask for, how meet-and-greets work, and the first week home.</div>
<div class="card"><img class="ic" src="/assets/art/kitten.svg" alt="" width="64" height="64"><h3><a href="/how-to-adopt-a-cat/">How to adopt a cat</a></h3>Picking the right cat, bonded pairs, and settling in.</div>
<div class="card"><img class="ic" src="/assets/art/checklist.svg" alt="" width="64" height="64"><h3><a href="/adoption-checklist/">Adoption checklist</a></h3>What to bring to the shelter and what to have ready at home.</div>
<div class="card"><img class="ic" src="/assets/art/home.svg" alt="" width="64" height="64"><h3><a href="{SDO}/" rel="noopener">Take a dog out first</a></h3>Many shelters let you borrow a dog for a day or a sleepover. ShelterDayOut lists them.</div>
</div>
<p><a href="/guides/">See all adoption guides</a></p>
{BREED_BOX}
<h2>Questions people ask</h2>
{faq_html}
{sdo.NEAR_JS}{SEARCH_JS}"""
    write("/", page(f"Animal Shelters Near Me: Adopt a Dog or Cat ({len(rows):,} Shelters) | {BRAND}",
        f"Find an animal shelter or humane society near you and adopt a dog, puppy, cat or kitten. {len(rows):,} shelters and SPCAs in every state, plus adoption events.",
        body, "/", f'<script type="application/ld+json">{ld}</script><script type="application/ld+json">{org_ld}</script>{faq_ld}'))
    return evs


def build_states(rows):
    by = {}
    for r in rows:
        by.setdefault(r["state"], []).append(r)
    for s, name in STATES.items():
        lst = sorted(by.get(s, []), key=lambda r: (r["city"], r["org"]))
        path = f"/states/{slugify(name)}/"
        cities = []
        for r in lst:
            if r["city"] not in cities:
                cities.append(r["city"])
        evs = sorted(((e["date"], r, e) for r in lst for e in upcoming(r)), key=lambda x: x[0])
        ev_html = "".join(f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}): {esc(e["title"])}</li>' for _, r, e in evs)
        progs = [r for r in lst if has_program(r)]
        hs = [r for r in lst if re.search(r"humane|spca", r["org"], re.I)]
        sfaq_html, sfaq_ld = faq_block([
            (f"How many animal shelters are in {name}?", f"We list {len(lst):,} animal shelters, humane societies and SPCAs in {name}" + (f", in {len(cities)} cities and towns." if cities else ".") + " The list is checked every month."),
            (f"Where can I adopt a dog or cat in {name}?", "At any shelter below. Each one links to its own adoptable animals page, which it updates daily." + (f" {len(hs)} of them are humane societies or SPCAs." if hs else "")),
            (f"Are there adoption events in {name}?", (f"Yes: {len(evs)} upcoming adoption events are listed above, taken from the shelters' own websites." if evs else f"None are listed right now. Check back soon, or see adoption events nationwide on our events page."))]) if lst else ("", "")
        ilist = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": f"Animal shelters in {name}", "numberOfItems": len(lst),
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + f"/shelters/{r['slug']}/", "name": r["org"]} for i, r in enumerate(lst[:100])]})
        body = f"""<div class="crumbs"><a href="/">Home</a> / {name}</div>
<h1>Animal shelters &amp; humane societies in {name}</h1>
<p class="lede">{len(lst):,} animal shelter{"s" if len(lst) != 1 else ""}, humane societies and SPCAs in {name}{(" including " + ", ".join(esc(c) for c in cities[:5])) if cities else ""}. Each links to its own adoptable dogs and cats.</p>
{f'<h2>Upcoming adoption events in {name}</h2><ul class="evlist">{ev_html}</ul>' if ev_html else ""}
<h2>Shelters</h2>
{state_search(s, name) if lst else ""}
{('<ul class="slist" id="res">' + "".join(shelter_li(r, False) for r in lst) + "</ul>") if lst else f'<p>We don\'t have shelters listed in {name} yet. <a href="{SDO}/suggest/">Suggest one</a>.</p>'}
{f'<p class="animal" style="margin-top:14px">{len(progs)} of these shelters let you take a dog out for the day before adopting. <a href="{SDO}/states/{slugify(name)}/" rel="noopener">See dog day out programs in {name}</a>.</p>' if progs else ""}
{county_links(lst)}
<img class="paws" src="/assets/art/paws.svg" alt="" width="600" height="40">
<h2>Questions about adopting in {name}</h2>
{sfaq_html}
<p class="citylinks">{f'<a href="/rescues/{slugify(name)}/">Licensed rescue groups in {name}</a> ' if s in RESCUE_STATES else ''}<a href="/puppy-adoption/#{s}">Puppy adoption in {name}</a> <a href="/kitten-adoption/#{s}">Kitten adoption in {name}</a> <a href="/humane-society-near-me/#{s}">Humane societies in {name}</a> <a href="/animal-control-near-me/#{s}">Animal control in {name}</a></p>
<div class="note">Shelters update their adoptable animals daily on their own websites. Confirm hours and requirements with the shelter before you visit.</div>
{(sdo.NEAR_JS + SEARCH_JS) if lst else ""}"""
        write(path, page(f"Animal Shelters in {name}: Adopt a Dog, Puppy or Cat | {BRAND}",
            f"Adopt a dog, puppy, cat or kitten in {name}: {len(lst):,} animal shelters, humane societies and SPCAs{(' in ' + ', '.join(cities[:4]) + ' and more') if cities else ''}, plus upcoming adoption events.",
            body, path, crumbs_ld([("Home", "/"), (name, path)]) + sfaq_ld + (f'<script type="application/ld+json">{ilist}</script>' if lst else "")))


def build_shelters(rows):
    for r in rows:
        path = f"/shelters/{r['slug']}/"
        evs = upcoming(r)
        ev_html = sdo.events_html(r, evs)
        visit = f'<a class="btn" href="{esc(r["url"])}" rel="noopener nofollow" target="_blank">See adoptable pets on their website</a>' if r.get("url") else ""
        dayout = ""
        if has_program(r):
            dayout = f"""<div class="card" style="margin-top:16px"><h3>Try a day out first</h3><p>{esc(r['org'])} runs <b>{esc(r['program'])}</b>{(': ' + esc(r['offers'])) if r.get('offers') else ''}. It's a great way to get to know a dog before you adopt.</p><p><a href="{SDO}/listings/{r['slug']}/" rel="noopener">Program details on ShelterDayOut</a></p></div>"""
        ld = [{"@context": "https://schema.org", "@type": "AnimalShelter", "name": r["org"],
               "address": sdo.addr_ld(r),
               "url": r.get("url") or SITE + path,
               **({"telephone": "+1-" + r["tel"][2:5] + "-" + r["tel"][5:8] + "-" + r["tel"][8:12]} if r.get("tel") else {})}]
        ld += [event_ld(r, e) for e in evs]
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/states/{r['state_slug']}/">{r['state_name']}</a> / {esc(r['org'])}</div>
<h1>{esc(r['org'])}</h1>
<p class="lede">Adopt {esc(animals_phrase(r))} in {esc(r['city'])}, {r['state_name']}.</p>
<dl class="facts">
<dt>Animals</dt><dd>{esc(r.get('animals') or 'Dogs and cats')}</dd>
<dt>Location</dt><dd>{esc(r['city'])}, {r['state_name']}</dd>
{f'<dt>Website</dt><dd><a href="{esc(r["url"])}" rel="noopener nofollow" target="_blank">{esc(re.sub(r"^https?://(www\.)?", "", r["url"]).split("/")[0])}</a></dd>' if r.get("url") else ""}
{sdo.county_dd(r, True)}{sdo.details_dd(r)}{sdo.phone_dd(r)}{contact_html(r)}<dt>Last checked</dt><dd>{esc(r.get('checked', ''))}</dd>
</dl>
<p>{visit} {sdo.call_btn(r)}</p>
{sdo.map_line(r)}
{f'<h2>Upcoming adoption events</h2><ul class="evlist">{ev_html}</ul>' if evs else ""}
{dayout}
<h2>How adoption usually works here</h2>
<p>Browse the animals on the shelter's website, then visit or apply. Most shelters ask for a photo ID, a short application and a meet-and-greet, and the fee usually covers spay or neuter, vaccines and a microchip. Read our <a href="/adoption-checklist/">adoption checklist</a> before you go.</p>
<div class="note">{BRAND} isn't affiliated with this shelter and doesn't handle adoptions. Hours, fees and requirements are set by the shelter and can change, so confirm before you visit.</div>
<p class="animal">Something out of date? <a href="{SDO}/suggest/?type=report&amp;listing={r['slug']}" rel="noopener">Report a problem</a>. Work at this shelter? Add our <a href="/badge/?listing={r['slug']}">free website badge</a>.</p>"""
        write(path, page(f"{r['org']} ({r['city']}, {r['state']}): Adopt Dogs & Cats | {BRAND}",
            f"Adopt {animals_phrase(r)} from {r['org']} in {r['city']}, {r['state_name']}. See adoptable pets, contact details{', upcoming adoption events' if evs else ''} and how to adopt.",
            body, path, "".join(f'<script type="application/ld+json">{json.dumps(x)}</script>' for x in ld)
            + crumbs_ld([("Home", "/"), (r["state_name"], f"/states/{r['state_slug']}/"), (r["org"], path)])))


def build_events(rows):
    allev = sorted(((e["date"], r, e) for r in rows for e in upcoming(r)), key=lambda x: x[0])
    groups, cur = "", None
    for d, r, e in allev:
        m = d[:7]
        if m != cur:
            groups += ("</ul>" if cur else "") + f'<h2>{datetime.strptime(m, "%Y-%m").strftime("%B %Y")}</h2><ul class="evlist">'
            cur = m
        groups += (f'<li {sdo.ev_attrs(r)}><b>{ev_when(e)}</b> &middot; '
                   f'<a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}, {r["state"]}): '
                   f'{f"<a href=\"{esc(e["url"])}\" rel=\"noopener nofollow\" target=\"_blank\">{esc(e["title"])}</a>" if e.get("url") else esc(e["title"])}'
                   f'{(" · " + esc(e["place"])) if e.get("place") else ""}</li>')
    if cur:
        groups += "</ul>"
    sts = sorted({r["state"] for _, r, _ in allev}, key=lambda k: STATES[k])
    opts = "".join(f'<option value="{s}">{STATES[s]}</option>' for s in sts)
    js = """<script>(function(){var s=document.getElementById('evst');s.addEventListener('change',function(){var v=s.value;
document.querySelectorAll('.evlist li').forEach(function(li){li.style.display=(!v||li.dataset.state===v)?'':'none';});});})();</script>"""
    ld = "".join(f'<script type="application/ld+json">{json.dumps(event_ld(r, e))}</script>' for _, r, e in allev[:300])
    body = f"""<div class="crumbs"><a href="/">Home</a> / Adoption events</div>
<div class="head-art"><div><h1>Pet and dog adoption events near you</h1>
<p class="lede">{len(allev):,} upcoming adoption days, open houses and fee-waived events at shelters nationwide. Dates come from each shelter's own website; confirm with the shelter before you go.</p></div><img src="/assets/art/events.svg" alt="A calendar with a paw print and a party hat" width="420" height="240"></div>
{sdo.ev_filter(sts) if allev else ""}
{groups or '<p>No upcoming events listed right now. Check back soon: we update monthly.</p>'}
"""
    months = sorted({d[:7] for d, _, _ in allev})
    mname = lambda m: datetime.strptime(m, "%Y-%m").strftime("%B %Y")
    for mo in months:
        mev = [x for x in allev if x[0][:7] == mo]
        items, cur = "", None
        for d, r, e in sorted(mev, key=lambda x: (STATES[x[1]["state"]], x[0])):
            if r["state"] != cur:
                items += ("</ul>" if cur else "") + f'<h2>{STATES[r["state"]]}</h2><ul class="evlist">'
                cur = r["state"]
            items += (f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}): '
                      f'{f"<a href=\"{esc(e["url"])}\" rel=\"noopener nofollow\" target=\"_blank\">{esc(e["title"])}</a>" if e.get("url") else esc(e["title"])}'
                      f'{(" · " + esc(e["place"])) if e.get("place") else ""}</li>')
        items += "</ul>" if cur else ""
        others = " · ".join(f'<a href="/events/{o}/">{mname(o)}</a>' for o in months if o != mo)
        p = f"/events/{mo}/"
        mld = "".join(f'<script type="application/ld+json">{json.dumps(event_ld(r, e))}</script>' for _, r, e in mev[:300])
        mbody = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/events/">Adoption events</a> / {mname(mo)}</div>
<h1>Pet adoption events in {mname(mo)}</h1>
<p class="lede">{len(mev):,} adoption day{"s" if len(mev) != 1 else ""}, open houses and fee-waived events at animal shelters in {mname(mo)}, by state. Dates come from each shelter's own website; confirm with the shelter before you go.</p>
{items}
{f"<p>Other months: {others}</p>" if others else ""}
<p>Planning to adopt? Read <a href="/questions-to-ask-before-adopting/">questions to ask before adopting</a> and the <a href="/adoption-checklist/">adoption checklist</a>.</p>"""
        write(p, page(f"Pet Adoption Events in {mname(mo)}: {len(mev):,} Dates Nationwide | {BRAND}",
            f"Dog and cat adoption events in {mname(mo)}: {len(mev):,} adoption days, open houses and fee-waived events at shelters nationwide, listed by state.",
            mbody, p, mld + crumbs_ld([("Home", "/"), ("Adoption events", "/events/"), (mname(mo), p)])))
    if months:
        body = body.replace(groups, '<p><a class="btn" href="/events/this-weekend/">This weekend</a> <a class="btn alt" href="/events/today/">Today</a></p><p>By month: ' + " · ".join(f'<a href="/events/{o}/">{mname(o)}</a>' for o in months) + '</p>' + groups, 1)
    write("/events/", page(f"Pet Adoption Events Near Me: {len(allev):,} Upcoming Dates | {BRAND}",
        f"Dog and pet adoption events near you: adoption days, open houses and fee-waived events at animal shelters nationwide. {len(allev):,} dates, updated monthly.",
        body, "/events/", ld + crumbs_ld([("Home", "/"), ("Adoption events", "/events/")])))
    # "this weekend" and "today": the same dates people type into Google. Rebuilt every night (daily_build.yml).
    from datetime import timedelta
    t0 = date.today()
    fri = t0 if t0.weekday() >= 5 else t0 + timedelta(days=4 - t0.weekday())     # Sat/Sun: the weekend we are in
    if t0.weekday() == 6: fri = t0 - timedelta(days=2)
    elif t0.weekday() == 5: fri = t0 - timedelta(days=1)
    sun = fri + timedelta(days=2)
    def on(d0, d1):      # events that run on any day from d0 to d1
        a, b = d0.isoformat(), d1.isoformat()
        return [x for x in allev if x[2]["date"] <= b and (x[2].get("end") or x[2]["date"]) >= a]
    def ev_list(evs, by_state=True):
        out, cur = "", None
        for d, r, e in sorted(evs, key=lambda x: (STATES[x[1]["state"]], x[0], x[1]["city"])):
            if r["state"] != cur:
                out += ("</ul>" if cur else "") + f'<h2>{STATES[r["state"]]}</h2><ul class="evlist">'
                cur = r["state"]
            out += (f'<li {sdo.ev_attrs(r)}><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}, {r["state"]}): '
                    f'{f"<a href=\"{esc(e["url"])}\" rel=\"noopener nofollow\" target=\"_blank\">{esc(e["title"])}</a>" if e.get("url") else esc(e["title"])}'
                    f'{(" · " + esc(e["place"])) if e.get("place") else ""}</li>')
        return out + ("</ul>" if cur else "")
    dm = lambda d: f"{d.strftime('%B')} {d.day}"
    span = f"{dm(fri)} to {dm(sun)}, {sun.year}"
    wk = on(max(fri, t0), sun)
    soon = [x for x in allev if x[2]["date"] > sun.isoformat()][:25]
    wbody = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/events/">Adoption events</a> / This weekend</div>
<h1>Pet adoption events this weekend</h1>
<p class="lede">{len(wk)} dog and cat adoption event{"s" if len(wk) != 1 else ""} at animal shelters this weekend, {span} (Friday to Sunday), by state. This page is refreshed every day. Dates come from each shelter's own website, so call the shelter to confirm before you go.</p>
{(sdo.ev_filter({r["state"] for _, r, _ in wk}) + ev_list(wk)) if wk else "<p>We haven't found adoption events for this weekend yet. The next ones coming up are listed here.</p>"}
{('<h2>Coming up after this weekend</h2><ul class="evlist">' + "".join(f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}, {r["state"]}): {esc(e["title"])}</li>' for _, r, e in soon) + "</ul>") if soon else ""}
<p>No event near you? Most shelters are open for adoptions every weekend without one. <a href="/#find">Find a shelter near you</a>, or see <a href="/events/today/">adoption events today</a>, <a href="/fee-waived-adoption-events/">fee-waived events</a> and the <a href="/events/">full calendar</a>.</p>"""
    write("/events/this-weekend/", page(f"Adoption Events This Weekend ({dm(fri)} to {dm(sun)}): Dogs & Cats Near You | {BRAND}",
        f"Dog and cat adoption events this weekend, {span}: {len(wk)} adoption days, open houses and fee-waived events at animal shelters, by state. Updated daily.",
        wbody, "/events/this-weekend/", "".join(f'<script type="application/ld+json">{json.dumps(event_ld(r, e))}</script>' for _, r, e in wk[:200])
        + crumbs_ld([("Home", "/"), ("Adoption events", "/events/"), ("This weekend", "/events/this-weekend/")])))
    td = on(t0, t0)
    week = [x for x in on(t0 + timedelta(days=1), t0 + timedelta(days=7)) if x not in td]
    tbody = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/events/">Adoption events</a> / Today</div>
<h1>Pet adoption events today</h1>
<p class="lede">{len(td)} dog and cat adoption event{"s" if len(td) != 1 else ""} at animal shelters today, {t0.strftime('%A')}, {dm(t0)}, {t0.year}, by state. This page is refreshed every day. Call the shelter to confirm before you go.</p>
{ev_list(td) if td else "<p>We haven't found an adoption event for today. Most shelters are still open for adoptions: <a href='/#find'>find a shelter near you</a> and call ahead.</p>"}
{('<h2>In the next 7 days</h2>' + ev_list(week)) if week else ""}
<p>See also <a href="/events/this-weekend/">adoption events this weekend</a>, <a href="/fee-waived-adoption-events/">fee-waived events</a> and the <a href="/events/">full calendar</a>.</p>"""
    write("/events/today/", page(f"Adoption Events Today ({t0.strftime('%A')}, {dm(t0)}): Dogs & Cats Near You | {BRAND}",
        f"Dog and cat adoption events today, {t0.strftime('%A')}, {dm(t0)}: {len(td)} at animal shelters, plus {len(week)} more in the next 7 days. Updated daily.",
        tbody, "/events/today/", "".join(f'<script type="application/ld+json">{json.dumps(event_ld(r, e))}</script>' for _, r, e in td[:200])
        + crumbs_ld([("Home", "/"), ("Adoption events", "/events/"), ("Today", "/events/today/")])))
    # fee-waived subset
    fw = [x for x in allev if re.search(r"fee|free|waiv|\$|half|reduced|clear the shelter|empty the shelter|discount", x[2]["title"], re.I)]
    items = "".join(f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}, {r["state"]}): {esc(e["title"])}</li>' for _, r, e in fw)
    body = f"""<div class="crumbs"><a href="/">Home</a> / Fee-waived adoption events</div>
<h1>Free pet adoption: fee-waived and reduced-fee events</h1>
<p class="lede">Shelters often waive or cut adoption fees when they're full, around holidays, and during national events like Clear the Shelters. Here are the upcoming ones we've found on shelters' own websites.</p>
{f'<ul class="evlist">{items}</ul>' if items else '<p>No fee-waived events listed right now. See <a href="/events/">all adoption events</a>.</p>'}
<p>Reduced fees don't mean a shortcut on the process: shelters still ask for an application and a meet-and-greet. See our <a href="/adoption-checklist/">adoption checklist</a>.</p>"""
    write("/fee-waived-adoption-events/", page(f"Free Pet Adoption Near Me: Fee-Waived & Free Dog Adoption Events | {BRAND}",
        "Free dog and cat adoption near you: upcoming fee-waived and reduced-fee adoption events at animal shelters nationwide, from shelters' own announcements.",
        body, "/fee-waived-adoption-events/", crumbs_ld([("Home", "/"), ("Fee-waived adoption events", "/fee-waived-adoption-events/")])))
    return allev


def build_cities(rows):
    by = {}
    for r in rows:
        by.setdefault((r["city"], r["state"]), []).append(r)
    keep = {k: v for k, v in by.items() if len(v) >= 2}
    for (c, st), lst in keep.items():
        path = f"/cities/{slugify(c + ' ' + st)}/"
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/states/{slugify(STATES[st])}/">{STATES[st]}</a> / {esc(c)}</div>
<h1>Animal shelters near {esc(c)}, {st}</h1>
<p class="lede">{len(lst)} shelters and humane societies in {esc(c)}, {STATES[st]} where you can adopt a dog or cat.</p>
<ul class="slist">{"".join(shelter_li(r, False) for r in sorted(lst, key=lambda r: r["org"]))}</ul>
<p class="animal" style="margin-top:14px">More nearby: <a href="/states/{slugify(STATES[st])}/">all shelters in {STATES[st]}</a>.</p>"""
        write(path, page(f"Animal Shelters Near {c}, {st}: Adopt a Dog or Cat | {BRAND}",
            f"{len(lst)} animal shelters in {c}, {STATES[st]}: adopt a dog or cat, see adoptable pets and upcoming adoption events.",
            body, path, crumbs_ld([("Home", "/"), (STATES[st], f"/states/{slugify(STATES[st])}/"), (c, path)])))
    links = " ".join(f'<a href="/cities/{slugify(c + " " + st)}/">{esc(c)}, {st}</a>' for (c, st) in sorted(keep, key=lambda k: (STATES[k[1]], k[0])))
    write("/cities/", page(f"Animal Shelters by City | {BRAND}", "Browse animal shelters by city and adopt a dog or cat near you.",
        f'<div class="crumbs"><a href="/">Home</a> / Cities</div><h1>Animal shelters by city</h1><p class="lede">Cities with two or more shelters. For everywhere else, <a href="/#find">search</a> or browse by state.</p><p class="citylinks">{links}</p>',
        "/cities/"))


def county_links(lst):
    cs = sorted({(r["county"], r["county_slug"]) for r in lst if r.get("county")})
    if not cs:
        return ""
    return '<h2>Browse by county</h2><p class="citylinks">' + "".join(f'<a href="/counties/{slug}/">{esc(c)}</a>' for c, slug in cs) + "</p>"


def build_counties(rows):
    """One page per county: people search "<county> animal shelter" and "<county> humane society". Lists every shelter
    in the county with its address and phone, the county's upcoming adoption events, then the nearest shelters outside it."""
    by = {}
    for r in rows:
        if r.get("county"):
            by.setdefault((r["county"], r["state"]), []).append(r)
    idx = []
    for (county, st), lst in sorted(by.items(), key=lambda kv: (STATES[kv[0][1]], kv[0][0])):
        lst = sorted(lst, key=lambda r: (r["city"], r["org"]))
        slug = lst[0]["county_slug"]; sname = STATES[st]; path = f"/counties/{slug}/"
        idx.append((sname, county, slug, len(lst)))
        cities = sorted({r["city"] for r in lst})
        n = len(lst)
        evs = sorted(((e["date"], r, e) for r in lst for e in upcoming(r)), key=lambda x: x[0])
        ev_html = "".join(f'<li><b>{ev_when(e)}</b> &middot; <a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> ({esc(r["city"])}): {esc(e["title"])}</li>' for _, r, e in evs)
        cards = ""
        for r in lst:
            bits = []
            if r.get("street"): bits.append(f'{esc(r["street"])}, {esc(r["city"])}, {st} {esc(r["zip"])}')
            else: bits.append(f'{esc(r["city"])}, {st}')
            if r.get("phone"): bits.append(f'<a href="tel:{r["tel"]}">{esc(r["phone"])}</a>')
            hrs = f'<div class="meta">Hours: {esc("; ".join(r["hours"][:3]))}</div>' if r.get("hours") else ""
            cards += (f'<li><b><a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a></b><div class="meta">{" &middot; ".join(bits)}</div>{hrs}'
                      f'<div class="meta">{esc(r.get("animals") or "Dogs and cats")}</div>{tags(r)}</li>')
        here = [r["ll"] for r in lst if r.get("ll")]
        near = []
        if here:
            for p in rows:
                if p.get("county") == county and p["state"] == st: continue
                pc = p.get("ll")
                if pc:
                    d = min(sdo._miles(h, pc) for h in here)
                    if d <= 60: near.append((d, p))
            near = sorted(near, key=lambda x: (x[0], x[1]["org"]))[:6]
        near_html = (f'<h2>Shelters near {esc(county)}</h2><ul class="evlist">' + "".join(
            f'<li><a href="/shelters/{p["slug"]}/">{esc(p["org"])}</a> &middot; {esc(p["city"])}, {p["state"]}'
            f'{(" (" + esc(p["county"]) + ")") if p.get("county") else ""} &middot; about {d:,.0f} miles away</li>' for d, p in near) + "</ul>") if near else ""
        progs = [r for r in lst if has_program(r)]
        faq_html, faq_ld = faq_block([
            (f"How many animal shelters are in {county}, {sname}?", f"We list {n} animal shelter{'s' if n != 1 else ''}, humane societies and animal control offices in {county}" + (f", in {', '.join(cities[:6])}." if cities else ".") + " The list is checked every month."),
            (f"Where can I adopt a dog or cat in {county}?", "At any shelter listed here. Each one links to its own adoptable animals page. Call first to confirm hours."),
            (f"Are there adoption events in {county}?", (f"Yes: {len(evs)} upcoming adoption event{'s are' if len(evs) != 1 else ' is'} listed on this page, taken from the shelters' own websites." if evs else "None are listed right now. See adoption events across the state and nationwide on our events page."))])
        ilist = json.dumps({"@context": "https://schema.org", "@type": "ItemList", "name": f"Animal shelters in {county}, {sname}", "numberOfItems": n,
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + f"/shelters/{r['slug']}/", "name": r["org"]} for i, r in enumerate(lst[:100])]})
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/states/{slugify(sname)}/">{sname}</a> / {esc(county)}</div>
<h1>Animal shelters in {esc(county)}, {sname}</h1>
<p class="lede">{n} animal shelter{"s" if n != 1 else ""} and humane societ{"ies" if n != 1 else "y"} in {esc(county)}, {st}{(": " + ", ".join(esc(c) for c in cities[:6])) if cities else ""}. Adopt a dog, puppy, cat or kitten, with addresses, phone numbers and hours where the shelter publishes them.</p>
{f'<h2>Upcoming adoption events in {esc(county)}</h2><ul class="evlist">{ev_html}</ul>' if ev_html else ""}
<h2>Shelters in {esc(county)}</h2>
<ul class="slist">{cards}</ul>
{f'<p class="animal" style="margin-top:14px">{len(progs)} of these shelters let you take a dog out for the day before adopting. <a href="{SDO}/counties/{slug}/" rel="noopener">See dog day out programs in {esc(county)}</a>.</p>' if progs else ""}
{near_html}
<h2>Questions about adopting in {esc(county)}</h2>
{faq_html}
<p class="animal">More: <a href="/states/{slugify(sname)}/">all animal shelters in {sname}</a> &middot; <a href="/events/">adoption events</a> &middot; <a href="/adoption-checklist/">adoption checklist</a></p>
<div class="note">Hours, fees and requirements are set by each shelter and can change. Call the shelter to confirm before you visit.</div>"""
        write(path, page(f"{county}, {st} Animal Shelters: Adopt a Dog or Cat | {BRAND}",
            f"Animal shelters in {county}, {sname}: {n} shelter{'s' if n != 1 else ''} and humane societ{'ies' if n != 1 else 'y'}{(' in ' + ', '.join(cities[:4])) if cities else ''}. Addresses, phone, hours and adoptable dogs and cats.",
            body, path, ("" if slug in COUNTY_RELEASED else '<meta name="robots" content="noindex,follow">')
            + crumbs_ld([("Home", "/"), (sname, f"/states/{slugify(sname)}/"), (county, path)]) + faq_ld + f'<script type="application/ld+json">{ilist}</script>'))
    groups, cur = "", None
    for sname, county, slug, n in idx:
        if sname != cur:
            groups += ("</p>" if cur else "") + f'<h2>{sname}</h2><p class="citylinks">'
            cur = sname
        groups += f'<a href="/counties/{slug}/">{esc(county)}</a>'
    groups += "</p>"
    write("/counties/", page(f"Animal Shelters by County | {BRAND}", f"Browse animal shelters in {len(idx):,} US counties and adopt a dog or cat near you.",
        f'<div class="crumbs"><a href="/">Home</a> / Counties</div><h1>Animal shelters by county</h1><p class="lede">{len(idx):,} counties, parishes and boroughs with at least one shelter listed.</p>{groups}', "/counties/"))


GUIDES = {
    "/how-to-adopt-a-dog/": ("How to Adopt a Dog From a Shelter: Step-by-Step Guide", "How to adopt a dog from an animal shelter: what to bring, what shelters ask, meet-and-greets, fees and the first week home.",
        "How to adopt a dog from a shelter", """
<p class="lede">Adopting from a shelter is usually quicker and simpler than people expect. Here's how it typically works.</p>
<h2>1. Find shelters near you</h2><p><a href="/#find">Search by city or state</a>. Look at more than one: city and county shelters, humane societies and SPCAs all have different dogs.</p>
<h2>2. Browse adoptable dogs online</h2><p>Every shelter page links to the shelter's own adoptable animals. Read the notes: energy level, how the dog does with kids, cats and other dogs.</p>
<h2>3. Visit or apply</h2><p>Some shelters are walk-in; others want an online application first. Bring a photo ID. Renters may be asked for landlord approval.</p>
<h2>4. Meet the dog</h2><p>Staff will set up a meet-and-greet. If you have a dog at home, many shelters ask you to bring them so the two can meet. Ask about history, health and behavior.</p>
<h2>5. Pay the fee and take them home</h2><p>The fee usually includes spay or neuter, vaccines and a microchip. See <a href="/adoption-fees/">adoption fees</a> and watch for <a href="/fee-waived-adoption-events/">fee-waived events</a>.</p>
<h2>The first weeks home</h2><p>Give your dog a quiet space, a steady routine and time. Many trainers talk about the "3-3-3" pattern: about 3 days to decompress, 3 weeks to learn the routine and 3 months to feel at home.</p>
<h2>Not sure yet?</h2><p>Many shelters let you take a dog out for a day or host a sleepover first. <a href="SDO/">Find a dog day out program</a>.</p>"""),
    "/how-to-adopt-a-cat/": ("How to Adopt a Cat From a Shelter: A Simple Guide", "How to adopt a cat or kitten from an animal shelter: choosing a cat, bonded pairs, what to bring, fees and settling in.",
        "How to adopt a cat from a shelter", """
<p class="lede">Shelters and humane societies have cats of every age and personality. Here's how to find the right one.</p>
<h2>Kitten or adult?</h2><p>Kittens are fun and a lot of work. Adult cats' personalities are already known, so it's easier to find a match. Senior cats are often the calmest companions.</p>
<h2>Consider a bonded pair</h2><p>Shelters often have pairs that must be adopted together, and some offer reduced fees for two. Two cats keep each other company while you're out.</p>
<h2>Visit the cat room</h2><p>Spend time with a few cats. Ask staff which ones are shy, playful or good with kids and other pets. Some shelters run cat lounges or cat cafés you can visit.</p>
<h2>Apply and bring them home</h2><p>Bring a photo ID and a carrier. The fee usually includes spay or neuter, vaccines and a microchip.</p>
<h2>Settling in</h2><p>Start your cat in one quiet room with food, water, a litter box and a hiding spot, then open up the house over days or weeks. See the <a href="/adoption-checklist/">adoption checklist</a>.</p>"""),
    "/adoption-checklist/": ("Pet Adoption Checklist: What to Bring and What to Buy", "A shelter pet adoption checklist: what to bring to the shelter, what to have at home, and questions to ask before you adopt.",
        "Pet adoption checklist", """
<p class="lede">Print this or keep it on your phone.</p>
<h2>Bring to the shelter</h2><ul><li>Photo ID</li><li>Landlord's name and number, or proof you can have pets, if you rent</li><li>Your current pets' vet records, if the shelter asks</li><li>A leash and collar (dogs) or a carrier (cats)</li><li>Everyone in your household, if the shelter wants to meet them</li></ul>
<h2>Questions to ask</h2><ul><li>Why was this animal surrendered or found?</li><li>How do they do with kids, dogs and cats?</li><li>Any health issues or medications?</li><li>What vaccines and treatment have they had?</li><li>What does the fee include? Is there a return policy?</li></ul>
<h2>Have ready at home</h2><ul><li>Food (ask what the shelter feeds, and switch slowly)</li><li>Food and water bowls</li><li>Bed or crate (dogs); litter box, litter and scratching post (cats)</li><li>ID tag with your phone number</li><li>A few toys and chews</li><li>A local vet picked out (<a href="/find-a-vet/">find a vet near you</a>)</li></ul>"""),
    "/adoption-fees/": ("How Much Does It Cost to Adopt a Dog or Cat? Shelter Adoption Fees Explained", "What shelter adoption fees usually cover, why they vary, and how to find reduced-fee and fee-waived adoption events near you.",
        "How much does it cost to adopt a pet?", """
<p class="lede">Adoption fees are set by each shelter and vary with the animal's age and type, the shelter, and the time of year. Check the shelter's own website for its current fees.</p>
<h2>What the fee usually covers</h2><ul><li>Spay or neuter surgery</li><li>Age-appropriate vaccines</li><li>A microchip</li><li>Deworming and flea treatment</li><li>Sometimes a free first vet visit, a starter bag of food or a trial of pet insurance</li></ul>
<p>Paying for those services separately would usually cost far more than the adoption fee.</p>
<h2>Why fees differ</h2><p>Puppies and kittens often cost more than adults; seniors often cost less. City and county shelters may charge less than private humane societies. Some shelters add a local license fee.</p>
<h2>How to adopt for less</h2><p>Many shelters run <a href="/fee-waived-adoption-events/">fee-waived or reduced-fee events</a>, especially when they're full or around holidays. Our <a href="/events/">adoption events calendar</a> lists the ones we've found.</p>"""),
    "/questions-to-ask-before-adopting/": ("Questions to Ask Before Adopting a Dog or Cat From a Shelter", "The questions to ask a shelter before you adopt a dog or cat: history, health, behavior, fees, return policies and what to expect at home.",
        "Questions to ask before adopting", """
<p class="lede">Shelter staff and volunteers often know an animal well. A few good questions will tell you far more than a profile online.</p>
<h2>About their history</h2><ul><li>How did they come to the shelter: stray, surrendered or transferred?</li><li>If surrendered, what reason did the family give?</li><li>How long have they been here?</li><li>Have they been adopted and returned before? Why?</li></ul>
<h2>About health</h2><ul><li>Are they spayed or neutered, vaccinated and microchipped?</li><li>Any known medical conditions, medications or special diet?</li><li>When were they last seen by a vet? Can I get copies of their records?</li><li>Does the shelter offer a free first vet visit with a partner clinic?</li></ul>
<h2>About behavior</h2><ul><li>How do they do with children, other dogs and cats?</li><li>Are they house-trained or litter-trained?</li><li>How do they handle being alone, car rides, strangers and being handled?</li><li>What's their energy level, and how much exercise do they need?</li><li>Have they been in a foster home? What did the foster say?</li></ul>
<h2>About the adoption</h2><ul><li>What does the fee include?</li><li>Can my dog meet them first? Can the whole household visit?</li><li>Is there a trial period, foster-to-adopt option or return policy?</li><li>Who can I call with questions after I take them home?</li></ul>
<h2>Want more time together first?</h2><p>Many shelters let you take a dog out for the day or for a sleepover before you decide. <a href="SDO/">Find a dog day out program</a>. Then use our <a href="/adoption-checklist/">adoption checklist</a> to get ready.</p>"""),
    "/first-week-with-a-rescue-dog/": ("Your First Week With a Rescue Dog: A Day-by-Day Guide", "What to expect in your first week with a newly adopted shelter dog, and how to help them settle in: routines, decompression, house training and the first vet visit.",
        "Your first week with a rescue dog", """
<p class="lede">Most newly adopted dogs need time to decompress. A calm, predictable first week helps them trust you faster.</p>
<h2>Before they come home</h2><p>Set up a quiet spot with a bed or crate, water and a few toys. Block off anything you don't want chewed. Have food ready, ideally what the shelter has been feeding. See the <a href="/adoption-checklist/">adoption checklist</a>.</p>
<h2>Day 1</h2><p>Go straight home, take them out to the bathroom spot on a leash, then let them explore one or two rooms. Keep visitors away and the house quiet. Some dogs sleep a lot; some don't eat much at first. Both are common.</p>
<h2>Days 2 and 3</h2><p>Start a routine: meals, walks and bathroom breaks at the same times each day. Keep walks short and on leash, away from dog parks and crowds. Reward calm behavior and going potty outside.</p>
<h2>Days 4 to 7</h2><p>If they're settling, add short training sessions (sit, name, come), a little alone time so they learn you come back, and a few new places. Introduce other pets slowly and supervised.</p>
<h2>The first vet visit</h2><p>Book a check-up in the first week or two and bring the shelter's records. Some shelters include a free first visit with a partner vet. <a href="/find-a-vet/">Find a vet near you</a>.</p>
<h2>When to ask for help</h2><p>Call the shelter if you're worried about growling, snapping, not eating for more than a day or two, or anything else. Most shelters would rather help early, and many have free behavior help lines for adopters.</p>
<h2>The 3-3-3 pattern</h2><p>Many trainers describe about 3 days to decompress, 3 weeks to learn the routine and 3 months to feel at home. Every dog is different, so go at their pace.</p>"""),
    "/adopting-a-senior-dog/": ("Adopting a Senior Dog: What to Know Before You Bring One Home", "Why adopting a senior dog from a shelter can be a great fit, what to ask about health and care, and how to find older dogs and senior adoption discounts.",
        "Adopting a senior dog", """
<p class="lede">Older dogs often wait longest at shelters, yet many make calm, easy companions. Here's what to know.</p>
<h2>Why adopt an older dog?</h2><ul><li>Their size, energy and personality are already known.</li><li>Many are house-trained and know basic manners.</li><li>They usually need less exercise than a young dog.</li><li>Some shelters reduce or waive fees for seniors.</li></ul>
<h2>What counts as senior?</h2><p>It depends on size: large breeds are often considered seniors from about 6 or 7 years old, small dogs later. Ask the shelter how they estimate age.</p>
<h2>Questions to ask</h2><ul><li>Any known health conditions, medications or dental issues?</li><li>Can I see recent vet records or bloodwork?</li><li>How are their mobility, eyesight and hearing?</li><li>Does the shelter have a senior-for-senior or hospice foster program?</li></ul>
<h2>Budget for care</h2><p>Plan for regular check-ups, possible dental work and medications. Ask local vets about senior wellness plans. <a href="/find-a-vet/">Find a vet near you</a>.</p>
<h2>Making home comfortable</h2><p>A thick bed, rugs on slippery floors, a ramp or steps for the couch or car, and short, regular walks go a long way.</p>
<h2>Where to find senior dogs</h2><p><a href="/#find">Search shelters near you</a> and look at each shelter's adoptable dogs page; many let you filter by age. Watch our <a href="/events/">adoption events calendar</a> for reduced-fee events.</p>"""),
    "/fostering-vs-adopting/": ("Fostering vs. Adopting a Shelter Pet: Which Is Right for You?", "The difference between fostering and adopting a shelter dog or cat: commitment, costs, what shelters provide, and short-term options like day outs and sleepovers.",
        "Fostering vs. adopting", """
<p class="lede">Not ready for a lifetime commitment? Fostering, day outs and sleepovers let you help a shelter animal right now.</p>
<h2>Adopting</h2><p>You become the animal's permanent family and take on all care and costs. You pay an adoption fee, which usually covers spay or neuter, vaccines and a microchip. See <a href="/how-to-adopt-a-dog/">how to adopt a dog</a>.</p>
<h2>Fostering</h2><p>You care for a shelter animal at home for a set time, from a few days to a few months, until they're adopted. The shelter usually still owns the animal and often provides food, supplies and vet care. Ask your local shelter about their foster program; most have an application and a short orientation.</p>
<h2>Shorter options</h2><ul><li><b>Day outs and field trips:</b> take a shelter dog out for a few hours.</li><li><b>Sleepovers:</b> host a dog for a night or a weekend.</li><li><b>Foster-to-adopt:</b> some shelters let you foster first and adopt if it's a fit.</li></ul>
<p><a href="SDO/">Find day out and sleepover programs near you</a>.</p>
<h2>Which fits you?</h2><p>If you travel often, rent with restrictions or aren't sure about a long-term pet, fostering or day outs are a great way to help and learn. If you're ready for the long haul, adopt. Either way, you open up space at the shelter for another animal.</p>"""),
    "/adopting-a-dog-with-kids/": ("Adopting a Dog With Kids: How to Choose and Prepare", "How families with children can choose the right shelter dog, what to ask the shelter, how to introduce kids and dogs, and house rules that keep everyone safe.",
        "Adopting a dog with kids", """
<p class="lede">The right shelter dog can be a wonderful family member. A little planning makes the match safer and happier for everyone.</p>
<h2>Choosing a dog</h2><ul><li>Ask staff which dogs have lived with or met children, and how it went.</li><li>Look for a dog who's relaxed with handling, noise and busy rooms.</li><li>Consider energy level: a calm adult dog can be easier with young kids than a puppy.</li><li>Ask about foster notes; fosters often know how a dog does at home with kids.</li></ul>
<h2>Bring the family</h2><p>Many shelters ask that everyone in the household meet the dog before adopting. Keep the first meeting calm: let the dog approach, and have kids stand still and offer a hand to sniff.</p>
<h2>House rules for kids</h2><ul><li>Leave the dog alone while eating, sleeping or chewing.</li><li>No hugging, climbing on or chasing the dog.</li><li>Always ask an adult before playing.</li><li>Give the dog a safe space, like a crate or bed, that kids stay out of.</li></ul>
<h2>Supervise early on</h2><p>Watch kids and the dog together for the first weeks, especially with young children. Learn the signs a dog needs space: lip licking, yawning, turning away, stiffening or growling.</p>
<h2>Next steps</h2><p>Read <a href="/questions-to-ask-before-adopting/">questions to ask before adopting</a> and our guide to <a href="/first-week-with-a-rescue-dog/">your first week with a rescue dog</a>.</p>"""),
    "/adopt-a-shelter-pet/": ("Adopt a Shelter Pet: How to Find and Adopt a Dog or Cat Near You", "Want to adopt a shelter pet? Find animal shelters near you, see their adoptable dogs and cats, and learn what adoption costs, what to bring and how long it takes.",
        "Adopt a shelter pet", """
<p class="lede">Ready to adopt a shelter pet? Start with the shelters closest to you. Each one has different dogs and cats, and new animals arrive every week.</p>
<h2>1. Find the shelters near you</h2><p><a href="/#find">Search by city or state</a>, or browse <a href="/counties/">shelters by county</a>. Check city and county shelters as well as humane societies and SPCAs: they are separate organizations with separate animals.</p>
<h2>2. See who is available</h2><p>Every shelter page here links to that shelter's own list of adoptable pets, which is the most up-to-date place to look. Shelter pets can be adopted within a day or two, so check back often.</p>
<h2>3. Visit, or apply online</h2><p>Many shelters let you walk in during adoption hours; some ask for an application first. Bring a photo ID and, if you rent, your landlord's pet policy. Call ahead to confirm hours, since they change.</p>
<h2>4. Meet the pet</h2><p>Spend time with the animal in a quiet room or yard. Ask staff about energy level, health, and how the pet does with children, dogs and cats. Our list of <a href="/questions-to-ask-before-adopting/">questions to ask before adopting</a> helps.</p>
<h2>5. Pay the fee and go home</h2><p>The adoption fee usually covers spay or neuter, vaccines and a microchip. See <a href="/adoption-fees/">what adoption fees cover</a>, and watch for <a href="/fee-waived-adoption-events/">fee-waived adoption events</a>.</p>
<h2>What kind of shelter pet?</h2><ul><li><a href="/how-to-adopt-a-dog/">How to adopt a dog</a> and <a href="/puppy-adoption/">puppy adoption</a></li><li><a href="/how-to-adopt-a-cat/">How to adopt a cat</a> and <a href="/kitten-adoption/">kitten adoption</a></li><li><a href="/adopting-a-senior-dog/">Adopting a senior dog</a></li><li><a href="/adopting-a-dog-with-kids/">Adopting a dog with kids</a></li></ul>
<h2>Adoption events this week</h2><p>Shelters hold adoption events at pet stores, parks and community fairs, often with reduced fees. See <a href="/events/this-weekend/">events this weekend</a> or the full <a href="/events/">adoption events calendar</a>.</p>
<h2>Not ready to adopt yet?</h2><p>You can still help a shelter pet. Read <a href="/fostering-vs-adopting/">fostering vs. adopting</a>, or <a href="SDO/">take a shelter dog out for the day</a>.</p>
<h2>How do I adopt a shelter animal?</h2><p>Find a shelter, look at its adoptable animals online, visit or apply, meet the animal, then pay the fee and sign the adoption contract. Many shelters finish the whole thing in one visit.</p>
<h2>I want to adopt a shelter dog or cat. Where do I look?</h2><p>See <a href="/dogs-for-adoption/">dogs for adoption near you</a> and <a href="/cats-for-adoption/">cats for adoption near you</a>, or go to your nearest <a href="/adoption-centers-near-me/">pet adoption center</a>.</p>
<h2>Before you bring your pet home</h2><p>Use the <a href="/adoption-checklist/">adoption checklist</a> to get supplies ready, and <a href="/find-a-vet/">find a vet near you</a> for a first check-up.</p>"""),
    "/help-shelter-animals/": ("How to Help Shelter Animals: 9 Ways to Help a Shelter Pet", "Nine ways to help a shelter dog or cat, with or without adopting: day outs, fostering, volunteering, donating supplies, sharing pets online and more.",
        "How to help shelter animals", """
<p class="lede">You do not have to adopt to help a shelter pet. Shelters need people for an afternoon, a weekend or a few weeks, and every bit of help gets an animal closer to a home.</p>
<h2>1. Adopt</h2><p>The most direct way to help a shelter animal is to give one a home. Start with <a href="/adopt-a-shelter-pet/">how to adopt a shelter pet</a>.</p>
<h2>2. Take a shelter dog out for the day</h2><p>Many shelters let you take a dog for a walk, a hike or a few hours away from the kennel. It lowers the dog's stress and helps the shelter learn what the dog is like outside. <a href="SDO/">Find a day out program near you</a>.</p>
<h2>3. Host a sleepover</h2><p>A night or a weekend in a home gives a dog real rest, and your notes and photos help it get adopted.</p>
<h2>4. Foster</h2><p>Foster homes care for kittens, puppies, and animals recovering from illness until they are ready for adoption. The shelter usually provides food and vet care. Read <a href="/fostering-vs-adopting/">fostering vs. adopting</a>.</p>
<h2>5. Volunteer</h2><p>Shelters need dog walkers, cat socializers, laundry and dish help, drivers and people to staff adoption events. Call your local shelter and ask about volunteer orientation.</p>
<h2>6. Donate supplies</h2><p>Towels, blankets, unopened food, cat litter and cleaning supplies are always needed. Check the shelter's wish list first.</p>
<h2>7. Donate money</h2><p>Give directly to your local shelter. Small monthly gifts help most because shelters can plan around them.</p>
<h2>8. Share adoptable pets</h2><p>Share a shelter's posts, especially for animals that have waited longest. A single share often reaches the person who adopts.</p>
<h2>9. Go to an adoption event</h2><p>Bring a friend who is thinking about a pet. See <a href="/events/this-weekend/">adoption events this weekend</a>.</p>
<h2>Find your local shelter</h2><p><a href="/#find">Search by city or state</a> or browse <a href="/counties/">shelters by county</a>, then call and ask what they need most this month.</p>"""),
    # Added Dec 18 2026 on Ward's say ("yes" to one veterans page on ShelterAdoption, an exception to the site hold).
    # Every fact below comes from the organization's own website, read Dec 18 2026. Re-check them in the quarterly sweep.
    "/pet-adoption-for-veterans/": ("Pet Adoption for Veterans: Discounts and Dog Programs", "How military veterans can adopt a shelter dog or cat for less, get a service dog at no cost, or volunteer with shelter dogs. Who qualifies and how to apply.",
        "Pet adoption for veterans", """
<p class="lede">If you served, there is real help for bringing a dog or cat home. It comes in three kinds, and they are easy to mix up: help adopting a companion pet, trained service dogs, and ways to spend time with shelter dogs without adopting. Details below are from each program's own website as of December 2026.</p>
<h2>1. Adopting a companion pet: Pets for Patriots</h2>
<p><a href="https://www.petsforpatriots.org/veterans/" rel="noopener">Pets for Patriots</a> is a national nonprofit that helps veterans adopt dogs and cats from its partner shelters and rescues. You join first, then adopt.</p>
<ul><li><b>Who can join:</b> veterans with at least 190 days of military service (basic and active duty training do not count), from WWII to those serving now. If you have separated, the discharge must be honorable. One person per household, and you must live within 40 driving miles of a partner shelter.</li>
<li><b>Which pets:</b> a dog or cat at least 2 years old, one with special needs, one that has been homeless 6 months or more, or a dog of 40 pounds or more. These are the animals shelters find hardest to place.</li>
<li><b>What you get:</b> a discount or special from the partner shelter, a $200 pet retailer gift card for food and supplies, discounts from partner veterinarians, and member savings on pet food, supplies and pet insurance.</li>
<li><b>How to apply:</b> fill in the <a href="https://www.petsforpatriots.org/veterans/pre-qual-application/" rel="noopener">online application</a> (about 5 minutes), send proof of service when asked, and wait for your approval email before you adopt. Check the <a href="https://www.petsforpatriots.org/veterans/program-map/" rel="noopener">partner map</a> for shelters near you.</li></ul>
<p>Pets adopted this way are companions. Pets for Patriots says plainly that it does not provide or train service animals.</p>
<h2>2. Ask your local shelter about a veteran discount</h2>
<p>Many shelters run their own deal, with or without a national partner. Seminole County Animal Services in Florida, for example, <a href="https://www.seminolecountyfl.gov/departments-services/county-managers-office/animal-services/pets-for-patriots.stml" rel="noopener">offers free adoption</a> to veterans who adopt an eligible dog or cat through Pets for Patriots. Others waive or cut fees around Veterans Day and Memorial Day. <a href="/#find">Find shelters near you</a>, then call and ask: "Do you have a veteran or military discount?" Bring your military ID or DD-214. Also see <a href="/adoption-fees/">what adoption usually costs</a> and <a href="/fee-waived-adoption-events/">fee-waived adoption events</a>.</p>
<h2>3. Service dogs for veterans: K9s For Warriors</h2>
<p>A service dog is trained to do specific tasks for a disability; it is not the same as a pet. <a href="https://k9sforwarriors.org/warrior-journey/" rel="noopener">K9s For Warriors</a> trains service dogs, many of them rescued from shelters, for veterans of all eras with a verified clinical diagnosis of service-connected PTSD, traumatic brain injury or military sexual trauma. It does not have to be combat-related.</p>
<ul><li><b>Cost:</b> the dog and training are free to the veteran. The only cost it names is travel to and from training.</li>
<li><b>Training:</b> about three weeks living on campus with your dog, at its headquarters in Ponte Vedra, Florida, or its Warrior Ranch in Helotes, Texas. Housing and meals are included.</li>
<li><b>The wait:</b> the organization gives a waiting period of 18 to 24 months, so apply early at <a href="https://apply.k9sforwarriors.org" rel="noopener">apply.k9sforwarriors.org</a>.</li></ul>
<p>K9s For Warriors says it has rescued more than 2,500 dogs from 31 states since 2011.</p>
<h2>4. Not ready to adopt? Spend a day with a shelter dog</h2>
<p>Some shelters have programs built for veterans. Fort Worth Animal Care &amp; Control runs <a href="https://www.fortworthtexas.gov/departments/code-compliance/animals/paws-for-patriots" rel="noopener">P.A.W.S. for Patriots</a>, where veterans and active service members train and socialize shelter dogs, foster, and get them ready for adoption. And hundreds of shelters let anyone take a dog out for a hike, a pup cup or a sleepover. <a href="SDO/">Find a dog day out program near you</a>, or read about <a href="/fostering-vs-adopting/">fostering versus adopting</a>.</p>
<h2>Before you choose</h2>
<p>Think about your housing, your schedule and your budget for food and vet care, the same as any adopter would. The <a href="/questions-to-ask-before-adopting/">questions to ask before adopting</a> and the <a href="/adoption-checklist/">adoption checklist</a> will help. An adult dog whose personality is already known is often the easiest match; see <a href="/adopting-a-senior-dog/">adopting a senior dog</a>.</p>
<p><small>Programs change their rules. Confirm the details on each organization's own site before you apply. ShelterAdoption is not connected to these programs.</small></p>"""),
}


def build_shop():
    import shop
    title, desc, body = shop.shop_page("adopt", BRAND)
    write("/shop/", page(f"{title} | {BRAND}", desc, body, "/shop/", crumbs_ld([("Home", "/"), ("Shop", "/shop/")])))


def build_guides():
    for path, (title, desc, h1, html_) in GUIDES.items():
        ic = {"/how-to-adopt-a-dog/": "puppy", "/pet-adoption-for-veterans/": "puppy", "/how-to-adopt-a-cat/": "kitten", "/adoption-checklist/": "checklist", "/adoption-fees/": "home", "/questions-to-ask-before-adopting/": "checklist", "/first-week-with-a-rescue-dog/": "puppy", "/adopting-a-senior-dog/": "puppy", "/fostering-vs-adopting/": "home", "/adopting-a-dog-with-kids/": "puppy"}.get(path, "home")
        body = f'<div class="crumbs"><a href="/">Home</a> / {esc(h1)}</div><img class="guide-ic" src="/assets/art/{ic}.svg" alt="" width="72" height="72"><h1>{esc(h1)}</h1><div class="prose">{html_.replace("SDO/", SDO + "/")}</div><p><a class="btn" href="/#find">Find a shelter near you</a></p>'
        write(path, page(f"{title} | {BRAND}", desc, body, path, crumbs_ld([("Home", "/"), (h1, path)])))


KEYWORD_PAGES = {
    "/puppy-adoption/": dict(icon="puppy",
        title="Puppy Adoption Near Me: Shelters With Puppies in Every State",
        desc="Adopt a puppy from a shelter near you. {n:,} animal shelters, humane societies and SPCAs that adopt out puppies, in every state, plus puppy adoption events.",
        h1="Puppy adoption near you", match=lambda r: "Dogs" in (r.get("animals") or "Dogs"),
        intro="Shelters and humane societies take in puppies year-round, with the most in spring and summer. Puppies at shelters are usually vaccinated, microchipped and spayed or neutered before they go home, and the adoption fee covers it. Puppies go fast, so check each shelter's adoptable animals page often.",
        faqs=[("Where can I adopt a puppy near me?", "From city and county animal shelters, humane societies and SPCAs. Pick your state below; every shelter links to its own adoptable dogs page, where puppies are listed."),
              ("Is it cheaper to adopt a puppy from a shelter?", "Usually. Shelter fees for puppies are often higher than for adult dogs, but they include spay or neuter, vaccines and a microchip, which cost far more separately."),
              ("How do I get a puppy before someone else does?", "Check the shelter's site daily, apply early (many shelters let you apply before you visit), and watch for adoption events.")]),
    "/kitten-adoption/": dict(icon="kitten",
        title="Kitten Adoption Near Me: Shelters With Kittens in Every State",
        desc="Adopt a kitten from a shelter near you. {n:,} animal shelters, humane societies and SPCAs that adopt out kittens and cats, in every state.",
        h1="Kitten adoption near you", match=lambda r: "Cats" in (r.get("animals") or "Cats"),
        intro="Kitten season runs from spring through fall, when shelters are full of kittens needing homes. Many shelters offer two-kitten discounts, since kittens adopted in pairs keep each other company and learn good manners from each other.",
        faqs=[("Where can I adopt a kitten near me?", "From animal shelters, humane societies, SPCAs and cat rescues with adoption centers. Choose your state below and open the shelter's adoptable cats page."),
              ("How old does a kitten have to be to be adopted?", "Shelters usually adopt out kittens at about 8 weeks old and 2 pounds, once they're old enough to be spayed or neutered."),
              ("Should I adopt two kittens?", "Many shelters encourage it and some discount the second kitten. Two kittens play with each other and are often easier than one.")]),
    "/humane-society-near-me/": dict(
        title="Humane Society Near Me: Humane Societies & SPCAs in Every State",
        desc="Find a humane society or SPCA near you. {n:,} humane societies and SPCAs listed by state, with links to their adoptable pets and adoption events.",
        h1="Humane societies and SPCAs near you", match=lambda r: bool(re.search(r"humane|spca|s\.p\.c\.a", r["org"], re.I)),
        intro="Humane societies and SPCAs are usually independent local nonprofits, despite the shared names: the Humane Society of the United States and the ASPCA don't run local shelters. Most local humane societies run an adoption center, low-cost vet care and volunteer programs.",
        faqs=[("Is the humane society the same as the SPCA?", "No. Both names are used by many separate local nonprofits. Each one is run on its own, with its own fees and rules."),
              ("Is the humane society the same as animal control?", "Usually not. Animal control is a city or county service that takes in strays; humane societies are nonprofits, though some run the local shelter under contract."),
              ("How do I adopt from the humane society?", "Look at the adoptable animals on its website, then visit or apply. Bring a photo ID; the fee usually covers spay or neuter, vaccines and a microchip.")]),
    "/animal-control-near-me/": dict(
        title="Animal Control & County Animal Shelters Near Me (Adopt a Pet)",
        desc="Find animal control and county or city animal shelters near you. {n:,} government animal services listed by state, most of which adopt out dogs and cats.",
        h1="Animal control and county animal shelters near you", match=lambda r: bool(re.search(r"animal control|animal services|animal care|county|city of|municipal|parish|police", r["org"], re.I)),
        intro="Animal control is run by a city, county or parish. It takes in stray and surrendered animals, and most animal control shelters also adopt pets out, often for lower fees than private shelters. For emergencies involving a dangerous animal, call 911 or your local non-emergency police number.",
        faqs=[("Can you adopt from animal control?", "Yes, most city and county animal services shelters adopt out dogs and cats. Each one below links to its own site."),
              ("What does animal control do?", "Animal control picks up strays, investigates bites and cruelty reports, enforces local pet laws and runs the public shelter in many areas."),
              ("My pet is lost. Where should I look?", "Check your county or city animal shelter first, in person if you can, plus nearby humane societies. Shelters keep strays only a few days before they can be adopted out.")]),
    "/rescue-dogs-near-me/": dict(icon="puppy",
        title="Rescue Dogs Near Me: Adopt a Rescue Dog From a Shelter",
        desc="Adopt a rescue dog near you. {n:,} shelters, humane societies and rescues with adoption centers in every state, plus dog adoption events.",
        h1="Rescue dogs near you", match=lambda r: "Dogs" in (r.get("animals") or "Dogs"),
        intro="Every shelter dog is a rescue dog. City and county shelters, humane societies and rescue groups with adoption centers all have dogs of every age and size, and many know each dog's personality well from staff and volunteer notes.",
        faqs=[("Where can I find rescue dogs near me?", "Choose your state below. Each shelter links to its own adoptable dogs page, updated daily."),
              ("Can I take a rescue dog out before adopting?", "Often, yes. Many shelters let you take a dog out for a day or a sleepover. Our sister site ShelterDayOut lists those programs."),
              ("What should I bring to adopt a rescue dog?", "A photo ID, a leash and collar, and, if you rent, your landlord's approval. See our adoption checklist.")]),
}


def build_keyword_pages(rows):
    for path, k in KEYWORD_PAGES.items():
        lst = [r for r in rows if k["match"](r)]
        by = {}
        for r in lst:
            by.setdefault(r["state"], []).append(r)
        states_html = "".join(
            f'<h2 id="{s}">{STATES[s]} <span class="animal">({len(by[s])})</span></h2><ul class="cols">' + "".join(f'<li><a href="/shelters/{r["slug"]}/">{esc(r["org"])}</a> &middot; {esc(r["city"])}</li>' for r in sorted(by[s], key=lambda r: (r["city"], r["org"]))) + f'</ul><p><a href="/states/{slugify(STATES[s])}/">All shelters in {STATES[s]}</a></p>'
            for s in sorted(by, key=lambda k_: STATES[k_]))
        jump = " ".join(f'<a href="#{s}">{STATES[s]}</a>' for s in sorted(by, key=lambda k_: STATES[k_]))
        faq_html, faq_ld = faq_block(k["faqs"])
        body = f"""<div class="crumbs"><a href="/">Home</a> / {esc(k['h1'])}</div>
<img class="guide-ic" src="/assets/art/{k.get('icon', 'home')}.svg" alt="" width="72" height="72"><h1>{esc(k['h1'])}</h1>
<div class="prose"><p class="lede">{esc(k['intro'])}</p></div>
<p class="animal">{len(lst):,} shelters in {len(by)} states and DC. Jump to a state: </p><p class="citylinks">{jump}</p>
<h2>Questions people ask</h2>
{faq_html}
{states_html}"""
        write(path, page(f"{k['title']} | {BRAND}", k["desc"].format(n=len(lst)), body, path, faq_ld + crumbs_ld([("Home", "/"), (k["h1"], path)])))


# Search-phrase pages (Dec 1 2026). Each answers one way people phrase the search, with its own text and
# questions, and sends people to the state pages. They do not repeat the full shelter list.
INTENT_PAGES = {
    "/dogs-for-adoption/": dict(icon="puppy", animal="Dogs",
        title="Dogs for Adoption Near Me: Find a Dog to Adopt at a Shelter",
        desc="Find a dog to adopt near you. Browse {n:,} animal shelters and humane societies by state, open each shelter's adoptable dogs page, and see dog adoption events.",
        h1="Dogs for adoption near you", link="Dogs for adoption in {st}",
        intro="Looking for a dog to adopt? The dogs available today are listed on each shelter's own website, and those lists change daily. Pick your state to see every shelter near you, then open its adoptable dogs page.",
        steps=[("Pick your state", "Each state page lists every shelter by city."),
               ("Open the shelter's adoptable dogs", "Every shelter page links straight to the dogs it has right now."),
               ("Look at more than one shelter", "City shelters, county shelters and humane societies all have different dogs. Small dogs and puppies go fastest."),
               ("Visit or apply", "Bring a photo ID. Many shelters let you meet a dog the same day.")],
        faqs=[("How do I find a dog to adopt near me?", "Choose your state below, pick a shelter in or near your city, and open its adoptable dogs page. Check two or three shelters, since each has different dogs."),
              ("I want to adopt a shelter dog. Where do I start?", "Start with the shelters closest to you, look at their dogs online, then visit during adoption hours. Our guide on how to adopt a dog walks through each step."),
              ("How do I find small dogs for adoption?", "Small dogs are adopted quickly. Check shelter websites daily, ask to be put on a waiting list, and go to adoption events."),
              ("Can I spend time with a dog before adopting?", "Often, yes. Many shelters offer day outs and sleepovers; our sister site ShelterDayOut lists them.")]),
    "/cats-for-adoption/": dict(icon="kitten", animal="Cats",
        title="Cats for Adoption Near Me: Find a Cat to Adopt at a Shelter",
        desc="Find a cat to adopt near you. Browse {n:,} animal shelters, humane societies and cat adoption centers by state and open each shelter's adoptable cats page.",
        h1="Cats for adoption near you", link="Cats for adoption in {st}",
        intro="Looking for a cat to adopt? Shelters have cats of every age all year, and the most kittens from spring through fall. Pick your state to see the shelters near you, then open each one's adoptable cats page.",
        steps=[("Pick your state", "Each state page lists every shelter by city."),
               ("Open the shelter's adoptable cats", "Every shelter page links to the cats it has right now."),
               ("Ask about personality", "Staff and volunteers know which cats are lap cats, which are shy and which get along with dogs or other cats."),
               ("Bring a carrier", "You will need one to take your cat home. Some shelters sell cardboard carriers.")],
        faqs=[("How do I find a cat to adopt near me?", "Choose your state below, pick a shelter near you and open its adoptable cats page."),
              ("I want to adopt a shelter cat. What do I need?", "A photo ID, a carrier and the adoption fee, which usually covers spay or neuter, vaccines and a microchip. See how to adopt a cat."),
              ("Should I adopt an adult cat or a kitten?", "Adult cats are calmer and their personality is already known. Kittens need more time and do best in pairs."),
              ("Are there cats in foster homes I can adopt?", "Yes. Many shelters keep cats and kittens in foster homes and show them on the same adoptable cats page.")]),
    "/rescue-cats-near-me/": dict(icon="kitten", animal="Cats",
        title="Rescue Cats Near Me: Rescue a Cat From a Shelter",
        desc="Rescue a cat near you. Find {n:,} shelters, humane societies and cat adoption centers by state, with links to their rescue cats and kittens.",
        h1="Rescue cats near you", link="Rescue cats in {st}",
        intro="Every shelter cat is a rescue cat: a stray, a cat whose owner could not keep it, or a kitten born outdoors. When you rescue a cat from a shelter you also open a space for the next one.",
        steps=[("Find shelters in your state", "Use the list below."),
               ("See the rescue cats waiting now", "Each shelter page links to its adoptable cats."),
               ("Consider the cats others pass by", "Adult, senior, black and shy cats wait the longest and make wonderful pets."),
               ("Go slowly at home", "Give a rescue cat one quiet room for the first few days.")],
        faqs=[("How do I rescue a shelter cat?", "Rescuing a shelter cat means adopting it. Find a shelter below, look at its cats, then visit or apply."),
              ("What is the difference between a rescue and a shelter?", "A shelter has a building you can visit and is often run by a city, county or humane society. A rescue group is usually volunteers who keep animals in foster homes."),
              ("How much does it cost to rescue a cat?", "Fees vary by shelter and are often lower for adult cats. See our guide to adoption fees."),
              ("Can I foster a cat instead?", "Yes. Most shelters need cat and kitten foster homes. See fostering vs. adopting.")]),
    "/adoption-centers-near-me/": dict(icon="home", animal=None,
        title="Pet Adoption Centers Near Me: Find an Animal Adoption Center",
        desc="Find a pet adoption center near you. {n:,} animal shelters, humane societies and SPCAs with adoption centers, listed by state with hours, phone and adoptable pets.",
        h1="Pet adoption centers near you", link="Adoption centers in {st}",
        intro="A pet adoption center is the part of a shelter or humane society where you meet animals that are ready to go home. Some are inside the shelter, and some are separate storefronts or inside pet stores.",
        steps=[("Pick your state", "Each state page lists adoption centers and shelters by city."),
               ("Check hours before you go", "Adoption hours are often shorter than office hours, and some centers need an appointment."),
               ("Meet the animals", "Staff can bring a dog to a yard or a cat to a quiet room."),
               ("Adopt the same day", "Many adoption centers send pets home the day you visit.")],
        faqs=[("Where is the nearest pet adoption center?", "Choose your state below and look for your city or county. Each listing shows the address, phone and a link to adoptable pets."),
              ("Is an adoption center the same as an animal shelter?", "Usually it is the public adoption area of a shelter or humane society. A few organizations run adoption centers in a separate building."),
              ("Do I need an appointment?", "It depends on the shelter. Call or check its website first; we show the phone number on each shelter page."),
              ("Do pet stores have adoption centers?", "Some pet stores host shelter cats and weekend adoption events. See our adoption events calendar.")]),
}


def build_intent_pages(rows):
    for path, k in INTENT_PAGES.items():
        lst = [r for r in rows if not k["animal"] or k["animal"] in (r.get("animals") or k["animal"])]
        by = {}
        for r in lst:
            by.setdefault(r["state"], []).append(r)
        states_html = '<ul class="cols">' + "".join(
            f'<li><a href="/states/{slugify(STATES[s])}/">{esc(k["link"].format(st=STATES[s]))}</a> <span class="animal">({len(by[s])} shelters)</span></li>'
            for s in sorted(by, key=lambda k_: STATES[k_])) + "</ul>"
        steps = "".join(f"<h3>{i}. {esc(t)}</h3><p>{esc(x)}</p>" for i, (t, x) in enumerate(k["steps"], 1))
        faq_html, faq_ld = faq_block(k["faqs"])
        body = f"""<div class="crumbs"><a href="/">Home</a> / {esc(k['h1'])}</div>
<img class="guide-ic" src="/assets/art/{k['icon']}.svg" alt="" width="72" height="72"><h1>{esc(k['h1'])}</h1>
<div class="prose"><p class="lede">{esc(k['intro'])}</p>
<p><a class="btn" href="/#find">Search shelters by city</a></p>
<h2>How it works</h2>{steps}</div>
<h2>Choose your state</h2><p class="animal">{len(lst):,} shelters in {len(by)} states and DC.</p>
{states_html}
<h2>Questions people ask</h2>
{faq_html}
<div class="prose"><h2>More help</h2><p><a href="/adopt-a-shelter-pet/">How to adopt a shelter pet</a> &middot; <a href="/how-to-adopt-a-dog/">How to adopt a dog</a> &middot; <a href="/how-to-adopt-a-cat/">How to adopt a cat</a> &middot; <a href="/adoption-fees/">Adoption fees</a> &middot; <a href="/events/">Adoption events</a> &middot; <a href="/help-shelter-animals/">Ways to help shelter animals</a></p></div>"""
        write(path, page(f"{k['title']} | {BRAND}", k["desc"].format(n=len(lst)), body, path, faq_ld + crumbs_ld([("Home", "/"), (k["h1"], path)])))


def build_static(rows):
    write("/about/", page(f"About | {BRAND}", f"{BRAND} is a free nationwide directory of animal shelters, run by the nonprofit Charity Good.",
        f"""<h1>About {BRAND}</h1><div class="prose">
<p class="lede">{BRAND} helps people find animal shelters and adopt. We list {len(rows):,} shelters, humane societies and SPCAs across the country, link to each shelter's own adoptable animals, and gather upcoming adoption events.</p>
<p>We check every state each month: shelters' own websites, government shelter lists and OpenStreetMap. We don't copy pet listings, because shelters update them daily; we send you straight to the source.</p>
<p>{BRAND} is a program of <a href="https://charitygood.org">Charity Good</a>, a nonprofit, and the sister site of <a href="{SDO}/">ShelterDayOut</a>, the directory of shelter day-out and sleepover programs. It's free for adopters and shelters.</p>
<p>Questions or corrections: <a href="mailto:{CONTACT}">{CONTACT}</a>. Run a shelter? <a href="{SDO}/for-shelters/">Update your listing</a>.</p></div>""", "/about/"))
    write("/terms/", page(f"Terms of Use | {BRAND}", f"Terms of use for {BRAND}.", sdo.legal_terms(BRAND, "adopt", CONTACT, SDO), "/terms/"))
    write("/privacy/", page(f"Privacy Policy | {BRAND}", f"Privacy policy for {BRAND}.", sdo.legal_privacy(BRAND, "adopt", CONTACT, SDO), "/privacy/"))
    write("/404.html", page(f"Page not found | {BRAND}", "Page not found.",
        '<h1>Page not found</h1><p class="lede">That page doesn\'t exist or has moved.</p><p><a class="btn" href="/">Find a shelter</a></p>', "/404.html", canonical=False))


def build_assets():
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "site.css").write_text(CSS.strip() + "\n")
    og = ROOT / "src" / "art" / "og_adopt.png"
    if og.exists():
        shutil.copy(og, DIST / "assets" / "og.png")
    shutil.copytree(ROOT / "src" / "api", DIST / "api", dirs_exist_ok=True)
    sdo.write_places(DIST)
    (DIST / "assets" / "art").mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "src" / "art_adopt").glob("*.svg"):
        shutil.copy(f, DIST / "assets" / "art" / f.name)
    (DIST / "favicon.svg").write_text(LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" '))
    (DIST / "robots.txt").write_text(f"# Bulk copying or scraping of this site is not allowed without written permission: {SITE}/terms/#no-scraping\n# Search engines that follow these rules are welcome.\nUser-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {SITE}/sitemap.xml\n")
    (DIST / ".htaccess").write_text(
        "ErrorDocument 404 /404.html\nOptions -Indexes\n"
        "<IfModule mod_rewrite.c>\nRewriteEngine On\nRewriteCond %{HTTPS} off\nRewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]\n"
        "RewriteCond %{HTTP_HOST} ^www\\.(.+)$ [NC]\nRewriteRule ^ https://%1%{REQUEST_URI} [L,R=301]\n</IfModule>\n")


def build_sitemap():
    return sdo.split_sitemaps(DIST, SITE, "adopt")


def main(rows=None):
    if rows is None:
        sdo.remember_lastmod(DIST, "adopt")
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    if rows is None:
        rows, _ = sdo.load()
    build_assets()
    evs = build_home(rows)
    build_states(rows)
    build_shelters(rows)
    build_events(rows)
    build_cities(rows)
    build_counties(rows)
    build_guides()
    build_shop()
    build_keyword_pages(rows)
    build_intent_pages(rows)
    n_resc = rescues.build(sys.modules[__name__], rows)
    build_static(rows)
    sdo.build_vets(DIST, page, write, BRAND, crumbs_ld, f"{SDO}/suggest/")
    me = sys.modules[__name__]
    seo.build_guides_hub(me, [(p, g[2][0].upper() + g[2][1:], g[1]) for p, g in GUIDES.items()] + [("/fee-waived-adoption-events/", "Fee-waived adoption events", "Upcoming free and reduced-fee adoption events at shelters nationwide.")],
        [("/events/", "Adoption events calendar", "Upcoming adoption days and open houses, by month and state."),
         ("/puppy-adoption/", "Puppy adoption", "Shelters with puppies in every state."),
         ("/kitten-adoption/", "Kitten adoption", "Shelters with kittens in every state."),
         ("/find-a-vet/", "Find a vet", "Vet clinics near you for your new pet's first check-up."),
         ("https://shelterdayout.com/guides/", "Dog day out guides", "Not ready to adopt? Take a shelter dog out for the day or a sleepover.")],
        "Pet adoption guides", "Step-by-step help with adopting a dog or cat from a shelter: what to ask, what it costs, and the first week home.")
    seo.build_badge_page(me, "/badge/", '<a href="/">Home</a> / Website badge', "/shelters/", "Adopt from us on", "ShelterAdoption", "#2a9d8f",
        "A free ShelterAdoption badge for your website", "Listed on ShelterAdoption? Add this badge to your shelter's website so people can find your adoption events, hours and adoptable pets in one place.")
    seo.write_og(DIST, OG, BRAND, "shelteradoption.com", "#2a9d8f")
    seo.write_social(DIST, rows, "https://shelteradoption.com", "/shelters/", "adopt")
    build_sitemap()
    n = sum(1 for _ in DIST.rglob("*.html"))
    print(f"ShelterAdoption: {len(rows)} shelters, {n_resc} rescue groups, {len(evs)} events, {n} pages into {DIST}")


if __name__ == "__main__":
    main()
