#!/usr/bin/env python3
"""Standalone rescue-group directory (its own domain, nothing shared with the shelter sites' pages).

Reads data/rescues/<ST>.json + registries.json and writes dist_rescue/. The brand and domain are settings in
data/rescue_site.json so the site can be built before the domain is chosen. Built complete, then the structure
stays frozen: after launch only listings data and one or two guides a month change.

    python3 rescue_site.py          build dist_rescue/
"""
import hashlib, html, json, math, os, re, shutil, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "rescues"
DIST = ROOT / "dist_rescue"
CFG = {"brand": "PetRescueNearMe", "domain": "petrescuenearme.com", "email": "", "owner": "AltMountain LLC", "owner_url": "https://altmountain.com",
       "owner_line": "a Colorado limited liability company"}
_cfg = ROOT / "data" / "rescue_site.json"
if _cfg.exists():
    CFG.update(json.loads(_cfg.read_text()))
BRAND, SITE = CFG["brand"], "https://" + CFG["domain"]
EMAIL = CFG["email"] or "hello@" + CFG["domain"]
TODAY = date.today().isoformat()
DONATE = CFG.get("donate_url") or ""   # no donation link since Dec 24 2026 (the sites are no longer presented as Charity Good programs)
# Cookie-free visit and click counter, same design as the shelter sites: page views, plus clicks out to a rescue's site, phone or email.
TRACK = ("<script>(function(){try{var d={p:location.pathname,r:document.referrer,w:innerWidth},post=function(o){var b=JSON.stringify(o);"
         "if(navigator.sendBeacon)navigator.sendBeacon('/api/hit.php',new Blob([b],{type:'application/json'}));else fetch('/api/hit.php',{method:'POST',body:b,keepalive:true})},"
         "s=function(e){d.e=e;post(d)};s(0);document.addEventListener('click',function(v){var a=v.target&&v.target.closest?v.target.closest('a[href]'):null;if(!a)return;var h=a.href||'';"
         "if(/^(mailto|tel):/i.test(h)||(a.host&&a.host!==location.host))post({p:location.pathname,o:h.slice(0,300),w:innerWidth})},true);"
         "var ev=['scroll','click','touchstart','keydown','mousemove'],once=function(){s(1);ev.forEach(function(t){removeEventListener(t,once,true)})};"
         "ev.forEach(function(t){addEventListener(t,once,{capture:true,passive:true})})}catch(e){}})();</script>")
IMPACT = ('<p id="impact" hidden class="impact">' + "🐾 Impact from all our sites: <b id=\"impact-n\"></b> people used them to reach a shelter or rescue group, and counting</p>"
          "<script>fetch('/api/impact.php').then(function(r){return r.json()}).then(function(d){if(d&&d.n>0){document.getElementById('impact-n').textContent=d.n.toLocaleString('en-US');"
          "document.getElementById('impact').hidden=false}}).catch(function(){});</script>")
CITY_MIN = 2        # a city gets its own page with this many full listings; city pages also carry nearby rescues so none is thin
KIND_CITY_MIN = 5   # a city gets its own dog-rescue or cat-rescue page only with this many of that kind
FOSTER_MIN = 3      # a state gets a foster page with this many rescues that publish a foster application or foster terms
TITLE_MAX = 60      # search results cut titles off past about this length

sys.argv_backup = sys.argv
sys.argv = [sys.argv[0], "check"]          # rescues.load() ignores the ShelterAdoption HOLD in check mode
import rescues as R
import seo                          # noqa: E402
from build import STATES, slugify            # noqa: E402
# FurArk(TM): umbrella brand of AltMountain LLC's pet sites (Dec 25, 2026). TM only, never (R). Link to furark.com only once it
# serves a real page: create data/furark_live (empty file) to switch the links on.
_FURARK_LIVE = __import__("pathlib").Path(__file__).resolve().parent.joinpath("data", "furark_live").exists()
FURARK_TAG = ('<a class="furark" href="https://furark.com/" rel="noopener" ' if _FURARK_LIVE else '<span class="furark" ') + 'style="font-size:.72rem;font-weight:600;opacity:.8;text-decoration:none;white-space:nowrap;margin-top:2px">a FurArk&trade; site' + ('</a>' if _FURARK_LIVE else '</span>')
FURARK_FOOT = '<a href="https://furark.com/" rel="noopener">FurArk&trade;</a>' if _FURARK_LIVE else 'FurArk&trade;'
sys.argv = sys.argv_backup
REGS = json.loads((DATA / "registries.json").read_text())
ROWS = []
for _st in sorted(REGS):
    _f = DATA / f"{_st}.json"
    if REGS[_st].get("status") in ("public list", "irs list") and _f.exists():
        ROWS += [r for r in json.loads(_f.read_text()) if r.get("state") == _st and r.get("org") and not r.get("removed")]   # "removed": taken down at the rescue's request


def _dedupe(rows):
    """One listing per rescue. The official lists sometimes carry a group twice (two registrations, or the same EIN entered twice),
    and two records can end up pointing at one website. Keep the fuller record; a state license beats an IRS-only row."""
    weight = lambda r: (bool(r.get("url")), bool(r.get("license_no")), not r.get("from_guess"), sum(1 for v in r.values() if v not in (None, "", [], False)), r.get("org", "") != r.get("org", "").upper())
    best, order = {}, []
    for r in rows:
        ein = re.sub(r"\D", "", str(r.get("ein") or ""))
        site = re.sub(r"/+$", "", re.sub(r"^https?://(www\.)?", "", (r.get("url") or "").lower()))
        keys = [k for k in (("ein", r["state"], ein) if ein else None, ("url", site) if site else None) if k]
        hit = next((best[k] for k in keys if k in best), None)
        if hit is None:
            order.append(r)
            for k in keys: best[k] = r
        elif weight(r) > weight(hit):
            order[order.index(hit)] = r
            for k, v in list(best.items()):
                if v is hit: best[k] = r
            for k in keys: best[k] = r
        else:
            for k in keys: best.setdefault(k, hit)
    return order


_before = len(ROWS)
ROWS = _dedupe(ROWS)
DUPES_DROPPED = _before - len(ROWS)
esc = lambda s: html.escape(str(s or ""), quote=True)
PAGES = []   # (path, lastmod-ish priority)

CSS = """
:root{--ink:#1f2933;--mut:#5b6770;--bg:#fbfaf7;--card:#fff;--line:#e4e0d8;--acc:#0f766e;--acc2:#b45309;--soft:#e6f4f1}
*{box-sizing:border-box}body{margin:0;font:17px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--acc)}a:hover{color:#0b5a54}img{max-width:100%}
.wrap{max-width:980px;margin:0 auto;padding:0 18px}
header.top{background:var(--card);border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding-top:12px;padding-bottom:12px}
.logo{font-weight:800;font-size:21px;color:var(--ink);text-decoration:none;display:flex;align-items:center;gap:9px}
.logo svg{width:30px;height:30px}.logo b{color:var(--acc)}
nav.main{display:flex;gap:16px;flex-wrap:wrap;margin-left:auto;font-size:15.5px}nav.main a{text-decoration:none;color:var(--ink)}nav.main a:hover{color:var(--acc)}
main{padding:22px 0 46px}h1{font-size:32px;line-height:1.2;margin:.3em 0 .4em}h2{font-size:23px;margin:1.6em 0 .5em}h3{font-size:18.5px;margin:1.3em 0 .3em}
.lede{font-size:19px;color:#33414b}.crumbs{font-size:14px;color:var(--mut);margin-bottom:6px}.crumbs a{color:var(--mut)}
.hero{background:var(--soft);border:1px solid #cfe7e2;border-radius:14px;padding:24px 22px;margin:8px 0 22px}
.hero h1{margin-top:0}.find{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}
select,input[type=search]{font:inherit;padding:10px 12px;border:1px solid #b8c4c2;border-radius:9px;background:#fff;min-width:230px}
.btn{display:inline-block;background:var(--acc);color:#fff!important;text-decoration:none;padding:10px 16px;border-radius:9px;font-weight:650;border:0;font:inherit;font-weight:650;cursor:pointer}
.btn.alt{background:#fff;color:var(--acc)!important;border:1.5px solid var(--acc)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px;padding:0;list-style:none}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.card h3{margin:.1em 0 .25em;font-size:17.5px}.card p{margin:.2em 0;font-size:15px;color:var(--mut)}
.tag{display:inline-block;font-size:12.5px;background:var(--soft);color:#0b5a54;border-radius:20px;padding:1px 9px;margin:2px 4px 2px 0}
.tag.o{background:#fdf0df;color:#8a4a06}
dl.facts{display:grid;grid-template-columns:minmax(120px,190px) 1fr;gap:6px 16px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px;margin:14px 0}
dl.facts dt{color:var(--mut);font-size:15px}dl.facts dd{margin:0}
.prose{max-width:760px}.prose li{margin:.3em 0}
.note{background:#fff8ea;border:1px solid #f1dfb8;border-radius:10px;padding:12px 15px;font-size:15px;margin:22px 0}
ul.cols{columns:2 280px;padding-left:20px}ul.cols li{break-inside:avoid;margin:.25em 0}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:8px 0}summary{font-weight:650;cursor:pointer}
.small{font-size:14.5px;color:var(--mut)}
.banner{display:flex;align-items:center;gap:22px;justify-content:space-between;background:var(--soft);border:1px solid #cfe7e2;border-radius:14px;padding:18px 22px;margin:6px 0 18px}.banner h1{margin:.1em 0 .3em}.banner .lede{margin:0}.banner img{flex:none}
.hero.pic{display:flex;gap:22px;align-items:center;justify-content:space-between}.hero.pic>div{flex:1;min-width:0}.hero.pic img{flex:none}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:14px;padding:0;list-style:none;margin:14px 0}.steps li{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;text-align:center}.steps h3{margin:.4em 0 .2em}.steps p{font-size:15px;color:var(--mut);margin:.2em 0}
h2 img.art{vertical-align:middle;margin-right:6px}.tag.g{background:#eef7ee;color:#256b2c}.tag.p{background:#fdecec;color:#a02222}.near{list-style:none;padding:0;display:flex;flex-wrap:wrap;gap:8px}.near li{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:5px 12px;font-size:15px}
.impact{text-align:center;font-weight:700;color:var(--mut);margin:4px 0 6px}.impact b{font-size:1.35rem;color:var(--acc)}.give{text-align:center;color:var(--mut);max-width:680px;margin:6px auto 22px}.give a{font-weight:700}
@keyframes bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-7px)}}@keyframes sway{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}
.banner img,.hero.pic img{animation:bob 4.6s ease-in-out infinite}.titlerow img,h2 img.art{animation:sway 5s ease-in-out infinite}
.steps li img{animation:bob 3.8s ease-in-out infinite}.steps li:nth-child(2) img{animation-delay:.5s}.steps li:nth-child(3) img{animation-delay:1s}.steps li:nth-child(4) img{animation-delay:1.5s}
.card,.steps li{transition:transform .18s ease,box-shadow .18s ease}.card:hover,.steps li:hover{transform:translateY(-3px);box-shadow:0 6px 18px rgba(31,41,51,.08)}
.card.pic img{transition:transform .25s ease}.card.pic:hover img{transform:rotate(-6deg) scale(1.08)}.btn{transition:transform .15s ease}.btn:hover{transform:translateY(-2px)}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
ul.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(140px,1fr));gap:14px;padding:0;list-style:none;margin:14px 0 26px}
ul.tiles a{display:flex;flex-direction:column;align-items:center;text-align:center;gap:4px;background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 10px 14px;text-decoration:none;color:var(--ink);height:100%;transition:transform .18s ease,box-shadow .18s ease}
ul.tiles a:hover{transform:translateY(-4px);box-shadow:0 8px 20px rgba(31,41,51,.1)}ul.tiles img{height:72px;width:auto;margin-bottom:4px;animation:bob 4s ease-in-out infinite}ul.tiles li:nth-child(3n+2) img{animation-delay:.6s}ul.tiles li:nth-child(3n) img{animation-delay:1.2s}
ul.tiles b{font-size:17px;color:var(--acc)}ul.tiles span{font-size:14px;color:var(--mut)}@media(max-width:600px){ul.tiles{grid-template-columns:repeat(2,1fr);gap:10px}ul.tiles img{height:60px}}
.titlerow{display:flex;align-items:center;gap:14px}.titlerow h1{margin:.2em 0}.pawline{display:block;margin:26px auto 6px;opacity:.9}.card.pic{display:flex;gap:12px;align-items:center}.card.pic img{flex:none}
@media(max-width:700px){.banner img,.hero.pic img{width:96px;height:auto}.banner,.hero.pic{gap:12px}}
ul.list{list-style:none;padding:0;display:grid;gap:14px}ul.list .card h3{font-size:19px}ul.list .card p{color:var(--ink);font-size:16px}ul.list .card p.small{color:var(--mut);font-size:14.5px}
footer{border-top:1px solid var(--line);background:var(--card);padding:24px 0 34px;font-size:15px;color:var(--mut)}
footer a{color:var(--mut)}footer .cols4{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:16px}
footer b{color:var(--ink)}footer ul{list-style:none;padding:0;margin:.4em 0}
@media(max-width:600px){h1{font-size:26px}dl.facts{grid-template-columns:1fr}dl.facts dt{margin-top:6px}nav.main{margin-left:0}nav.main{gap:0 18px;font-size:15.5px}nav.main a{padding:9px 0}header.top .wrap{gap:4px 18px;padding-top:10px;padding-bottom:6px}.banner,.hero.pic{flex-direction:column-reverse;align-items:flex-start;gap:8px;padding:16px 16px}.banner img,.hero.pic img{width:84px;height:auto}.lede{font-size:17.5px}.find select,.find input[type=search]{flex:1 1 100%;min-width:0}.card{padding:13px 14px}.card p a,.prose a,ul.cols a{padding:3px 0;display:inline-block}h2{font-size:21px}}
"""

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 28S4 20.5 4 12.3A6.3 6.3 0 0 1 16 9a6.3 6.3 0 0 1 12 3.3C28 20.5 16 28 16 28z" fill="#0f766e"/>'
        '<circle cx="12.2" cy="13.2" r="1.7" fill="#fff"/><circle cx="19.8" cy="13.2" r="1.7" fill="#fff"/><circle cx="16" cy="11" r="1.7" fill="#fff"/>'
        '<path d="M16 15.2c-2.6 0-4.3 2-4.3 3.6 0 1.2 1 1.8 2 1.8.9 0 1.5-.4 2.3-.4s1.4.4 2.3.4c1 0 2-.6 2-1.8 0-1.600-1.700-3.600-4.300-3.600z" fill="#fff"/></svg>')


# ---------------------------------------------------------------- pictures (all drawn here; no photos, nothing borrowed)
_DOG = ('<ellipse cx="{x}" cy="{y}" rx="34" ry="32" fill="#e8b47a"/><path class="ear" d="M{l} {t}c-16 2-20 26-12 44 8-4 14-18 16-34z" fill="#9a5b2c"/><path class="ear r" d="M{r} {t}c16 2 20 26 12 44-8-4-14-18-16-34z" fill="#9a5b2c"/>'
        '<ellipse cx="{x}" cy="{m}" rx="17" ry="13" fill="#fbe9d2"/><circle class="ey" cx="{e1}" cy="{ey}" r="4" fill="#2b2118"/><circle class="ey" cx="{e2}" cy="{ey}" r="4" fill="#2b2118"/>'
        '<ellipse cx="{x}" cy="{n}" rx="6" ry="4.500" fill="#2b2118"/><path d="M{x} {n2}v6m0 0c-3 4-8 4-10 1m10-1c3 4 8 4 10 1" stroke="#2b2118" stroke-width="2.200" fill="none" stroke-linecap="round"/>'
        '<path class="tg" d="M{tg} {ty}q5 12 10 0z" fill="#ef6f7c"/>')
_CAT = ('<path d="M{l} {t}l6-30 22 18z" fill="#8d99a6"/><path d="M{r} {t}l-6-30-22 18z" fill="#8d99a6"/><ellipse cx="{x}" cy="{y}" rx="33" ry="29" fill="#a9b4bf"/>'
        '<path d="M{l2} {t2}l4-16 11 10z" fill="#f4b6c0"/><path d="M{r2} {t2}l-4-16-11 10z" fill="#f4b6c0"/>'
        '<ellipse class="ey c" cx="{e1}" cy="{ey}" rx="4.500" ry="6" fill="#2f6f4f"/><ellipse class="ey c" cx="{e2}" cy="{ey}" rx="4.500" ry="6" fill="#2f6f4f"/><ellipse class="ey c" cx="{e1}" cy="{ey}" rx="1.500" ry="5" fill="#16241c"/><ellipse class="ey c" cx="{e2}" cy="{ey}" rx="1.500" ry="5" fill="#16241c"/>'
        '<path d="M{n1} {ny}h8l-4 5z" fill="#ef6f7c"/><path d="M{x} {n3}c-3 5-9 5-11 1m11-1c3 5 9 5 11 1" stroke="#3a4650" stroke-width="2" fill="none" stroke-linecap="round"/>'
        '<path d="M{w1} {wy}h-20M{w1} {wy2}l-19 5M{w2} {wy}h20M{w2} {wy2}l19 5" stroke="#3a4650" stroke-width="1.500" stroke-linecap="round"/>')


def _dog(x, y):
    return _DOG.format(x=x, y=y, l=x - 28, r=x + 28, t=y - 22, m=y + 12, e1=x - 12, e2=x + 12, ey=y - 6, n=y + 5, n2=y + 9, tg=x - 5, ty=y + 19)


def _cat(x, y):
    return _CAT.format(x=x, y=y, l=x - 30, r=x + 30, t=y - 10, l2=x - 25, r2=x + 25, t2=y - 15, e1=x - 12, e2=x + 12, ey=y - 3, n1=x - 4, ny=y + 7, n3=y + 12,
                       w1=x - 16, w2=x + 16, wy=y + 9, wy2=y + 15)


def _paw(x, y, s=1.0, c="#0f766e", rot=0):
    return (f'<g{" class=\"tw\"" if s < 1 else ""} transform="translate({x} {y}) rotate({rot}) scale({s})" fill="{c}"><ellipse cx="0" cy="6" rx="9" ry="7.500"/><circle cx="-10" cy="-4" r="4"/><circle cx="-3.500" cy="-10" r="4"/>'
            '<circle cx="3.500" cy="-10" r="4"/><circle cx="10" cy="-4" r="4"/></g>')


# Gentle movement inside the drawings (Ward, Dec 8 2026: "make the graphics move some"): eyes blink, a dog's ears and tongue twitch,
# small paw prints fade in and out. Switched off for visitors who ask their device for reduced motion.
_MOVE = ("<style>.ey,.ear,.tg{transform-box:fill-box;transform-origin:50% 50%}.ey{animation:bl 5.5s infinite}.ey.c{animation-duration:7s;animation-delay:1.2s}"
         "@keyframes bl{0%,93%,100%{transform:scaleY(1)}95.5%,97%{transform:scaleY(.1)}}"
         ".ear{transform-origin:50% 0;animation:er 6.5s ease-in-out infinite}.ear.r{animation-name:er2}"
         "@keyframes er{0%,82%,100%{transform:rotate(0)}87%{transform:rotate(-9deg)}93%{transform:rotate(5deg)}}@keyframes er2{0%,82%,100%{transform:rotate(0)}87%{transform:rotate(9deg)}93%{transform:rotate(-5deg)}}"
         ".tg{transform-origin:50% 0;animation:tg 2.6s ease-in-out infinite}@keyframes tg{0%,100%{transform:scaleY(1)}50%{transform:scaleY(1.25)}}"
         ".tw{animation:tw 3.4s ease-in-out infinite}.tw:nth-of-type(2n){animation-delay:.9s}.tw:nth-of-type(3n){animation-delay:1.8s}@keyframes tw{0%,100%{opacity:1}50%{opacity:.3}}"
         "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>")


def _svg(w, h, inner):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">' + _MOVE + f'{inner}</svg>'


_HEART = '<path d="M{x} {y}c-8-10-24-4-24 9 0 13 16 22 24 30 8-8 24-17 24-30 0-13-16-19-24-9z" fill="{c}"/>'
ART = {
    "hero": _svg(360, 240, '<rect width="360" height="240" rx="22" fill="#d6efe9"/><circle cx="300" cy="46" r="26" fill="#fde7b0"/><path d="M0 190q90-40 180-10t180-14v74H0z" fill="#b9e0d6"/>'
                 + _HEART.format(x=180, y=40, c="#ef6f7c") + _dog(112, 140) + _cat(246, 146) + _paw(40, 60, .9, "#8fcfc2", -20) + _paw(70, 34, .7, "#8fcfc2", 10) + _paw(322, 110, .8, "#8fcfc2", 25)
),
    "dog": _svg(120, 110, '<circle cx="60" cy="55" r="52" fill="#fdf0df"/>' + _dog(60, 56)),
    "cat": _svg(120, 110, '<circle cx="60" cy="55" r="52" fill="#e6f4f1"/>' + _cat(60, 60)),
    "pets": _svg(200, 110, '<rect width="200" height="110" rx="18" fill="#e6f4f1"/>' + _dog(58, 58) + _cat(144, 62)),
    "foster": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#fdf0df"/><path d="M30 78l70-52 70 52v52a6 6 0 0 1-6 6H36a6 6 0 0 1-6-6z" fill="#fff" stroke="#b45309" stroke-width="5" stroke-linejoin="round"/>'
                   '<path d="M20 84l80-60 80 60" fill="none" stroke="#b45309" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>' + _HEART.format(x=100, y=74, c="#ef6f7c") + _paw(100, 96, .55, "#fff")),
    "search": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#e6f4f1"/><circle cx="42" cy="42" r="19" fill="#fff" stroke="#0f766e" stroke-width="6"/><path d="M56 56l18 18" stroke="#0f766e" stroke-width="8" stroke-linecap="round"/>' + _paw(42, 43, .5)),
    "apply": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#fdf0df"/><rect x="28" y="22" width="40" height="54" rx="6" fill="#fff" stroke="#b45309" stroke-width="4"/><rect x="38" y="16" width="20" height="11" rx="4" fill="#b45309"/>'
                  '<path d="M36 42l4 4 7-8M36 56l4 4 7-8" fill="none" stroke="#0f766e" stroke-width="3.500" stroke-linecap="round" stroke-linejoin="round"/><path d="M52 43h10M52 57h10" stroke="#c9b9a3" stroke-width="3.500" stroke-linecap="round"/>'),
    "meet": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#e6f4f1"/><path d="M20 30a8 8 0 0 1 8-8h28a8 8 0 0 1 8 8v16a8 8 0 0 1-8 8H38l-10 9v-9a8 8 0 0 1-8-8z" fill="#0f766e"/>'
                 '<path d="M42 50a7 7 0 0 1 7-7h20a7 7 0 0 1 7 7v12a7 7 0 0 1-7 7h-2v8l-9-8h-9a7 7 0 0 1-7-7z" fill="#fff" stroke="#0f766e" stroke-width="3.500"/>' + _paw(42, 39, .45, "#fff")),
    "home": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#fdf0df"/><path d="M24 48l24-20 24 20v22a4 4 0 0 1-4 4H28a4 4 0 0 1-4-4z" fill="#fff" stroke="#b45309" stroke-width="4" stroke-linejoin="round"/>' + _HEART.format(x=48, y=46, c="#ef6f7c").replace('fill=', 'transform="translate(24 23) scale(.5)" fill=')),
    "check": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#e6f4f1"/><path d="M48 16l26 9v20c0 17-11 29-26 35-15-6-26-18-26-35V25z" fill="#0f766e"/><path d="M36 47l9 9 16-18" fill="none" stroke="#fff" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'),
    "fee": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#fdf0df"/><path d="M22 46l24-24h24a4 4 0 0 1 4 4v24L50 74a4 4 0 0 1-6 0L22 52a4 4 0 0 1 0-6z" fill="#fff" stroke="#b45309" stroke-width="4" stroke-linejoin="round"/><circle cx="62" cy="34" r="5" fill="#b45309"/>'
                '<path d="M46 44c-6-1-9 3-7 6 2 4 9 2 11 6 2 3-2 7-8 5m4-19v-3m-1 25v-3" fill="none" stroke="#0f766e" stroke-width="3.200" stroke-linecap="round"/>'),
    "guide": _svg(96, 96, '<circle cx="48" cy="48" r="46" fill="#e6f4f1"/><path d="M20 28q14-6 28 2v42q-14-8-28-2z" fill="#fff" stroke="#0f766e" stroke-width="4" stroke-linejoin="round"/><path d="M76 28q-14-6-28 2v42q14-8 28-2z" fill="#fff" stroke="#0f766e" stroke-width="4" stroke-linejoin="round"/>' + _paw(62, 50, .5)
                  + '<path d="M27 40h14M27 49h14M27 58h10" stroke="#9fd2c8" stroke-width="3" stroke-linecap="round"/>'),
    "lost": _svg(240, 170, '<rect width="240" height="170" rx="20" fill="#fdf0df"/>' + _dog(120, 96) + '<text x="176" y="52" font-family="system-ui,sans-serif" font-size="46" font-weight="800" fill="#b45309">?</text>' + _paw(42, 44, .8, "#f1cfa0", -20) + _paw(66, 132, .7, "#f1cfa0", 15)),
    "events": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#e6f4f1"/><rect x="50" y="34" width="100" height="94" rx="12" fill="#fff" stroke="#0f766e" stroke-width="5"/><path d="M50 62V46a12 12 0 0 1 12-12h76a12 12 0 0 1 12 12v16z" fill="#0f766e"/>'
                   '<rect x="71" y="22" width="8" height="24" rx="4" fill="#b45309"/><rect x="121" y="22" width="8" height="24" rx="4" fill="#b45309"/>' + _paw(100, 96, 1.5) + _HEART.format(x=172, y=24, c="#ef6f7c").replace('fill=', 'transform="translate(86 12) scale(.5)" fill=')
                   + _paw(26, 118, .6, "#9fd2c8", -20)),
    "volunteer": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#fdf0df"/><path d="M100 46c-13-17-40-7-40 15 0 22 27 37 40 50 13-13 40-28 40-50 0-22-27-32-40-15z" fill="#ef6f7c"/>' + _paw(100, 74, 1.0, "#fff")
                      + '<path d="M34 100q18 40 66 34" fill="none" stroke="#b45309" stroke-width="10" stroke-linecap="round"/><path d="M166 100q-18 40-66 34" fill="none" stroke="#b45309" stroke-width="10" stroke-linecap="round"/>' + _paw(30, 36, .6, "#f1cfa0", -15) + _paw(172, 40, .6, "#f1cfa0", 20)),
    "rehome": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#e6f4f1"/><path d="M20 88l30-24 30 24v30a4 4 0 0 1-4 4H24a4 4 0 0 1-4-4z" fill="#fff" stroke="#b45309" stroke-width="4" stroke-linejoin="round"/>' + _paw(50, 102, .6, "#b45309")
                   + '<path d="M88 100h20m-8-8l8 8-8 8" fill="none" stroke="#0f766e" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
                   '<path d="M114 84l34-28 34 28v36a4 4 0 0 1-4 4h-60a4 4 0 0 1-4-4z" fill="#fff" stroke="#0f766e" stroke-width="5" stroke-linejoin="round"/>' + _HEART.format(x=148, y=84, c="#ef6f7c").replace('fill=', 'transform="translate(52 28) scale(.65)" fill=')),
    "shop": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#fdf0df"/><path d="M78 56v-10a22 22 0 0 1 44 0v10" fill="none" stroke="#b45309" stroke-width="6" stroke-linecap="round"/><path d="M56 56h88l8 72a6 6 0 0 1-6 6H54a6 6 0 0 1-6-6z" fill="#fff" stroke="#b45309" stroke-width="5" stroke-linejoin="round"/>'
                 + _paw(100, 98, 1.4) + _paw(26, 40, .6, "#f1cfa0", -15) + _paw(176, 112, .6, "#f1cfa0", 20)),
    "barn": _svg(200, 150, '<rect width="200" height="150" rx="18" fill="#e6f4f1"/><path d="M30 128V74l26-30h60l26 30v54z" fill="#c2523f"/><path d="M24 78l30-36h64l30 36" fill="none" stroke="#8a2f22" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>'
                 '<rect x="68" y="90" width="36" height="38" fill="#fbe9d2"/><path d="M68 90l36 38m0-38l-36 38" stroke="#c2523f" stroke-width="3"/><circle cx="86" cy="64" r="8" fill="#fbe9d2"/><g transform="translate(120 66) scale(.62)">' + _cat(60, 60) + '</g>'),
    "puppy": _svg(130, 110, '<circle cx="60" cy="55" r="52" fill="#fdf0df"/>' + _dog(60, 56) + '<circle cx="110" cy="92" r="13" fill="#ef6f7c"/><path d="M99 86q11 6 22 0M99 98q11-6 22 0" fill="none" stroke="#fff" stroke-width="2.500" stroke-linecap="round"/>'),
    "kitten": _svg(130, 110, '<circle cx="70" cy="55" r="52" fill="#e6f4f1"/>' + _cat(70, 60) + '<circle cx="18" cy="92" r="13" fill="#f4b6c0"/><path d="M8 88q10 8 20-2M9 97q9-9 18-1M18 79q4 13-1 26" fill="none" stroke="#d8869a" stroke-width="2.200" stroke-linecap="round"/><path d="M30 98q10 8 22 2" fill="none" stroke="#d8869a" stroke-width="2.200" stroke-linecap="round"/>'),
    "paws": _svg(300, 30, "".join(_paw(18 + i * 44, 15 + (4 if i % 2 else -3), .55, "#bfe3da" if i % 2 else "#f4d9b4", 15 if i % 2 else -15) for i in range(7))),
}


def art(name, w, alt="", cls="art", eager=False):
    vb = re.search(r'viewBox="0 0 (\d+) (\d+)"', ART[name])
    h = round(w * int(vb.group(2)) / int(vb.group(1)))
    v = hashlib.md5(ART[name].encode()).hexdigest()[:6]   # the pictures are cached for 30 days: a changed picture gets a new address
    return f'<img class="{cls}" src="/assets/art/{name}.svg?v={v}" width="{w}" height="{h}" alt="{esc(alt)}"{"" if eager else " loading=\"lazy\""}>'


def banner(name, h1, lede):
    """Page top with a picture beside the heading."""
    return f'<div class="banner"><div><h1>{h1}</h1><p class="lede">{lede}</p></div>{art(name, 150, eager=True)}</div>'


def kind_art(r, w=64):
    aw = R.animal_word(r)
    return art(aw if aw in ("dog", "cat") else "pets", w if aw in ("dog", "cat") else round(w * 1.7), eager=True)


DESC_MAX = 155   # search results cut descriptions off past about this length


def clip(text, n=DESC_MAX):
    """Trim a description to fit a search result, ending on a whole sentence or word."""
    text = " ".join(str(text or "").split())
    if len(text) <= n:
        return text
    cut = text[:n]
    stop = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    if stop >= 90:
        return cut[:stop + 1]
    return cut.rsplit(" ", 1)[0].rstrip(" ,;:(&-") + "…"


_SHARE = ROOT / "data" / "rescue_share.png"   # 1200x630 picture shown when a page is shared; made once by build_assets when it can be drawn
SHARE_TAGS = (f'<meta property="og:image" content="{SITE}/assets/share.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
              f'<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{SITE}/assets/share.png">') if True else ""


def page(title, desc, body, path, head=""):
    PAGES.append(path)
    if len(title) > TITLE_MAX and title.endswith(" | " + BRAND):
        title = title[:-len(" | " + BRAND)]
    if len(title) > TITLE_MAX:   # a very long rescue name: cut at a word, never mid-word
        title = title[:TITLE_MAX - 1].rsplit(" ", 1)[0].rstrip(" ,:;(&-") + "…"
    desc = clip(desc)
    body = seo.add_tracer(body, "PRN", path)   # invisible mark naming this page, so a copy can be proved (see tools/find_tracer.py)
    crumb = "" if ("BreadcrumbList" in head or path in ("/", "/404.html")) else crumbs_ld([("Home", "/"), (title.split(" | ")[0].split(":")[0], path)])
    top = sorted(BY, key=lambda s: -sum(1 for r in BY[s] if r["_ok"]))[:8]
    states_nav = "".join(f'<li><a href="/{slugify(STATES[s])}/">{STATES[s]} rescues</a></li>' for s in sorted(top, key=lambda s: STATES[s])) + ('<li><a href="/#states">All states</a></li>' if len(BY) > 8 else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title><meta name="description" content="{esc(desc)}"><link rel="canonical" href="{SITE}{path}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{SITE}{path}"><meta property="og:site_name" content="{esc(BRAND)}">{SHARE_TAGS}
<meta name="twitter:title" content="{esc(title)}"><meta name="twitter:description" content="{esc(desc)}"><meta name="robots" content="max-image-preview:large"><meta name="theme-color" content="#0f766e">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css">{head}{crumb}</head><body>
<header class="top"><div class="wrap"><div style="display:flex;flex-direction:column;line-height:1.15"><a class="logo" href="/">{LOGO}<span>{esc(BRAND)}</span></a>{FURARK_TAG}</div>
<nav class="main"><a href="/#find">Find a rescue</a><a href="/dog-rescues/">Dog rescues</a><a href="/cat-rescues/">Cat rescues</a><a href="/breeds/">Breeds</a><a href="/foster/">Foster</a><a href="/adoption-events/">Events</a><a href="/guides/">Guides</a><a href="/shop/">Shop</a><a href="https://petinsurancedatabase.com/" rel="noopener" target="_blank">Pet insurance</a></nav></div></header>
<main><div class="wrap">{body}{art("paws", 300, cls="pawline")}</div></main>
<footer><div class="wrap"><div class="cols4">
<div><b>{esc(BRAND)}</b><p>A free directory of dog and cat rescue groups, each checked against an official record. Operated by {esc(CFG['owner'])}.</p></div>
<div><b>By state</b><ul>{states_nav}</ul></div>
<div><b>Find</b><ul><li><a href="/dog-rescues/">Dog rescues</a></li><li><a href="/cat-rescues/">Cat rescues</a></li><li><a href="/breeds/">Rescues by breed</a></li><li><a href="/foster/">Foster a dog or cat</a></li><li><a href="/foster/foster-to-adopt/">Foster-to-adopt</a></li><li><a href="/adoption-events/">Adoption events</a></li><li><a href="/community-cats/">Community cats and TNR</a></li><li><a href="/puppy-rescues/">Puppy rescues</a></li><li><a href="/kitten-rescues/">Kitten rescues</a></li><li><a href="/volunteer/">Volunteer</a></li><li><a href="/surrender-a-pet/">Surrender or rehome a pet</a></li><li><a href="/guides/">Adoption guides</a></li></ul></div>
<div><b>About</b><ul><li><a href="/about/">About and how we check</a></li><li><a href="/contact/">Contact and corrections</a></li><li><a href="/shop/">Shop</a></li><li><a href="https://petinsurancedatabase.com/" rel="noopener" target="_blank">Pet insurance guide</a></li><li><a href="/privacy/">Privacy</a></li><li><a href="/terms/">Terms</a></li></ul></div>
</div><p>{esc(BRAND)} is part of {FURARK_FOOT}, a network of pet sites operated by AltMountain LLC. &copy; {date.today().year} AltMountain LLC. All rights reserved.</p>
<p class="small">{esc(BRAND)} is not a rescue and does not handle adoptions. Listings come from government records and each rescue's own website; fees and requirements change, so confirm with the rescue. No scraping or copying of this directory. Quoting or citing a page, as a person or an AI assistant? Please credit {esc(BRAND)} and link to the page you used. Distances are approximate and use <a href="https://www.geonames.org/" rel="noopener">GeoNames</a> city data (CC BY 4.0).</p></div></footer>
{TRACK}</body></html>"""


HASHES = {}        # page address -> fingerprint of its content, so the sitemap can say truthfully when each page last changed
PREV_LASTMOD = {}  # the fingerprints and dates from the build before this one
INDEXNOW_KEY = "31de02e2d1ad0d69c5434587a63bcb12"   # public by design, same key as the shelter sites: IndexNow checks this file at the site root


def write(path, content):
    f = DIST / path.strip("/") / "index.html" if path.endswith("/") else DIST / path.lstrip("/")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(content, encoding="utf-8")
    if path.endswith("/"):
        HASHES[path] = hashlib.sha1(content.encode("utf-8")).hexdigest()[:12]


def ld(obj):
    return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False)}</script>'


def items_ld(name, rs):
    """List markup for a page that lists rescues, so search engines and AI assistants can read the list as data."""
    return ld({"@context": "https://schema.org", "@type": "ItemList", "name": name, "numberOfItems": len(rs),
               "itemListElement": [{"@type": "ListItem", "position": i, "name": r["org"], "url": f"{SITE}/rescue/{r['slug']}/"} for i, r in enumerate(rs, 1)]})


def crumbs_ld(items):
    return ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": SITE + p} for i, (n, p) in enumerate(items, 1)]})


def faq_block(faqs):
    h = "".join(f"<details><summary>{esc(q)}</summary><p>{a}</p></details>" for q, a in faqs)
    j = ld({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in faqs]})
    return h, j


def ext(u, text, cls=""):
    u = str(u or "").strip().replace(" ", "%20")
    return f'<a {cls}href="{esc(u)}" rel="noopener nofollow" target="_blank">{esc(text)}</a>'


def host(u):
    return re.sub(r"^www\.", "", re.sub(r"^https?://", "", u or "").split("/")[0])


def takes(r, kind):
    return R.animal_word(r) in (kind, "pet")


def fact_tags(r):
    """At-a-glance labels, each from something the rescue's own site says."""
    t = ""
    if r.get("paused"): t += '<span class="tag p">Paused</span>'
    if wants_fosters(r): t += '<span class="tag g">Needs fosters</span>'
    if re.search(r"\$\s?\d", str(r.get("fees") or "")): t += '<span class="tag g">Fees published</span>'
    if r.get("volunteer_url"): t += '<span class="tag g">Volunteers welcome</span>'
    return t


def card(r, show_state=False, miles=None):
    tags = f'<span class="tag">{esc(r.get("animals") or "Dogs and cats")}</span>'
    tags += '<span class="tag o">Foster homes</span>' if r.get("foster_based", True) else '<span class="tag o">Adoption center</span>'
    tags += fact_tags(r)
    where = esc(r["city"]) + (", " + STATES[r["state"]] if show_state else "") + (f" &middot; about {miles} mi away" if miles is not None else "")
    focus = f'<p>{esc(r["focus"])}</p>' if r.get("focus") else ""
    return f'<li class="card"><h3><a href="/rescue/{r["slug"]}/">{esc(r["org"])}{seo.tracer("PRN", "/rescue/" + r["slug"] + "/")}</a></h3><p>{where}</p>{focus}<p>{tags}</p></li>'


def fit(*titles):
    """First title that fits in a search result; the last one is the fallback."""
    for t in titles:
        if len(t) <= TITLE_MAX:
            return t
    return titles[-1]


def excerpt(text, words=55):
    w = str(text or "").split()
    if len(w) <= words:
        return " ".join(w)
    cut = " ".join(w[:words])
    m = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:m + 1] if m > len(cut) * 0.5 else cut.rstrip(",;:") + "..."


def detail(r, kind=None, foster=False):
    """A fuller listing for city and foster pages: what the rescue is, in its own facts."""
    aw = kind or R.animal_word(r)
    tags = f'<span class="tag">{esc(r.get("animals") or "Dogs and cats")}</span>'
    tags += '<span class="tag o">Foster homes</span>' if r.get("foster_based", True) else '<span class="tag o">Adoption center</span>'
    tags += fact_tags(r)
    if r.get("focus"): tags += f'<span class="tag">{esc(r["focus"])}</span>'
    bits = []
    if foster:
        if r.get("foster_terms"): bits.append("<b>Fostering:</b> " + esc(r["foster_terms"]))
        if r.get("active_fosters"): bits.append("<b>Foster homes now:</b> " + esc(r["active_fosters"]))
        if r.get("serves"): bits.append("<b>Area:</b> " + esc(r["serves"]))
    else:
        if r.get("fees"): bits.append("<b>Adoption fees:</b> " + esc(r["fees"]))
        if r.get("serves"): bits.append("<b>Serves:</b> " + esc(r["serves"]))
        if r.get("meet"): bits.append("<b>Meeting their animals:</b> " + esc(excerpt(r["meet"], 30)))
    links = [f'<a href="/rescue/{r["slug"]}/">Full details and how to {"foster or adopt" if foster else "adopt"}</a>']
    if foster and r.get("foster_url"): links.append(ext(r["foster_url"], "Foster application"))
    if not foster and r.get("adopt_url"): links.append(ext(r["adopt_url"], f"Adoptable {aw}s"))
    return (f'<li class="card"><h3><a href="/rescue/{r["slug"]}/">{esc(r["org"])}</a></h3><p class="small">{esc(r["city"])}, {r["state"]}</p><p>{tags}</p>'
            f'<p>{esc(excerpt(r.get("about")))}</p>' + "".join(f'<p class="small">{b}</p>' for b in bits) + f'<p>{" &middot; ".join(links)}</p></li>')


_LOWER_START = re.compile(r"^(Within|All|The|Most|Mainly|Primarily|Mostly|Local|Statewide|Nationwide|Parts|Much|Anywhere|Adopts|Adopters|Adoptions|Based|Areas?|Counties|Communities|Surrounding|Any|Both|Several|Many|About|Up|Around|Throughout|Across|Homes|Only|No|Not)\b")


def in_sentence(text):
    """A phrase written as its own line ('Within an hour of Buffalo') reads wrongly after 'serving'; start it in lower case."""
    t = str(text or "").strip().rstrip(".")
    return t[0].lower() + t[1:] if _LOWER_START.match(t) else t


def public_place(r):
    """A street address is shown only for a place the public visits: the rescue posts opening hours, or it is not run from
    foster homes. A foster-based group's address may be someone's home, so it is left off."""
    return bool(r.get("hours")) or r.get("foster_based") is False


def wants_fosters(r):
    return bool(r.get("foster_url") or r.get("foster_terms"))


# ---------------------------------------------------------------- data
_spell = {}
for r in ROWS:
    c = " ".join(str(r.get("city") or "").split())
    r["city"] = c
    if c: _spell.setdefault((r["state"], c.lower()), {}).setdefault(c, 0); _spell[(r["state"], c.lower())][c] += 1
for r in ROWS:   # one spelling per city, so "Mckinney" and "McKinney" share a page
    if r["city"]: r["city"] = max(_spell[(r["state"], r["city"].lower())].items(), key=lambda kv: kv[1])[0]
seen = set()
for r in ROWS:
    base = slugify(f"{r['org']} {r.get('city') or ''} {r['state']}")
    s, i = base, 2
    while s in seen:
        s, i = f"{base}-{i}", i + 1
    seen.add(s)
    r["slug"], r["_ok"] = s, R.ok(r)
    if r.get("fees"):
        f = re.sub(r"^\s*adoption\s+fees?\s*(are|is|range from|:)?\s*", "", str(r["fees"]), flags=re.I).strip()
        r["fees"] = (f[:1].upper() + f[1:]) if f else r["fees"]
    d = re.sub(r"\D", "", r.get("phone") or "")[-10:]
    r["tel"] = "+1" + d if len(d) == 10 else ""
# Slow drip after launch (Ward, Dec 7 2026: "i never want to be adding bunch of pages at once"). Until data/rescue_live.json
# exists there is no limit (the site is not live). `RESCUE_FREEZE=1 python3 rescue_site.py` writes it at launch with every page
# that is live that day. From then on a rescue not in the list gets its own page only when a build lets it in, at most
# NEW_PER_WEEK per calendar week; the rest wait in the named list (no page of their own) for a later week.
NEW_PER_WEEK = 25
_LIVE_F = DATA / "rescue_live.json"
if os.environ.get("RESCUE_FREEZE") == "1" and not _LIVE_F.exists():
    _LIVE_F.write_text(json.dumps({"launched": date.today().isoformat(), "slugs": sorted(r["slug"] for r in ROWS if r["_ok"]), "weeks": {}}, indent=0))
if _LIVE_F.exists():
    _live = json.loads(_LIVE_F.read_text())
    _have = set(_live["slugs"])
    _wk = "%d-W%02d" % date.today().isocalendar()[:2]
    _room = NEW_PER_WEEK - _live["weeks"].get(_wk, 0)
    for r in sorted((r for r in ROWS if r["_ok"] and r["slug"] not in _have), key=lambda r: r["slug"]):
        if _room > 0:
            _have.add(r["slug"]); _room -= 1; _live["weeks"][_wk] = _live["weeks"].get(_wk, 0) + 1
        else:
            r["_ok"] = False
    _live["slugs"] = sorted(_have)
    _LIVE_F.write_text(json.dumps(_live, indent=0))
    # "You're listed" emails (Ward, Dec 15 2026): one row per live rescue page that publishes a contact email on its own
    # website. build.py turns this into forms/_outreach_rescue_list.php; forms/_outreach.php sends a few each weekday.
    # Fullest pages first. Organization name, town and the address the rescue publishes for contact: no person's name.
    _ol = []
    for r in ROWS:
        _to = (r.get("email_main") or "").strip().lower()
        if r["_ok"] and r["slug"] in _have and re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}", _to):
            _host = re.sub(r"^www\.", "", re.sub(r"^https?://", "", (r.get("url") or "").lower()).split("/")[0])
            _ol.append({"slug": r["slug"], "org": r["org"], "city": r.get("city") or "", "state": r["state"], "to": _to, "host": _host,
                        "full": sum(1 for k in ("about", "process", "fees", "adopt_url", "apply_url", "foster_url", "phone") if r.get(k))})
    _ol.sort(key=lambda x: (-x["full"], x["slug"]))
    (ROOT / "data" / "outreach").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "outreach" / "rescue_list.json").write_text(json.dumps(_ol, ensure_ascii=False, separators=(",", ":")))
BY = {}
for r in ROWS:
    BY.setdefault(r["state"], []).append(r)
# IRS-list states are researched but not built into pages until the page wording for them exists (they are not state-licensed).
BY = {s: v for s, v in BY.items() if any(x["_ok"] for x in v) and REGS.get(s, {}).get("registry_url") and REGS[s].get("status") in ("public list", "irs list")}
GOOD = [r for s in BY for r in BY[s] if r["_ok"]]
CITIES = {}
for r in GOOD:
    CITIES.setdefault((r["state"], r["city"]), []).append(r)
CITY_PAGES = {k: v for k, v in CITIES.items() if len(v) >= CITY_MIN}
KIND_CITY = {kind: {k: [r for r in v if takes(r, kind)] for k, v in CITIES.items() if sum(takes(r, kind) for r in v) >= KIND_CITY_MIN} for kind in ("dog", "cat")}
FOSTER = {s: [r for r in BY[s] if r["_ok"] and wants_fosters(r)] for s in BY}
FOSTER = {s: v for s, v in FOSTER.items() if len(v) >= FOSTER_MIN}


def irs(st):
    return REGS[st].get("status") == "irs list"


def ein(r):
    d = re.sub(r"\D", "", str(r.get("ein") or ""))
    return f"{d[:2]}-{d[2:]}" if len(d) == 9 else ""


def badge(st):
    """How a state's rescues are described: licensed by the state, or a charity on the IRS list."""
    return "nonprofit" if irs(st) else f"state-{REGS[st].get('license_word', 'license')}d"


def checked(st):
    return "confirmed as an IRS-registered charity" if irs(st) else "checked against the state's official list"


def city_path(st, city):
    return f"/{slugify(STATES[st])}/{slugify(city)}/"


def kind_city_path(kind, st, city):
    return f"/{kind}-rescues/{slugify(STATES[st])}/{slugify(city)}/"


NEAR_MILES = 40
_PLACES = json.loads((ROOT / "data" / "us_places.json").read_text()) if (ROOT / "data" / "us_places.json").exists() else {}


def geo(st, city):
    """Approximate centre of a US city (GeoNames city data, CC BY 4.0), or None."""
    pl, c = _PLACES.get(st, {}), (city or "").lower().strip()
    for k in (c, re.sub(r"^(city of|town of|village of)\s+", "", c), re.sub(r"\s+(city|township|twp\.?|village|town)$", "", c),
              c.replace("saint ", "st. "), c.replace("st. ", "saint "), c.replace("mount ", "mt. "), c.replace("ft. ", "fort ")):
        if k in pl:
            return pl[k]
    return None


def miles_between(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))


_CITY_GEO = {k: geo(*k) for k in CITIES}


def near_cities(st, city, kind=None):
    """Other cities with rescues within NEAR_MILES (any state), nearest first: (miles, state, city, how many rescues)."""
    here = _CITY_GEO.get((st, city))
    if not here:
        return []
    out = []
    for (s2, c2), rs in CITIES.items():
        g = _CITY_GEO.get((s2, c2))
        if not g or (s2, c2) == (st, city):
            continue
        n = sum(1 for r in rs if not kind or takes(r, kind))
        d = miles_between(here, g)
        if n and d <= NEAR_MILES:
            out.append((d, s2, c2, n))
    return sorted(out)


def nearby(st, city, rs, kind=None, limit=8):
    """Nearest rescues based in other cities, as (rescue, miles). Without a location for the city: ones that say they serve it (miles None)."""
    nc = near_cities(st, city, kind)
    if nc:
        out = []
        for d, s2, c2, _ in nc:
            out += [(x, max(1, round(d))) for x in sorted(CITIES[(s2, c2)], key=lambda r: r["org"]) if not kind or takes(x, kind)]
            if len(out) >= limit:
                break
        return out[:limit]
    pool = [x for x in BY[st] if x["_ok"] and x["city"] != city and (not kind or takes(x, kind))]
    pat = re.compile(r"\b" + re.escape(city.lower()) + r"\b")
    return [(x, None) for x in sorted([x for x in pool if pat.search(str(x.get("serves") or "").lower())][:limit], key=lambda r: r["org"])]


def neighbors_block(st, good, kind=None, limit=8, within=300):
    """For a state with only a few rescues: the closest rescues across the state line, so the page is still useful."""
    if len(good) >= 5:
        return ""
    pts = [g for g in (_CITY_GEO.get((st, c)) for (s2, c) in CITIES if s2 == st) if g]
    if not pts:
        return ""
    here = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    cand = []
    for (s2, c2), rs in CITIES.items():
        g = _CITY_GEO.get((s2, c2))
        if s2 == st or not g:
            continue
        d = miles_between(here, g)
        if d <= within:
            cand += [(d, r) for r in rs if not kind or takes(r, kind)]
    cand = sorted(cand, key=lambda x: (x[0], x[1]["org"]))[:limit]
    if not cand:
        return ""
    what = (kind + " rescues") if kind else "rescues"
    return (f"<h2>The closest {what} in neighboring states</h2><p>{STATES[st]} has only a few listed {what} so far. These groups are the nearest ones across the state line, "
            f"and many rescues adopt to homes in the next state.</p><ul class=\"grid\">" + "".join(card(r, True) for _, r in cand) + "</ul>")


def breed_row(rs, where, anchor=None):
    """Breeds and specialties among these rescues, each linking to that breed's page (at this state's section when it has one)."""
    c = {}
    for r in rs:
        for k in r.get("_breeds", []):
            c[k] = c.get(k, 0) + 1
    if not c:
        return ""
    bits = [f'<a href="{breed_path(k)}{("#" + anchor) if anchor else ""}">{esc(BREEDS[k]["name"])}</a> ({n})' for k, n in sorted(c.items(), key=lambda kv: (-kv[1], BREEDS[kv[0]]["name"]))]
    return f'<p><b>By breed in {where}:</b> ' + " &middot; ".join(bits) + ' &middot; <a href="/breeds/">all breeds</a></p>'


def near_links(st, city, kind=None, limit=12):
    """Row of nearby cities with distance and count; a city links to its own page when it has one."""
    bits = []
    for d, s2, c2, n in near_cities(st, city, kind)[:limit]:
        if kind and (s2, c2) in KIND_CITY[kind]: href = kind_city_path(kind, s2, c2)
        elif (s2, c2) in CITY_PAGES: href = city_path(s2, c2)
        else: href = None
        name = esc(c2) + ("" if s2 == st else ", " + s2)
        label = f"{max(1, round(d))} mi, {n} rescue{'s' if n != 1 else ''}"
        bits.append(f'<li>{("<a href=" + chr(34) + href + chr(34) + ">" + name + "</a>") if href else name} <span class="small">({label})</span></li>')
    return ('<ul class="near">' + "".join(bits) + "</ul>") if bits else ""



# ---------------------------------------------------------------- breeds and special focus (national pages, one per breed)
BREED_MIN = 10   # a breed gets a page only with this many rescues, so no breed page is thin
BREED_DEFS = [   # slug, name used in headings, plural for sentences, pattern, kind
    ("pit-bull", "Pit Bull", "pit bulls", r"pit ?bulls?|pitt?ies?\b|bully breeds?|staffordshire|\bstaffy|\bamstaff", "dog"),
    ("german-shepherd", "German Shepherd", "German shepherds", r"german shepherds?|\bgsds?\b", "dog"),
    ("golden-retriever", "Golden Retriever", "golden retrievers", r"golden retrievers?|\bgoldens\b", "dog"),
    ("labrador", "Labrador Retriever", "Labradors", r"labradors?|\blabs?\b(?! (test|result))", "dog"),
    ("husky", "Husky", "huskies", r"husk(y|ies)|malamutes?", "dog"),
    ("collie-sheltie", "Collie and Sheltie", "collies and shelties", r"(?<!border )\bcollies?\b|shelties?|shetland sheepdogs?", "dog"),
    ("border-collie", "Border Collie", "border collies", r"border collies?", "dog"),
    ("australian-shepherd", "Australian Shepherd", "Australian shepherds", r"australian shepherds?|\baussies?\b", "dog"),
    ("greyhound", "Greyhound", "greyhounds", r"greyhounds?|galgos?|sighthounds?", "dog"),
    ("bulldog", "Bulldog", "bulldogs", r"bulldogs?|frenchies?\b", "dog"),
    ("dachshund", "Dachshund", "dachshunds", r"dachshunds?|doxies?\b", "dog"),
    ("beagle", "Beagle", "beagles", r"beagles?", "dog"),
    ("pug", "Pug", "pugs", r"\bpugs?\b", "dog"),
    ("great-dane", "Great Dane", "Great Danes", r"great danes?", "dog"),
    ("boxer", "Boxer", "boxers", r"\bboxers?\b", "dog"),
    ("doberman", "Doberman", "Dobermans", r"dobermans?|\bdobies?\b", "dog"),
    ("rottweiler", "Rottweiler", "Rottweilers", r"rottweilers?|\brotties?\b", "dog"),
    ("basset-hound", "Basset Hound", "basset hounds", r"bassets?\b", "dog"),
    ("great-pyrenees", "Great Pyrenees", "Great Pyrenees", r"pyrenees|\bpyrs?\b", "dog"),
    ("cocker-spaniel", "Cocker Spaniel and Spaniel", "spaniels", r"cocker|spaniels?", "dog"),
    ("poodle-doodle", "Poodle and Doodle", "poodles and doodles", r"poodles?|doodles?", "dog"),
    ("corgi", "Corgi", "corgis", r"corgis?", "dog"),
    ("chihuahua", "Chihuahua", "Chihuahuas", r"chihuahuas?", "dog"),
    ("shih-tzu", "Shih Tzu", "Shih Tzus", r"shih[ -]?tzus?", "dog"),
    ("yorkie", "Yorkshire Terrier", "Yorkies", r"york(ies?|shire)", "dog"),
    ("schnauzer", "Schnauzer", "schnauzers", r"schnauzers?", "dog"),
    ("boston-terrier", "Boston Terrier", "Boston terriers", r"boston terriers?", "dog"),
    ("mastiff", "Mastiff", "mastiffs", r"mastiffs?|cane corsos?", "dog"),
    ("saint-bernard", "Saint Bernard", "Saint Bernards", r"st\.? bernards?|saint bernards?", "dog"),
    ("small-dog", "Small Dog", "small dogs", r"small[- ](breed|dog)s?|toy breeds?|little dogs?", "dog"),
    ("senior-pet", "Senior Dog and Cat", "senior dogs and cats", r"senior (dog|cat|pet|animal)s?|\bseniors\b|old(er)? dogs?|hospice", None),
    ("siamese", "Siamese Cat", "Siamese cats", r"siamese", "cat"),
    ("maine-coon", "Maine Coon", "Maine coons", r"maine coons?", "cat"),
]


def breed_text(r):
    b = r.get("breeds")
    b = " , ".join(str(x) for x in b) if isinstance(b, list) else str(b or "")
    return " | ".join([b, str(r.get("focus") or ""), str(r.get("special") or ""), r["org"]]).lower()


BREEDS = {}
for _slug, _name, _plural, _rx, _kind in BREED_DEFS:
    _rs = [r for r in GOOD if re.search(_rx, breed_text(r)) and (not _kind or takes(r, _kind))]
    if len(_rs) >= BREED_MIN:
        BREEDS[_slug] = {"name": _name, "plural": _plural, "kind": _kind, "rs": sorted(_rs, key=lambda r: (STATES[r["state"]], r["city"], r["org"]))}
for r in GOOD:
    r["_breeds"] = [k for k, v in BREEDS.items() if r in v["rs"]]


def breed_path(slug):
    return f"/breeds/{slug}-rescues/"


def build_breeds():
    hub = []
    for slug, b in sorted(BREEDS.items(), key=lambda kv: kv[1]["name"]):
        name, plural, rs, path = b["name"], b["plural"], b["rs"], breed_path(slug)
        sts = sorted({r["state"] for r in rs}, key=lambda s: STATES[s])
        fost, fees = [r for r in rs if wants_fosters(r)], [r for r in rs if re.search(r"\$\s?\d", str(r.get("fees") or ""))]
        wide = [r for r in rs if re.search(r"nationwide|national|multi-?state|several states|out[- ]of[- ]state|across the (country|u\.?s)|tri-?state|region", str(r.get("serves") or "") + " " + str(r.get("transport") or ""), re.I)]
        by_state = "".join(f'<h3 id="{slugify(STATES[st])}">{STATES[st]}</h3><ul class="grid">' + "".join(card(r) for r in rs if r["state"] == st) + "</ul>" for st in sts)
        jump = " &middot; ".join(f'<a href="#{slugify(STATES[st])}">{STATES[st]}</a> ({sum(1 for r in rs if r["state"] == st)})' for st in sts)
        one = name.lower() if slug not in ("senior-pet", "small-dog") else plural[:-1] if slug == "small-dog" else "senior pet"
        fh, fj = faq_block([
            (f"How do I find a {name.lower()} rescue near me?", f"We list {len(rs)} rescue groups that work with {plural}, in {len(sts)} states. Jump to your state above. If your state has none, look at nearby states: breed rescues are spread thin, and many adopt to homes several hours away."),
            (f"Will a {name.lower()} rescue adopt to another state?", (f"Some do. {len(wide)} of these groups describe a regional or multi-state area on their own sites. " if wide else "Some do. ") + 'Each rescue\'s page shows the area it serves, and most want to do a home visit, which limits how far they will go. Read <a href="/guides/adopting-a-rescue-from-another-state/">adopting from a rescue in another state</a>.'),
            (f"How much does it cost to adopt from a {name.lower()} rescue?", (f"{len(fees)} of the {len(rs)} publish their fees; they are shown on each rescue's page. " if fees else "") + 'Fees usually cover spay or neuter, vaccines and a microchip. See <a href="/guides/rescue-adoption-fees/">what rescue adoption fees cover</a>.'),
            (f"Can I foster {plural}?", (f"Yes. {len(fost)} of these rescues publish a foster application or explain how fostering works with them; look for the Needs fosters tag. " if fost else "Most foster-based rescues need more foster homes; ask the rescue. ") + 'Read <a href="/guides/fostering-for-a-rescue/">how fostering for a rescue works</a>.'),
            ("Why adopt through a breed or specialty rescue?", "The volunteers know the type well: its energy, health issues and what kind of home suits it. The animal has usually lived in a foster home, so the rescue can tell you how it behaves with children, cats and other dogs."),
        ])
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/breeds/">Breeds</a> / {name} rescues</div>
{banner(b["kind"] or "pets", f"{name} rescues", f"{len(rs)} rescue groups in {len(sts)} states that work with {plural}, each checked against an official record and its own website.")}
<p><b>Jump to a state:</b> {jump}</p>
{by_state}
<div class="prose"><h2>How {one} rescue works</h2><p>A breed or specialty rescue is a nonprofit, usually run by volunteers who know the type well. Most keep their animals in foster homes, so you apply first, talk with a volunteer, and then meet the animal with its foster family. We list a group here when its own website, its name or its stated focus says it works with {plural}; many also take mixes and a few take other animals.</p>
<p>New to rescue adoption? Start with <a href="/guides/how-rescue-adoption-works/">how rescue adoption works</a> and <a href="/guides/is-this-rescue-legitimate/">how to tell a rescue is legitimate</a>.</p></div>
<h2>Questions people ask</h2>{fh}
<p><a href="/breeds/">All breeds</a> &middot; <a href="/dog-rescues/">Dog rescues by state</a> &middot; <a href="/cat-rescues/">Cat rescues by state</a></p>"""
        j = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{name} rescues",
             "itemListElement": [{"@type": "ListItem", "position": i, "name": r["org"], "url": f"{SITE}/rescue/{r['slug']}/"} for i, r in enumerate(rs, 1)]}
        write(path, page(fit(f"{name} Rescues Near Me: {len(rs)} Rescue Groups by State", f"{name} Rescues: {len(rs)} Rescue Groups by State", f"{name} Rescues by State"),
                         f"{len(rs)} {name.lower()} rescue groups in {len(sts)} states, each checked against an official record. Adoptable {plural}, fees and how to apply.",
                         body, path, ld(j) + fj + crumbs_ld([("Home", "/"), ("Breeds", "/breeds/"), (f"{name} rescues", path)])))
        hub.append(f'<li class="card"><h3><a href="{path}">{name} rescues</a></h3><p>{len(rs)} rescue groups in {len(sts)} states</p></li>')
    fh, fj = faq_block([
        ("How do I find a rescue for one breed?", "Pick the breed above. Each breed page lists the rescue groups that work with it, state by state, with links to their adoptable animals."),
        ("My breed is not listed. What now?", f"A breed gets its own page once we have at least {BREED_MIN} rescues for it. Until then, use the search box on the home page: type the breed name and it finds every rescue whose name or stated focus mentions it. All-breed rescues take purebreds and mixes too."),
        ("Do breed rescues only have purebred dogs?", "No. Most take mixes of their breed, and many take other dogs when they have room."),
    ])
    body = f"""<div class="crumbs"><a href="/">Home</a> / Breeds</div>
{banner("pets", "Find a rescue by breed", f"{len(BREEDS)} breeds and specialties, {len({r['slug'] for b in BREEDS.values() for r in b['rs']}):,} rescue groups, each checked against an official record.")}
<ul class="grid">{''.join(hub)}</ul>
<div class="prose"><h2>How breed rescue works</h2><p>Breed rescues are run by people who know one type of dog or cat well. They pull animals from shelters, take in owner surrenders and place them through foster homes. Because there are only a few for each breed, many adopt to homes hours away or in neighbouring states.</p></div>
<h2>Questions people ask</h2>{fh}"""
    write("/breeds/", page("Rescue by Breed: Find a Breed Rescue Near Me", f"Find rescue groups by breed: {', '.join(b['name'].lower() for b in list(BREEDS.values())[:6])} and more. {len(BREEDS)} breeds, each rescue checked against an official record.",
                           body, "/breeds/", fj + crumbs_ld([("Home", "/"), ("Breeds", "/breeds/")])))


# ---------------------------------------------------------------- pages
def build_rescues():
    for r in GOOD:
        st, sname, sslug, reg = r["state"], STATES[r["state"]], slugify(STATES[r["state"]]), REGS[r["state"]]
        aw, lic, lw = R.animal_word(r), r.get("license_no"), REGS[r["state"]].get("license_word", "license")
        path = f"/rescue/{r['slug']}/"
        facts = [("Type", "Foster-based rescue group" if r.get("foster_based", True) else "Rescue group with an adoption center"),
                 ("Based in", f"{esc(r['city'])}, {sname}")]
        if r.get("serves"): facts.append(("Area served", esc(r["serves"])))
        facts.append(("Animals", esc(r.get("animals") or "Dogs and cats")))
        if r.get("focus"): facts.append(("Focus", esc(r["focus"])))
        if irs(st):
            facts.append(("Charity registration", "IRS 501(c)(3)" + (f", EIN {ein(r)}" if ein(r) else "") + ". " + ext(reg["registry_url"], "Look it up on the IRS search")))
        else:
            facts.append((f"State {lw}", (f"No. {esc(lic)}, " if lic else "Listed by the ") + ext(reg["registry_url"], reg["agency"])))
            if r.get("nonprofit"): facts.append(("Nonprofit status", esc(r["nonprofit"])))
        if r.get("founded"): facts.append(("Founded", esc(r["founded"])))
        if r.get("fees"): facts.append(("Adoption fees", esc(r["fees"])))
        if r.get("address") and public_place(r): facts.append(("Address", esc(r["address"])))
        if r.get("mailing"): facts.append(("Mailing address", esc(r["mailing"])))
        facts.append(("Website", ext(r["url"], host(r["url"]))))
        soc = [ext(r[k], t) for k, t in (("facebook_url", "Facebook"), ("instagram_url", "Instagram"), ("tiktok_url", "TikTok"), ("youtube_url", "YouTube")) if r.get(k)]
        if soc: facts.append(("Social", " &middot; ".join(soc)))
        if r.get("irs_since") and irs(st): facts.append(("IRS-recognized since", esc(str(r["irs_since"])[:4])))
        if r.get("tel"): facts.append(("Phone", f'<a href="tel:{r["tel"]}">{esc(r["phone"])}</a>'))
        if r.get("email_main"): facts.append(("Email", f'<a href="mailto:{esc(r["email_main"])}">{esc(r["email_main"])}</a>'))
        facts.append(("Last checked", esc(r.get("checked_on", ""))))
        btns = []
        if r.get("adopt_url"): btns.append(ext(r["adopt_url"], f"See their adoptable {aw}s", 'class="btn" '))
        if r.get("apply_url"): btns.append(ext(r["apply_url"], "Adoption application", 'class="btn alt" '))
        helps = [ext(r[k], t) for k, t in (("foster_url", "Foster for them"), ("volunteer_url", "Volunteer"), ("donate_url", "Donate"), ("events_url", "Their events")) if r.get(k)]
        evs = [e for e in (r.get("events") or []) if e.get("date", "") >= TODAY][:8]
        ev_html = "".join(f"<li><b>{esc(e['date'])}</b> &middot; {ext(e['url'], e['title']) if e.get('url') else esc(e['title'])}{(' &middot; ' + esc(e['place'])) if e.get('place') else ''}</li>" for e in evs)
        near = [x for x in BY[st] if x is not r and x["_ok"] and x["city"].lower() == r["city"].lower()][:6]
        if len(near) < 4:
            near += [x for x in BY[st] if x is not r and x["_ok"] and x not in near and R.animal_word(x) == aw][:6 - len(near)]
        # ---- detail sections, each shown only when the rescue's own site gave the facts
        L = lambda v: [str(x) for x in (v if isinstance(v, list) else [v]) if x not in (None, "", [])]
        ul = lambda items: "<ul>" + "".join(f"<li>{esc(x[:1].upper() + x[1:])}</li>" for x in items) + "</ul>"
        extra = ""
        req = L(r.get("requirements"))
        lines = []
        if r.get("home_visit") is True and not any("home" in x.lower() for x in req): lines.append("A home visit is part of the process")
        if r.get("trial_adoption"): lines.append("Trial adoption: " + str(r["trial_adoption"]))
        if r.get("return_policy"): lines.append("Returns: " + str(r["return_policy"]))
        if r.get("adopt_area_rule"): lines.append("Where they adopt to: " + str(r["adopt_area_rule"]))
        if req or lines:
            extra += f"<h2>Adoption requirements at {esc(r['org'])}</h2>" + ul(req + lines)
        ft = [x for x in (r.get("fee_table") or []) if isinstance(x, dict) and x.get("who") and x.get("fee") and "see" not in str(x["fee"]).lower()]
        inc = L(r.get("included"))
        if ft or inc or r.get("app_fee") or r.get("hold_deposit"):
            extra += f"<h2>{art('fee', 40)} Adoption fees and what they cover</h2>"
            if ft: extra += '<dl class="facts">' + "".join(f"<dt>{esc(x['who'])}</dt><dd>{esc(x['fee'])}</dd>" for x in ft) + "</dl>"
            if inc: extra += "<p>The fee covers:</p>" + ul(inc)
            more = [t for t in (("Application fee: " + str(r["app_fee"])) if r.get("app_fee") else "", ("Deposit: " + str(r["hold_deposit"])) if r.get("hold_deposit") else "") if t]
            if more: extra += "<p>" + esc(". ".join(more)) + ".</p>"
        pl = [x for x in (r.get("partner_locations") or []) if isinstance(x, dict) and x.get("name")]
        if r.get("hours") or pl:
            extra += "<h2>Where and when to meet their animals</h2>"
            if r.get("hours"): extra += f"<p><b>Hours:</b> {esc(r['hours'])}</p>"
            if pl: extra += "<ul>" + "".join(f"<li>{esc(x['name'])}{(', ' + esc(x['city'])) if x.get('city') else ''}{(' &middot; ' + esc(x['when'])) if x.get('when') else ''}</li>" for x in pl) + "</ul>"
        an = [(k, r.get(v)) for k, v in (("Where their animals come from", "sources"), ("Transport", "transport"), ("Ages", "ages"), ("Special cases", "special"), ("Animals placed", "placed"), ("Foster homes", "active_fosters")) if r.get(v)]
        br = L(r.get("breeds"))
        if an or br:
            extra += f"<h2>About their {aw}s</h2>" + '<dl class="facts">' + (f"<dt>Breeds and types</dt><dd>{esc(', '.join(br))}</dd>" if br else "") + "".join(f"<dt>{k}</dt><dd>{esc(v)}</dd>" for k, v in an) + "</dl>"
        vr = L(r.get("volunteer_roles"))
        if r.get("foster_terms") or vr:
            extra += f"<h2>{art('home', 40)} Fostering and volunteering with {esc(r['org'])}</h2>"
            if r.get("foster_terms"): extra += f"<p><b>Fostering:</b> {esc(r['foster_terms'])}</p>"
            if vr: extra += "<p>Volunteer roles:</p>" + ul(vr)
        sv = L(r.get("services"))
        if sv or r.get("surrender"):
            extra += "<h2>Other services</h2>" + (ul(sv) if sv else "") + (f"<p><b>Owner surrenders:</b> {esc(r['surrender'])}</p>" if r.get("surrender") else "")
        if r.get("paused"):
            extra = f'<div class="note"><b>Note:</b> {esc(r["paused"])}</div>' + extra
        fb = r.get("foster_based", True)
        visit = ("No. It is a foster-based rescue, so its animals live in volunteer foster homes and there is no building to walk into. "
                 + (esc(r["meet"]) if r.get("meet") else "You meet an animal after you apply, by appointment or at an adoption event.")) if fb else \
            (esc(r["meet"]) if r.get("meet") else "Yes, by its posted adoption hours or by appointment. Check its website before you go.")
        faqs = [(f"How do I adopt from {r['org']}?", " ".join(f"{i}. {esc(x)}." for i, x in enumerate([p.rstrip(".") for p in r["process"]], 1))),
                ((f"Is {r['org']} a registered charity?", f"Yes. It is on the IRS list of tax-exempt organizations as a 501(c)(3) charity" + (f" (EIN {ein(r)})" if ein(r) else "")
                  + f". {sname} does not license rescue groups, so charity registration is the official record to check. We last checked on {esc(r.get('checked_on', ''))}.") if irs(st) else
                 (f"Is {r['org']} a licensed rescue?", f"Yes. It appears on the {esc(reg['agency'])} list of {esc(reg.get('list_name', 'licensed shelters and rescues'))}"
                  + (f" ({lw} no. {esc(lic)})" if lic else "") + f". We last checked on {esc(r.get('checked_on', ''))}.")),
                (f"Can I visit {r['org']} to see the animals?", visit)]
        if r.get("fees"): faqs.append((f"How much does it cost to adopt from {r['org']}?", esc(r["fees"]) + ". Fees are set by the rescue and can change, so confirm on its website."))
        if r.get("foster_url"): faqs.append((f"Can I foster for {r['org']}?", "Yes, it is looking for foster homes. A foster-based rescue can only take in as many animals as it has foster homes for."
                                             + (f' See all <a href="/foster/{sslug}/">rescues that need foster homes in {sname}</a>.' if st in FOSTER else "")))
        fh, fj = faq_block(faqs)
        city_link = f'<a href="{city_path(st, r["city"])}">{esc(r["city"])}</a>' if (st, r["city"]) in CITY_PAGES else esc(r["city"])
        if irs(st):
            record = (f"<h2>{art('check', 40)} Charity registration</h2><p>{esc(reg['law'])} {esc(r['org'])} is on the IRS list" + (f" under EIN {ein(r)}" if ein(r) else "")
                      + f". You can look it up yourself with the {ext(reg['registry_url'], 'IRS Tax Exempt Organization Search')}.</p>")
        else:
            record = (f"<h2>{art('check', 40)} State {lw}</h2><p>{esc(reg['law'])} {esc(r['org'])} is on that list{(' under ' + lw + ' number ' + esc(lic)) if lic else ''}. "
                      f"You can look it up yourself on the {ext(reg['registry_url'], reg['agency'] + ' website')}.</p>")
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/{sslug}/">{sname}</a> / {esc(r['org'])}</div>
<div class="titlerow">{kind_art(r)}<h1>{esc(r['org'])}</h1></div>
{('<p class="small">Listed under: ' + ' &middot; '.join(f'<a href="{breed_path(k)}">{BREEDS[k]["name"]} rescues</a>' for k in r["_breeds"]) + '</p>') if r["_breeds"] else ''}
<p class="lede">A {badge(st)} {aw} rescue in {city_link}, {sname}{(', serving ' + esc(in_sentence(r['serves']))) if r.get('serves') else ''}.</p>
<p>{' '.join(btns)}</p>
<dl class="facts">{''.join(f'<dt>{k}</dt><dd>{v}</dd>' for k, v in facts)}</dl>
<div class="prose"><h2>About {esc(r['org'])}</h2><p>{esc(r['about'])}</p>
<h2>{art("apply", 40)} How to adopt from {esc(r['org'])}</h2><ol>{''.join(f'<li>{esc(x)}</li>' for x in r['process'])}</ol>
{f'<p><b>Adoption fees:</b> {esc(r["fees"])}.</p>' if r.get("fees") else ""}
{f'<h2>Meeting their animals</h2><p>{esc(r["meet"])}</p>' if r.get("meet") else ""}
{extra}
{f'<h2>Upcoming adoption events</h2><ul>{ev_html}</ul>' if ev_html else ""}
{f'<h2>Ways to help</h2><p>{" &middot; ".join(helps)}</p>' if helps else ""}
{record}</div>
<h2>Questions people ask</h2>{fh}
{('<h2>Other rescues in ' + sname + '</h2><ul class="grid">' + ''.join(card(x) for x in near) + '</ul>') if near else ''}
<div class="note">{esc(BRAND)} isn't affiliated with this rescue and doesn't handle adoptions. Fees, requirements and available animals are set by the rescue and change often, so confirm on its website. Something out of date? <a href="/contact/">Tell us</a>.</div>"""
        focus = f" ({r['focus']})" if r.get("focus") and len(r["focus"]) < 40 else ""
        desc = f"Adopt a rescue {aw} from {r['org']} in {r['city']}, {sname}{focus}: how to apply, adoption fees, where to see adoptable {aw}s, and its {'charity registration' if irs(st) else 'state ' + lw}."
        j = {"@context": "https://schema.org", "@type": "AnimalShelter", "name": r["org"], "url": r["url"],
             "address": {"@type": "PostalAddress", "addressLocality": r["city"], "addressRegion": st, "addressCountry": "US"}}
        if r.get("zip"): j["address"]["postalCode"] = str(r["zip"])
        if r.get("address") and public_place(r): j["address"]["streetAddress"] = r["address"].split(",")[0]
        if r.get("tel"): j["telephone"] = r["tel"]
        if r.get("serves"): j["areaServed"] = r["serves"]
        if r.get("founded"): j["foundingDate"] = str(r["founded"])
        ttl = fit(f"{r['org']} ({r['city']}, {st}): Adopt a Rescue {aw.capitalize()} | {BRAND}", f"{r['org']} ({r['city']}, {st}): Adopt a Rescue {aw.capitalize()}",
                  f"{r['org']}: {aw.capitalize()} Rescue in {r['city']}, {st}", f"{r['org']} ({r['city']}, {st})", r["org"])
        write(path, page(ttl, desc[:300], body, path,
                         ld(j) + fj + crumbs_ld([("Home", "/"), (sname, f"/{sslug}/"), (r["org"], path)])))


def state_intro(st, good, rest, reg, kind=None):
    sname, lw = STATES[st], reg.get("license_word", "license")
    dogs, cats = sum(takes(r, "dog") for r in good), sum(takes(r, "cat") for r in good)
    return sname, lw, dogs, cats


def list_by_city(rows, st, kind=None):
    cities = {}
    for r in rows:
        cities.setdefault(r["city"], []).append(r)
    out = ""
    for c in sorted(cities):
        if kind and (st, c) in KIND_CITY[kind]:
            head = f'<a href="{kind_city_path(kind, st, c)}">{esc(c)}</a>'
        else:
            head = f'<a href="{city_path(st, c)}">{esc(c)}</a>' if (st, c) in CITY_PAGES else esc(c)
        out += f"<h3>{head}</h3><ul class=\"grid\">" + "".join(card(r) for r in sorted(cities[c], key=lambda r: r["org"])) + "</ul>"
    return out


def build_states():
    for st in BY:
        reg, sslug = REGS[st], slugify(STATES[st])
        good = [r for r in BY[st] if r["_ok"]]
        rest = sorted([r for r in BY[st] if not r["_ok"]], key=lambda r: r["org"])
        sname, lw, dogs, cats = state_intro(st, good, rest, reg)
        fosterb = sum(1 for r in good if r.get("foster_based", True))
        big = sorted([c for (s, c) in CITY_PAGES if s == st], key=lambda c: -len(CITY_PAGES[(st, c)]))
        city_links = ("<h2>Cities with the most rescues</h2><ul class=\"cols\">" + "".join(
            f'<li><a href="{city_path(st, c)}">Rescues in {esc(c)}</a> ({len(CITY_PAGES[(st, c)])})</li>' for c in big) + "</ul>") if big else ""
        rest_html = ""
        if rest:
            rest_html = (f"<h2>Also registered in {sname}</h2><p>These groups " + ("are IRS-registered animal charities too. We name them from the IRS record; " if irs(st) else f"hold a state {lw} too. We name them from the state's record; ")
                         + "we could not confirm enough detail from a website of their own to give them a full page.</p><ul class=\"cols\">"
                         + "".join(f"<li>{ext(r['url'], r['org']) if str(r.get('url') or '').startswith('http') else esc(r['org'])}{(', ' + esc(r['city'])) if r.get('city') else ''}{(' &middot; no. ' + esc(r['license_no'])) if r.get('license_no') else ''}{(' &middot; ' + ext(r['facebook_url'], 'Facebook page')) if r.get('facebook_url') else ''}</li>" for r in rest) + "</ul>")
        faqs = [((f"Are rescue groups licensed in {sname}?", esc(reg["law"])) if irs(st) else (f"Do rescue groups in {sname} need a {lw}?", esc(reg["law"]))),
                ((f"How do I check that a {sname} rescue is a real charity?", f"Search its name or EIN on the {ext(reg['registry_url'], 'IRS Tax Exempt Organization Search')}. Every rescue with a page here was on the IRS list when we last checked, and its page shows the EIN.") if irs(st) else
                 (f"How do I check that a {sname} rescue is {lw}d?", f"Look it up on the {ext(reg['registry_url'], reg['agency'] + ' list')}. Every rescue with a page here was on that list when we last checked.")),
                (f"How do I adopt a dog or cat from a rescue in {sname}?", "Pick a rescue below, look at its adoptable animals on its own website and fill in its application. Most rescues check references, talk with you by phone or video, and then arrange a meeting with the animal's foster family."),
                ("What is the difference between a rescue and a shelter?", "A shelter has a building you can visit and is often run by a city, a county or a humane society. A rescue group is usually run by volunteers who keep animals in foster homes, so you apply first and meet the animal by appointment."),
                (f"How many rescues are in {sname}?", f"We list {len(good)} with full details" + (f" and name {len(rest)} more from the official record" if rest else "") + (". There is no state count, because the state does not license rescues." if irs(st) else f". The state's own list is the official count; see the {esc(reg['agency'])} website."))]
        fh, fj = faq_block(faqs)
        path = f"/{sslug}/"
        body = f"""<div class="crumbs"><a href="/">Home</a> / {sname}</div>
{banner("pets", f"Animal rescues in {sname}", f"{len(good)} {badge(st)} dog and cat rescue groups in {sname}, each {checked(st)}, with details from the rescue's own website. {dogs} take dogs, {cats} take cats, and {fosterb} keep their animals in foster homes.")}
{breed_row(good, sname, sslug)}
<p><a class="btn" href="/dog-rescues/{sslug}/">Dog rescues in {sname}</a> <a class="btn alt" href="/cat-rescues/{sslug}/">Cat rescues in {sname}</a>{(' <a class="btn alt" href="/foster/' + sslug + '/">Foster in ' + sname + '</a>') if st in FOSTER else ''}</p>
{('<p><b>More in ' + sname + ':</b> ' + ' &middot; '.join(prog_links(st)) + '</p>') if prog_links(st) else ''}
<div class="prose"><h2>{'Are rescues licensed in ' + sname + '?' if irs(st) else 'How rescue licensing works in ' + sname}</h2><p>{esc(reg['law'])}</p>
<p>{'Official record: ' + ext(reg['registry_url'], 'IRS Tax Exempt Organization Search') + '. We re-check each group against it and remove any that lose their charity status.' if irs(st) else 'Official list: ' + ext(reg['registry_url'], reg['agency']) + ". We compare our list with the state's every month and remove groups that are no longer on it."}</p></div>
{city_links}
<h2>{sname} rescue groups by city</h2>{list_by_city(good, st)}
{rest_html}
{neighbors_block(st, good)}
<h2>Questions people ask</h2>{fh}"""
        j = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Animal rescues in {sname}",
             "itemListElement": [{"@type": "ListItem", "position": i, "name": r["org"], "url": f"{SITE}/rescue/{r['slug']}/"} for i, r in enumerate(good[:200], 1)]}
        write(path, page(fit(f"Animal Rescues in {sname}: {len(good)} {'' if irs(st) else 'Licensed '}Dog & Cat Rescue Groups | {BRAND}", f"Animal Rescues in {sname}: {len(good)} {'' if irs(st) else 'Licensed '}Dog & Cat Rescue Groups",
                             f"Animal Rescues in {sname}: {len(good)} Dog & Cat Rescue Groups", f"Animal Rescues in {sname}: {len(good)} Dog & Cat Rescues"),
                         f"Find a dog or cat rescue in {sname}. {len(good)} rescue groups, each {checked(st)}, with how to apply, fees and adoptable pets.",
                         body, path, ld(j) + fj + crumbs_ld([("Home", "/"), (sname, path)])))


def build_kind(kind):
    """/dog-rescues/ and /cat-rescues/: a hub plus one page per state."""
    K, plural = kind.capitalize(), kind + "s"
    hub_cards = []
    for st in sorted(BY, key=lambda s: STATES[s]):
        reg, sname, sslug = REGS[st], STATES[st], slugify(STATES[st])
        lw = reg.get("license_word", "license")
        good = [r for r in BY[st] if r["_ok"] and takes(r, kind)]
        if not good:
            continue
        only = sum(1 for r in good if R.animal_word(r) == kind)
        withfee = [r for r in good if r.get("fees")]
        breed = [r for r in good if r.get("focus")]
        path = f"/{kind}-rescues/{sslug}/"
        other = "cat" if kind == "dog" else "dog"
        faqs = [(f"How do I adopt a rescue {kind} in {sname}?", f"Choose a rescue below and open its list of adoptable {plural}. Send its application, expect a phone or video call and a reference check, then meet the {kind} with its foster family or at an adoption event."),
                (f"How much does it cost to adopt a rescue {kind} in {sname}?", f"Each rescue sets its own fee. {len(withfee)} of the {len(good)} {kind} rescues listed here publish their fees, and each rescue's page shows them. The fee usually covers spay or neuter, vaccines and a microchip."),
                ((f"Are these {sname} {kind} rescues real charities?", f"Yes. Every rescue with a page here is on the IRS list of tax-exempt organizations. " + esc(reg["law"])) if irs(st) else
                 (f"Are these {sname} {kind} rescues licensed?", f"Yes. Every rescue with a page here appears on the {esc(reg['agency'])} list. " + esc(reg["law"]))),
                (f"Can I foster a {kind} in {sname} instead of adopting?", f"Yes. Most rescues here keep their {plural} in volunteer foster homes and need more of them. Rescue pages link to the foster application when the rescue has one."
                 + (f' See <a href="/foster/{sslug}/">rescues that need foster homes in {sname}</a>.' if st in FOSTER else ""))]
        fh, fj = faq_block(faqs)
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/{kind}-rescues/">{K} rescues</a> / {sname}</div>
{banner(kind, f"{K} rescues in {sname}", f"{len(good)} {badge(st)} rescue groups in {sname} that take {plural}. {only} work only with {plural}; the rest take other animals too.")}
{breed_row(good, sname, sslug)}
<div class="prose"><p>Each group below is {'an IRS-registered charity (' + ext(reg['registry_url'], 'IRS search') + ')' if irs(st) else 'on the ' + ext(reg['registry_url'], reg['agency']) + ' list'} and has a website of its own that we read for its adoption steps, fees and how to meet its {plural}. {len(breed)} describe a focus, such as a breed, seniors or {plural} with medical needs, shown under the name.</p></div>
<h2>{sname} {kind} rescues by city</h2>{list_by_city(good, st, kind)}
{neighbors_block(st, good, kind)}
<h2>Questions people ask</h2>{fh}
<p>See also <a href="/{other}-rescues/{sslug}/">{other} rescues in {sname}</a> and <a href="/{sslug}/">all rescues in {sname}</a>.</p>"""
        write(path, page(fit(f"{K} Rescues in {sname}: {len(good)} {'' if irs(st) else 'Licensed '}{K} Rescue Groups | {BRAND}", f"{K} Rescues in {sname}: {len(good)} {'' if irs(st) else 'Licensed '}{K} Rescue Groups",
                             f"{K} Rescues in {sname}: {len(good)} {K} Rescue Groups", f"{K} Rescues in {sname}: {len(good)} Rescue Groups"),
                         f"{len(good)} {kind} rescues in {sname}, each {checked(st)}. See adoptable {plural}, adoption fees and how to apply to each rescue.",
                         body, path, items_ld(f"{K} rescues in {sname}", good) + fj + crumbs_ld([("Home", "/"), (f"{K} rescues", f"/{kind}-rescues/"), (sname, path)])))
        hub_cards.append(f'<li><a href="{path}">{K} rescues in {sname}</a> ({len(good)})</li>')
    total = sum(1 for r in GOOD if takes(r, kind))
    tips = {"dog": ("Rescue dogs usually live with a foster family, so the rescue can tell you how the dog behaves indoors, with children, with other dogs and when left alone.",
                    "Many dog rescues ask for a fenced yard or a plan for exercise, a vet reference, and your landlord's approval if you rent. Puppies and small breeds draw the most applications, so apply early and be flexible."),
            "cat": ("Rescue cats usually live with a foster family, so the rescue can tell you whether the cat is shy or bold, how it gets on with other cats and what it eats.",
                    "Many cat rescues adopt kittens in pairs or into a home with another young cat, ask that cats stay indoors, and do not adopt to homes that plan to declaw.")}[kind]
    fh, fj = faq_block([(f"What is a {kind} rescue?", f"A {kind} rescue is a nonprofit group, usually run by volunteers, that takes in {plural} and cares for them in foster homes until they are adopted."),
                        (f"How do I find a {kind} rescue near me?", f"Choose your state above. We list {kind} rescues by city, and every one is checked against an official record first."),
                        (f"Is a rescue {kind} right for a first-time owner?", f"Often, yes. The foster family already knows the {kind}, so the rescue can match you with one that suits your home and experience.")])
    body = f"""<div class="crumbs"><a href="/">Home</a> / {K} rescues</div>
{banner(kind, f"{K} rescues near you", f"{total:,} rescue groups that take {plural}, in {len(hub_cards)} state{'s' if len(hub_cards) != 1 else ''}, each checked against an official record: a state license where the state has one, and IRS charity registration everywhere else.")}
<h2>Choose your state</h2><ul class="cols">{''.join(hub_cards)}</ul>
<div class="prose"><h2>Adopting a rescue {kind}</h2><p>{tips[0]}</p><p>{tips[1]}</p>
<p>Read <a href="/guides/how-rescue-adoption-works/">how rescue adoption works</a> and <a href="/guides/rescue-adoption-fees/">what rescue adoption fees cover</a>.</p></div>
<h2>Questions people ask</h2>{fh}"""
    write(f"/{kind}-rescues/", page(f"{K} Rescues Near Me: {K} Rescue Groups by State and City | {BRAND}",
                                    f"Find a {kind} rescue near you. {total:,} {kind} rescue groups checked against official records, with adoptable {plural}, fees and how to apply.",
                                    body, f"/{kind}-rescues/", fj + crumbs_ld([("Home", "/"), (f"{K} rescues", f"/{kind}-rescues/")])))


def named_in(st, city):
    """Groups on the official record in this city that have no full page: named, and linked to their own site."""
    rest = sorted([r for r in BY[st] if not r["_ok"] and r.get("city") == city], key=lambda r: r["org"])
    return "".join(f"<li>{ext(r['url'], r['org']) if str(r.get('url') or '').startswith('http') else esc(r['org'])}"
                   f"{(' &middot; ' + ext(r['facebook_url'], 'Facebook page')) if r.get('facebook_url') else ''}</li>" for r in rest), len(rest)


def build_cities():
    for (st, city), rs in CITY_PAGES.items():
        reg, sname, sslug = REGS[st], STATES[st], slugify(STATES[st])
        path = city_path(st, city)
        rs = sorted(rs, key=lambda r: r["org"])
        dogs, cats = sum(takes(r, "dog") for r in rs), sum(takes(r, "cat") for r in rs)
        fees = [r for r in rs if r.get("fees")]
        fosterb = sum(1 for r in rs if r.get("foster_based", True))
        fost = [r for r in rs if wants_fosters(r)]
        near = nearby(st, city, rs)
        named, n_named = named_in(st, city)
        kinds = [(k, len(KIND_CITY[k][(st, city)])) for k in ("dog", "cat") if (st, city) in KIND_CITY[k]]
        fh, fj = faq_block([
            (f"How many rescue groups are in {city}?", f"We list {len(rs)} {badge(st)} rescue groups based in {esc(city)}, {sname}, with full details: {dogs} take dogs and {cats} take cats."
             + (f" Another {n_named} are named from the official record." if n_named else "") + f" Rescues based in nearby towns often adopt to {esc(city)} homes too; see all <a href=\"/{sslug}/\">rescues in {sname}</a>."),
            (f"How do I find a pet rescue near me in {city}?", f"Start with the groups on this page, which are based in {esc(city)}. Then look at the rescues nearby and across {sname}: most foster-based rescues adopt to homes within a few hours' drive, and each rescue's page says which area it serves."),
            (f"Can I visit a rescue in {city}?", f"{fosterb} of the {len(rs)} keep their animals in foster homes, so there is no building to visit. You apply first, then meet the animal by appointment or at an adoption event."),
            (f"What do {city} rescues charge to adopt?", (f"{len(fees)} of them publish their fees, shown above and on each rescue's page. " if fees else "") + "Fees usually cover spay or neuter, vaccines and a microchip, and vary by the animal's age."),
            (f"Can I foster a dog or cat in {city}?", (f"Yes. {len(fost)} of the rescues here publish a foster application or explain how fostering works with them. " if fost else "Most foster-based rescues need more foster homes. Ask the rescue directly. ")
             + (f'See <a href="/foster/{sslug}/">rescues that need foster homes in {sname}</a>.' if st in FOSTER else 'Read <a href="/guides/fostering-for-a-rescue/">how fostering for a rescue works</a>.')),
        ])
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/{sslug}/">{sname}</a> / {esc(city)}</div>
{banner("pets", f"Animal rescues in {esc(city)}, {sname}", f"{len(rs)} {badge(st)} dog and cat rescue groups based in {esc(city)}. {dogs} take dogs and {cats} take cats.")}
{breed_row(rs, esc(city), sslug)}
{('<p>' + ' '.join(f'<a class="btn alt" href="{kind_city_path(k, st, city)}">{n} {k} rescues in {esc(city)}</a>' for k, n in kinds) + '</p>') if kinds else ''}
<ul class="list">{''.join(detail(r) for r in rs)}</ul>
{('<h2>Rescues near ' + esc(city) + '</h2><p>The closest rescue groups based in other towns, with the approximate distance from ' + esc(city) + '. Most foster-based rescues adopt to homes well beyond their own town.</p><ul class="grid">' + ''.join(card(r, r["state"] != st, m) for r, m in near) + '</ul>') if near else ''}
{('<h3>Nearby cities with rescues</h3>' + near_links(st, city)) if near_links(st, city) else ''}
{('<h2>Also registered in ' + esc(city) + '</h2><p>These groups are on the official record too. We could not confirm enough detail from a website of their own to give them a full page.</p><ul class="cols">' + named + '</ul>') if named else ''}
<div class="prose"><h2>Adopting from a rescue in {esc(city)}</h2><p>Each group above is {'an IRS-registered charity' if irs(st) else 'on the ' + ext(reg['registry_url'], reg['agency']) + ' list'}. Open a rescue's page for its adoption steps, fees and a link to its adoptable animals. Most ask for an application before you meet an animal, then a phone call and a reference check.</p>
<p>New to this? Read <a href="/guides/how-rescue-adoption-works/">how rescue adoption works</a> and <a href="/guides/is-this-rescue-legitimate/">how to tell a rescue is legitimate</a>.</p></div>
<h2>Questions people ask</h2>{fh}
<p><a href="/{sslug}/">All rescues in {sname}</a> &middot; <a href="/dog-rescues/{sslug}/">Dog rescues in {sname}</a> &middot; <a href="/cat-rescues/{sslug}/">Cat rescues in {sname}</a></p>"""
        j = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Animal rescues in {city}, {sname}",
             "itemListElement": [{"@type": "ListItem", "position": i, "name": r["org"], "url": f"{SITE}/rescue/{r['slug']}/"} for i, r in enumerate(rs, 1)]}
        write(path, page(fit(f"Animal Rescues in {city}, {st}: {len(rs)} Dog & Cat Rescues | {BRAND}", f"Animal Rescues in {city}, {st}: {len(rs)} Dog & Cat Rescues", f"Animal Rescues in {city}, {st}"),
                         f"{len(rs)} dog and cat rescue groups in {city}, {sname}, each {checked(st)}. Adoptable pets, fees and how to apply.",
                         body, path, ld(j) + fj + crumbs_ld([("Home", "/"), (sname, f"/{sslug}/"), (city, path)])))


def build_kind_cities(kind):
    """/dog-rescues/<state>/<city>/: only where a city has enough rescues of that kind to make a full page."""
    K, plural, other = kind.capitalize(), kind + "s", ("cat" if kind == "dog" else "dog")
    for (st, city), rs in KIND_CITY[kind].items():
        reg, sname, sslug = REGS[st], STATES[st], slugify(STATES[st])
        path = kind_city_path(kind, st, city)
        rs = sorted(rs, key=lambda r: r["org"])
        only = sum(1 for r in rs if R.animal_word(r) == kind)
        fees = [r for r in rs if r.get("fees")]
        focus = [r for r in rs if r.get("focus")]
        near = nearby(st, city, rs, kind)
        fh, fj = faq_block([
            (f"How do I find a {kind} rescue near me in {city}?", f"The {len(rs)} groups on this page are based in {esc(city)} and take {plural}. Rescues in nearby towns often adopt to {esc(city)} homes too; see <a href=\"/{kind}-rescues/{sslug}/\">all {kind} rescues in {sname}</a>."),
            (f"How do I adopt a rescue {kind} in {city}?", f"Open a rescue's list of adoptable {plural}, send its application, and expect a phone or video call and a reference check. You then meet the {kind} with its foster family or at an adoption event."),
            (f"How much does a rescue {kind} cost in {city}?", (f"{len(fees)} of the {len(rs)} publish their fees, shown above. " if fees else "") + f"The fee usually covers spay or neuter, vaccines and a microchip, and is often higher for {'puppies' if kind == 'dog' else 'kittens'} than for adults."),
            (f"Can I foster a {kind} in {city}?", f"Yes. Rescues that keep their {plural} in foster homes can only take in as many as they have homes for. "
             + (f'See <a href="/foster/{sslug}/">rescues that need foster homes in {sname}</a>.' if st in FOSTER else 'Read <a href="/guides/fostering-for-a-rescue/">how fostering works</a>.')),
        ])
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/{kind}-rescues/">{K} rescues</a> / <a href="/{kind}-rescues/{sslug}/">{sname}</a> / {esc(city)}</div>
{banner(kind, f"{K} rescues in {esc(city)}, {sname}", f"{len(rs)} {badge(st)} rescue groups based in {esc(city)} that take {plural}. {only} work only with {plural}{('; ' + str(len(focus)) + ' describe a focus such as a breed, seniors or medical cases') if focus else ''}.")}
<ul class="list">{''.join(detail(r, kind) for r in rs)}</ul>
{('<h2>' + K + ' rescues near ' + esc(city) + '</h2><ul class="grid">' + ''.join(card(r, r["state"] != st, m) for r, m in near) + '</ul>') if near else ''}
{('<h3>Nearby cities with ' + kind + ' rescues</h3>' + near_links(st, city, kind)) if near_links(st, city, kind) else ''}
<div class="prose"><h2>Adopting a rescue {kind} in {esc(city)}</h2><p>Each group above is {'an IRS-registered charity' if irs(st) else 'on the ' + ext(reg['registry_url'], reg['agency']) + ' list'}, and we read its own website for its adoption steps and fees. Most {kind} rescues ask for an application first, so apply before you set your heart on one {kind}.</p></div>
<h2>Questions people ask</h2>{fh}
<p><a href="{city_path(st, city)}">All rescues in {esc(city)}</a> &middot; <a href="/{kind}-rescues/{sslug}/">{K} rescues in {sname}</a>{(' &middot; <a href="' + kind_city_path(other, st, city) + '">' + other.capitalize() + ' rescues in ' + esc(city) + '</a>') if (st, city) in KIND_CITY[other] else ''}</p>"""
        write(path, page(fit(f"{K} Rescues in {city}, {st}: {len(rs)} {K} Rescue Groups | {BRAND}", f"{K} Rescues in {city}, {st}: {len(rs)} {K} Rescue Groups", f"{K} Rescues in {city}, {st}"),
                         f"{len(rs)} {kind} rescues in {city}, {sname}, each {checked(st)}. Adoptable {plural}, adoption fees and how to apply.",
                         body, path, items_ld(f"{K} rescues in {city}, {sname}", rs) + fj + crumbs_ld([("Home", "/"), (f"{K} rescues", f"/{kind}-rescues/"), (sname, f"/{kind}-rescues/{sslug}/"), (city, path)])))


def build_foster():
    """/foster/ hub and one page per state: rescues that publish a foster application or their foster terms."""
    hub = []
    for st in sorted(FOSTER, key=lambda s: STATES[s]):
        rs = sorted(FOSTER[st], key=lambda r: (r["city"], r["org"]))
        sname, sslug, path = STATES[st], slugify(STATES[st]), f"/foster/{slugify(STATES[st])}/"
        dogs, cats = sum(takes(r, "dog") for r in rs), sum(takes(r, "cat") for r in rs)
        terms = sum(1 for r in rs if r.get("foster_terms"))
        apps = sum(1 for r in rs if r.get("foster_url"))
        ncity = len({r["city"] for r in rs})
        fh, fj = faq_block([
            (f"How do I foster a dog in {sname}?", f"Pick a rescue below that takes dogs ({dogs} of the {len(rs)} do), fill in its foster application and expect a phone call and often a home check. The rescue then matches you with a dog that suits your home."),
            (f"How do I foster a cat or kittens in {sname}?", f"{cats} of the rescues below take cats. Kitten season runs from spring to fall, when rescues need short-term homes for litters and nursing mothers most."),
            (f"Does fostering cost anything in {sname}?", "Usually not. The rescue stays the legal owner and normally pays for vet care, and most supply food, a crate and other supplies. You provide the home, the time and the rides to vet visits and adoption events."
             + (f" {terms} of the rescues here spell out their terms, shown under each name." if terms else "")),
            ("How long does fostering last?", "From a weekend to a few months. Many rescues also take short-term or emergency fosters, so tell them what you can offer."),
            ("Can I adopt the animal I foster?", "Most rescues let the foster family apply first. It is common enough to have a name: a foster fail."),
        ])
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/foster/">Foster</a> / {sname}</div>
{banner("foster", f"Foster a dog or cat in {sname}", f"{len(rs)} {badge(st)} rescue groups in {ncity} {sname} cities that are looking for foster homes. {dogs} take dogs and {cats} take cats.")}
<div class="prose"><p>A foster-based rescue can only save as many animals as it has foster homes. Each group below {'is an IRS-registered charity' if irs(st) else 'is on the state list'} and {'publishes a foster application' if apps == len(rs) else 'publishes a foster application or explains how fostering works with them'}. Open a rescue's page for the full picture, or go straight to its foster application.</p></div>
<ul class="list">{''.join(detail(r, foster=True) for r in rs)}</ul>
<div class="prose"><h2>What fostering involves</h2><p>You give a rescue animal a place to live until it is adopted. The rescue covers vet care and guides you; you learn what the animal is like in a home, which is exactly what adopters want to know. Read <a href="/guides/fostering-for-a-rescue/">fostering for a rescue: how it works and what it costs</a>.</p></div>
<h2>Questions people ask</h2>{fh}
<p><a href="/{sslug}/">All rescues in {sname}</a> &middot; <a href="/dog-rescues/{sslug}/">Dog rescues in {sname}</a> &middot; <a href="/cat-rescues/{sslug}/">Cat rescues in {sname}</a></p>"""
        write(path, page(fit(f"Foster a Dog or Cat in {sname}: {len(rs)} Rescues | {BRAND}", f"Foster a Dog or Cat in {sname}: {len(rs)} Rescues"),
                         f"{len(rs)} rescue groups in {sname} that need foster homes for dogs and cats, each {checked(st)}. What they provide and how to apply to foster.",
                         body, path, items_ld(f"Rescues that need foster homes in {sname}", rs) + fj + crumbs_ld([("Home", "/"), ("Foster", "/foster/"), (sname, path)])))
        hub.append(f'<li><a href="{path}">Foster in {sname}</a> ({len(rs)})</li>')
    total = sum(len(v) for v in FOSTER.values())
    fh, fj = faq_block([
        ("How do I find foster dogs near me?", "Choose your state above. Each state page lists the rescue groups that are asking for foster homes, by city, with a link to each one's foster application."),
        ("What does it mean to foster a dog?", "You care for a rescue dog in your home until it is adopted. The rescue remains the owner, pays the vet bills and usually supplies food and a crate."),
        ("How do I foster a cat?", "Apply to a rescue that takes cats. Many need homes for kittens too young to adopt, for nursing mother cats and for shy adults who need time in a quiet home."),
        ("Do I get paid to foster?", "No. Fostering is volunteering. The rescue covers the animal's costs, and what you spend yourself may be tax-deductible when the rescue is a 501(c)(3) charity; ask a tax preparer."),
        ("Can I foster if I rent, work full time or have pets?", "Often, yes. Rescues match animals to homes, so tell them your hours, your landlord's rules and what pets you have. Adult dogs and cats usually cope well with a working household."),
    ])
    body = f"""<div class="crumbs"><a href="/">Home</a> / Foster</div>
{banner("foster", "Foster a dog or cat near you", f"{total:,} rescue groups in {len(FOSTER)} states that are asking for foster homes, each checked against an official record.")}
<h2>Choose your state</h2><ul class="cols">{''.join(hub)}</ul>
<div class="prose"><h2>Why rescues need foster homes</h2><p>Most rescue groups have no building. Every dog or cat they take in lives with a volunteer foster family until it is adopted, so the number of foster homes sets the number of animals a rescue can save.</p>
<h2>What the rescue provides</h2><p>The rescue stays the legal owner. It normally pays for vet care and often supplies food, a crate, litter and medication. You provide a safe home, daily care, and rides to vet visits and adoption events.</p>
<h2>How to start</h2><ol><li>Choose your state and pick a rescue near you.</li><li>Fill in its foster application.</li><li>Expect a phone call and often a home check.</li><li>Tell the rescue what you can take: a dog, a cat, kittens, short-term only.</li><li>Bring your foster home and send the rescue photos and notes, which help it get adopted.</li></ol>
<p>Read the full guide: <a href="/guides/fostering-for-a-rescue/">fostering for a rescue</a>. Not ready for months? See rescues that offer <a href="/foster/foster-to-adopt/">foster-to-adopt and weekend fostering</a>.</p></div>
<h2>Questions people ask</h2>{fh}"""
    write("/foster/", page("Foster Dogs & Cats Near Me: Rescues That Need Foster Homes",
                           f"Find rescues near you that need foster homes. {total:,} rescue groups in {len(FOSTER)} states, with what each provides and how to apply to foster a dog or cat.",
                           body, "/foster/", fj + crumbs_ld([("Home", "/"), ("Foster", "/foster/")])))


# ---------------------------------------------------------------- program spotlights (Ward, Dec 8 2026)
# Three kinds of program a rescue says it runs, each with its own pages: adoption events, community-cat work (trap-neuter-return,
# barn cats) and ways to try before adopting (foster-to-adopt, weekend fostering). A rescue is listed only on its own words: the
# events page it publishes, or a sentence in its record that says it does this and does not say it does not.
PROGRAM_MIN = 5     # a state gets its own program page with this many rescues; smaller states are listed on the hub page
_NEG = re.compile(r"\b(no|not|never|cannot|can't|don't|doesn't|unable|without|except|longer)\b", re.I)
_PROG_FIELDS = ("services", "special", "focus", "foster_terms", "meet", "process", "about")


def _said(r, pat):
    """The rescue's own sentence that matches, or '' when there is none or it is a denial."""
    for k in _PROG_FIELDS:
        v = r.get(k)
        for chunk in (v if isinstance(v, list) else [v]):
            for sent in re.split(r"(?<=[.!?;])\s+", str(chunk or "")):
                if pat.search(sent) and not _NEG.search(sent):
                    return " ".join(sent.split())
    return ""


_CATS_PAT = re.compile(r"\btnr\b|trap[- ,/]*neuter|community cats?|barn cats?|working cats?|feral cat|cat colon", re.I)
_TRY_PAT = re.compile(r"foster[- ]to[- ]adopt|trial adoption|trial period|weekend foster|short[- ]term foster|sleepover|emergency foster", re.I)
PROGRAMS = {
    "events": {"base": "/adoption-events/", "art": "events", "crumb": "Adoption events", "match": lambda r: "yes" if r.get("events_url") else ""},
    "cats": {"base": "/community-cats/", "art": "barn", "crumb": "Community cats", "match": lambda r: _said(r, _CATS_PAT) if takes(r, "cat") else ""},
    "try": {"base": "/foster/foster-to-adopt/", "art": "foster", "crumb": "Foster-to-adopt", "match": lambda r: _said(r, _TRY_PAT)},
}
_PUP_PAT, _KIT_PAT = re.compile(r"\bpuppies\b", re.I), re.compile(r"\bkittens?\b", re.I)
_NO_SURR = re.compile(r"(does not|do not|doesn't|don't|cannot|can't|unable to|no longer) (take|accept)|not accept(ed|ing)|no owner surrender|closed to|currently closed|not currently|on hold|paused|suspended|works only with|only (takes|accepts) (animals |dogs |cats )?from (shelters|pounds)", re.I)
PROGRAMS.update({
    "puppies": {"base": "/puppy-rescues/", "art": "puppy", "crumb": "Puppy rescues", "match": lambda r: _said(r, _PUP_PAT) if takes(r, "dog") else ""},
    "kittens": {"base": "/kitten-rescues/", "art": "kitten", "crumb": "Kitten rescues", "match": lambda r: _said(r, _KIT_PAT) if takes(r, "cat") else ""},
    "volunteer": {"base": "/volunteer/", "art": "volunteer", "crumb": "Volunteer", "match": lambda r: "yes" if (r.get("volunteer_url") or r.get("volunteer_roles")) else ""},
    "surrender": {"base": "/surrender-a-pet/", "art": "rehome", "crumb": "Surrender or rehome", "match": lambda r: (" ".join(str(r["surrender"]).split()) if r.get("surrender") and not _NO_SURR.search(str(r["surrender"])) else "")},
})
HUB_KEYS = ("events", "cats", "puppies", "kittens", "volunteer", "surrender")
PROG = {k: {} for k in PROGRAMS}
for _r in GOOD:
    for _k, _p in PROGRAMS.items():
        _m = _p["match"](_r)
        if _m:
            _r["_" + _k] = _m
            PROG[_k].setdefault(_r["state"], []).append(_r)


def prog_links(st, skip=None):
    """Links to every program page this state has."""
    sslug = slugify(STATES[st])
    return [f'<a href="{PROGRAMS[k]["base"]}{sslug}/">{PROGRAMS[k]["crumb"]} in {STATES[st]}</a>' for k in HUB_KEYS if k != skip and len(PROG[k].get(st, [])) >= PROGRAM_MIN]


def prog_card(r, key):
    """One rescue on a program page: what it is, the words that put it here, and where to go."""
    aw = R.animal_word(r)
    tags = f'<span class="tag">{esc(r.get("animals") or "Dogs and cats")}</span>' + ('<span class="tag o">Foster homes</span>' if r.get("foster_based", True) else '<span class="tag o">Adoption center</span>') + fact_tags(r)
    bits, links = [], [f'<a href="/rescue/{r["slug"]}/">Full details</a>']
    if key == "events":
        if r.get("meet"): bits.append("<b>Meeting their animals:</b> " + esc(excerpt(r["meet"], 40)))
        if r.get("serves"): bits.append("<b>Serves:</b> " + esc(r["serves"]))
        links.append(ext(r["events_url"], "Its events page"))
        if r.get("adopt_url"): links.append(ext(r["adopt_url"], f"Adoptable {aw}s"))
    elif key == "volunteer":
        roles = r.get("volunteer_roles")
        if roles: bits.append("<b>Volunteers help with:</b> " + esc(", ".join(str(x) for x in roles) if isinstance(roles, list) else str(roles)))
        if r.get("serves"): bits.append("<b>Area:</b> " + esc(r["serves"]))
        if r.get("volunteer_url"): links.append(ext(r["volunteer_url"], "Volunteer sign-up"))
        if r.get("foster_url"): links.append(ext(r["foster_url"], "Foster application"))
    elif key == "surrender":
        bits.append("<b>Its policy on taking pets in:</b> " + esc(excerpt(r["_surrender"], 60)))
        if r.get("serves"): bits.append("<b>Area:</b> " + esc(r["serves"]))
        links.append(ext(r["url"], "Its website"))
    else:
        bits.append("<b>In its own words:</b> " + esc(excerpt(r["_" + key], 45)))
        if r.get("serves"): bits.append("<b>Serves:</b> " + esc(r["serves"]))
        if key == "try" and r.get("foster_url"): links.append(ext(r["foster_url"], "Foster application"))
        if key in ("cats", "kittens") and r.get("adopt_url"): links.append(ext(r["adopt_url"], "Adoptable cats and kittens" if key == "kittens" else "Adoptable cats"))
        if key == "puppies" and r.get("adopt_url"): links.append(ext(r["adopt_url"], "Adoptable dogs and puppies"))
    return (f'<li class="card"><h3><a href="/rescue/{r["slug"]}/">{esc(r["org"])}</a></h3><p class="small">{esc(r["city"])}, {r["state"]}</p><p>{tags}</p>'
            f'<p>{esc(excerpt(r.get("about"), 40))}</p>' + "".join(f'<p class="small">{b}</p>' for b in bits) + f'<p>{" &middot; ".join(links)}</p></li>')


def _prog_state_list(key, states):
    out = []
    for st in states:
        rs = sorted(PROG[key][st], key=lambda r: (r["city"], r["org"]))
        out.append(f'<h3 id="{slugify(STATES[st])}">{STATES[st]}</h3><ul class="list">{"".join(prog_card(r, key) for r in rs)}</ul>')
    return "".join(out)


MORE_T = {
    "puppies": dict(
        h1="Puppy rescues near you", hub_title="Puppy Rescue Near Me: Adopt a Rescue Puppy by State",
        hub_desc="Find a puppy rescue near you. {n:,} rescue groups in {s} states that say they take in puppies, each checked against an official record.",
        lede="{n:,} rescue groups in {s} states say they take in and place puppies: litters pulled from shelters, pregnant dogs, and orphans raised by foster families. Each is checked against an official record.",
        st_h1="Puppy rescues in {sname}", st_title=("Puppy Rescues in {sname}: {n} Rescues With Puppies | {b}", "Puppy Rescues in {sname}: {n} Rescues With Puppies", "Puppy Rescues in {sname}: {n} Rescues", "Puppy Rescues in {sname}"),
        st_desc="{n} rescue groups in {sname} that take in puppies, each {chk}. See adoptable puppies, adoption fees and how to apply.",
        st_lede="{n} {badge} rescue groups in {c} {sname} cities say they take in puppies. Under each name is the rescue's own wording, and a link to the dogs and puppies it has now.",
        prose='<div class="prose"><h2>Adopting a puppy from a rescue</h2><p>Rescue puppies usually grow up in a foster home, not a kennel, so someone can tell you how the puppy sleeps, plays and copes with being left. Most are adopted from about eight weeks old, already vaccinated for their age and microchipped, with spay or neuter surgery either done or written into the contract.</p>'
              '<h2>How to give yourself the best chance</h2><ol><li>Apply before a litter is posted. Puppies draw many applications, and rescues start with the ones already approved.</li><li>Open the rescue\'s list of adoptable dogs; puppies are listed there with their ages.</li><li>Be honest about your hours. Young puppies need someone home at midday.</li><li>Ask how big the parents are, if known. Rescues often can only estimate adult size.</li></ol>'
              '<p>A rescue never sells puppies from a parking lot or asks for a deposit by gift card. Read <a href="/guides/is-this-rescue-legitimate/">how to tell a rescue is legitimate</a> and <a href="/guides/rescue-adoption-fees/">what adoption fees cover</a>.</p></div>',
        faqs=lambda sname, n: [
            (f"Where can I adopt a puppy near me{' in ' + sname if sname else ''}?", f"{n:,} rescue groups {'on this page' if sname else 'listed here'} say they take in puppies. Open a rescue's adoptable dogs list to see which puppies it has today, since litters come and go within weeks."),
            ("How much does a rescue puppy cost?", "Each rescue sets its own fee, and puppy fees are usually higher than adult fees because puppies need several rounds of vaccines. The fee normally covers those, a microchip and spay or neuter surgery."),
            ("How old are rescue puppies when they go home?", "Usually eight weeks or older. Many states set a minimum age, and good rescues keep litters with their mother until then."),
            ("Why is it harder to adopt a puppy than an adult dog?", "Demand. A rescue may get dozens of applications for one litter, so it helps to be approved in advance and open to more than one puppy."),
            ("Do rescues know what breed a puppy is?", "Often only roughly. Unless the parents are known, breed and adult size are an informed guess, and the rescue should say so."),
        ]),
    "kittens": dict(
        h1="Kitten rescues near you", hub_title="Kitten Rescue Near Me: Kittens for Adoption by State",
        hub_desc="Find a kitten rescue near you. {n:,} rescue groups in {s} states that say they take in kittens, each checked against an official record.",
        lede="{n:,} rescue groups in {s} states say they take in kittens: orphaned litters, bottle babies and mother cats with their young, raised in foster homes until they are old enough to adopt. Each is checked against an official record.",
        st_h1="Kitten rescues in {sname}", st_title=("Kitten Rescues in {sname}: {n} Rescues With Kittens | {b}", "Kitten Rescues in {sname}: {n} Rescues With Kittens", "Kitten Rescues in {sname}: {n} Rescues", "Kitten Rescues in {sname}"),
        st_desc="{n} rescue groups in {sname} that take in kittens, each {chk}. See kittens for adoption, adoption fees and how to apply.",
        st_lede="{n} {badge} rescue groups in {c} {sname} cities say they take in kittens. Under each name is the rescue's own wording, and a link to the cats and kittens it has now.",
        prose='<div class="prose"><h2>Adopting a kitten from a rescue</h2><p>Kitten season runs from spring into fall, when rescues take in litter after litter and have the most kittens to place. Rescue kittens are raised in foster homes, handled every day, and usually adopted from eight weeks old or once they reach two pounds, which is when they can be spayed or neutered.</p>'
              '<h2>What to expect</h2><ol><li>Open the rescue\'s list of adoptable cats; kittens are listed with their ages.</li><li>Many rescues adopt kittens in pairs, or to a home that already has a young cat. A single kitten left alone all day is hard on the kitten and on your furniture.</li><li>Expect an application and often an indoor-only promise in the contract.</li><li>In winter there are fewer kittens. Ask to be told when the next litters are ready.</li></ol>'
              '<p>Found kittens outside? Do not move them straight away: the mother is often nearby. A rescue that works with <a href="/community-cats/">community cats</a> can tell you what to do. Thinking of helping? Kitten fostering is the biggest need: see <a href="/foster/">rescues that need foster homes</a>.</p></div>',
        faqs=lambda sname, n: [
            (f"Where can I find kittens for adoption near me{' in ' + sname if sname else ''}?", f"{n:,} rescue groups {'on this page' if sname else 'listed here'} say they take in kittens. Open a rescue's adoptable cats list for the kittens it has now; there are most between spring and fall."),
            ("Why do rescues want kittens adopted in pairs?", "Kittens learn manners and burn off energy with each other. Two usually settle faster and cause less trouble than one, and many rescues lower the fee for a pair."),
            ("How much does a rescue kitten cost?", "Each rescue sets its own fee. It normally covers spay or neuter surgery, age-appropriate vaccines, a microchip and often a test for feline leukemia."),
            ("How old does a kitten have to be to adopt?", "Usually at least eight weeks and two pounds, the size at which most vets will spay or neuter."),
            ("I found a litter of kittens. What should I do?", "Watch from a distance first; the mother may be out hunting. Then call a rescue that works with community cats before moving them."),
        ]),
    "volunteer": dict(
        h1="Volunteer at an animal rescue near you", hub_title="Animal Rescue Volunteer Near Me: Dog & Cat Rescues",
        hub_desc="Volunteer at an animal rescue near you. {n:,} dog and cat rescue groups in {s} states that ask for volunteers, with the jobs they need done.",
        lede="{n:,} rescue groups in {s} states ask for volunteers on their own websites. Most have no paid staff at all, so volunteers do everything: transport, events, photos, paperwork and fostering. Each group is checked against an official record.",
        st_h1="Volunteer at an animal rescue in {sname}", st_title=("Volunteer at an Animal Rescue in {sname}: {n} Groups | {b}", "Volunteer at an Animal Rescue in {sname}: {n} Groups", "Animal Rescue Volunteering in {sname}: {n} Groups", "Animal Rescue Volunteering in {sname}"),
        st_desc="{n} dog and cat rescue groups in {sname} that ask for volunteers, each {chk}. The jobs they need done and where to sign up.",
        st_lede="{n} {badge} rescue groups in {c} {sname} cities ask for volunteers. Where a rescue lists the jobs it needs done, they are shown under its name, with a link to its sign-up page.",
        prose='<div class="prose"><h2>What rescue volunteers do</h2><p>Because most rescues have no building, the work is not only walking dogs. Rescues need drivers to move animals from shelters to foster homes and vet visits, people to run adoption events, photographers and writers for adoption listings, application screeners, home visitors, fundraisers, and above all foster homes.</p>'
              '<h2>How to start</h2><ol><li>Pick a rescue near you and open its volunteer page.</li><li>Fill in its form. Some rescues ask for an orientation session or a minimum age, often 16 or 18, or an adult alongside a younger volunteer.</li><li>Say plainly how many hours you have. Two reliable hours a week is worth more than a big promise.</li><li>Offer what you already do well: bookkeeping, photography, a pickup truck, a spare room.</li></ol>'
              '<p>The most useful single thing is fostering: see <a href="/foster/">rescues that need foster homes</a>, or try a weekend first with <a href="/foster/foster-to-adopt/">short-term fostering</a>.</p></div>',
        faqs=lambda sname, n: [
            (f"Where can I volunteer with animals near me{' in ' + sname if sname else ''}?", f"{n:,} dog and cat rescue groups {'on this page' if sname else 'listed here'} ask for volunteers on their own websites. Each listing links to the rescue's sign-up page."),
            ("Can I volunteer at a rescue with no experience?", "Yes. Rescues train new volunteers, and many jobs, such as driving, events and paperwork, need reliability more than animal experience."),
            ("How old do you have to be to volunteer at an animal rescue?", "It varies by rescue. Many set a minimum of 16 or 18 for handling animals and welcome younger volunteers with a parent. The rescue's volunteer page says."),
            ("Can I volunteer from home?", "Often. Screening applications, writing adoption listings, social media, fundraising and fostering are all done from home."),
            ("Do volunteer hours at a rescue count for school or court-ordered service?", "Ask the rescue first. Many sign off school service hours; fewer accept court-ordered hours."),
        ]),
    "surrender": dict(
        h1="Surrender or rehome a dog or cat near you", hub_title="Surrender or Rehome a Dog or Cat Near Me: Rescue Help",
        hub_desc="Need to surrender or rehome a dog or cat? {n:,} rescue groups in {s} states that say they take pets from owners, with each one's policy.",
        lede="{n:,} rescue groups in {s} states say they take dogs or cats from owners who can no longer keep them, or help owners rehome. Each rescue's own policy is shown under its name. Space is always limited, so contact them early.",
        st_h1="Surrender or rehome a dog or cat in {sname}", st_title=("Surrender or Rehome a Pet in {sname}: {n} Rescues | {b}", "Surrender or Rehome a Pet in {sname}: {n} Rescues", "Surrender or Rehome a Pet in {sname}"),
        st_desc="{n} rescue groups in {sname} that say they take dogs or cats from owners or help with rehoming, each {chk}. Each rescue's policy and how to ask.",
        st_lede="{n} {badge} rescue groups in {c} {sname} cities say they take pets from owners or help with rehoming. Each one's policy is shown in its own words. None can promise a place, so ask more than one.",
        prose='<div class="prose"><h2>Before you surrender</h2><p>If the problem is money, housing or behavior, ask the rescue about help to keep your pet first. Many groups know of pet food pantries, low-cost vet care, short-term foster care during a crisis, and trainers. It is always worth one phone call.</p>'
              '<h2>How surrender to a rescue works</h2><ol><li>Contact the rescue well before your deadline. Most have a waiting list, because every animal needs a foster home to go to.</li><li>Fill in its surrender form honestly: age, health, vet records, behavior with children and other animals, and any bite history. An accurate picture gets your pet a home that lasts.</li><li>Some rescues ask for a surrender fee or the vet records. Breed rescues usually take only their breed.</li><li>If the rescue cannot take your pet, ask about a courtesy listing, where the pet stays with you while the rescue advertises it.</li></ol>'
              '<p>Never give a pet away free to a stranger online, and never abandon one. Your county animal shelter is the place of last resort and must be told the truth about the animal. Read <a href="/guides/rehoming-a-pet-responsibly/">how to rehome a pet responsibly</a>.</p></div>',
        faqs=lambda sname, n: [
            (f"Where can I surrender my dog or cat{' in ' + sname if sname else ''}?", f"{n:,} rescue groups {'on this page' if sname else 'listed here'} say they take pets from owners or help rehome them. Each has limited space, so contact several, and your county animal shelter as well."),
            ("Can I surrender a pet for free?", "Sometimes. Some rescues ask for a surrender fee to help cover vet care, and some waive it. The policy shown under each rescue is what it says on its own website; ask when you contact it."),
            ("What is the difference between surrendering and rehoming?", "Surrendering hands ownership to a rescue or shelter, which then finds the home. Rehoming means you find and choose the new home yourself, sometimes with a rescue advertising the pet for you."),
            ("Will a rescue take my pet today?", "Rarely. Rescues depend on foster homes, so most have a waiting list. If you are out of time, call your county animal shelter."),
            ("I adopted from a rescue and cannot keep the animal. What do I do?", "Contact that rescue first. Most adoption contracts require the animal to come back to it, and it will take its own animals back."),
        ]),
}


def build_programs():
    # ---- adoption events and community cats: a hub, and a page per state with enough rescues
    T = {
        "events": dict(
            h1="Pet adoption events near you", hub_title="Pet Adoption Events Near Me: Rescues That Hold Them",
            hub_desc="Find pet adoption events near you. {n:,} rescue groups in {s} states that publish an events calendar, each checked against an official record.",
            lede="{n:,} rescue groups in {s} states publish a calendar of adoption events, meet-and-greets and fundraisers. Each is checked against an official record.",
            st_h1="Pet adoption events in {sname}", st_title=("Pet Adoption Events in {sname}: {n} Rescues That Hold Them | {b}", "Pet Adoption Events in {sname}: {n} Rescues That Hold Them", "Pet Adoption Events in {sname}: {n} Rescues", "Pet Adoption Events in {sname}"),
            st_desc="{n} rescue groups in {sname} that hold adoption events, each {chk}. Where to meet adoptable dogs and cats, with a link to each events calendar.",
            st_lede="{n} {badge} rescue groups in {c} {sname} cities publish an events calendar. Dates change weekly, so each listing links straight to the rescue's own events page.",
            prose='<div class="prose"><h2>How rescue adoption events work</h2><p>Most rescues have no building, so events are where you meet their animals. Foster families bring dogs and cats to a pet store, a park or a brewery for a few hours. You can meet several animals, talk to the people who live with them, and often start an application on the spot.</p>'
                  '<h2>Before you go</h2><ol><li>Open the rescue\'s events page for this week\'s date, place and time. We link to it and do not copy dates, because they change.</li><li>Look at its adoptable animals first and note who you want to meet.</li><li>Many rescues only finish an adoption at an event if your application is already approved, so apply ahead when you can.</li><li>Bring everyone in the household, and ask before bringing your own dog.</li></ol>'
                  '<p>New to this? Read <a href="/guides/how-rescue-adoption-works/">how rescue adoption works</a>.</p></div>',
            faqs=lambda sname, n: [
                (f"Where are pet adoption events near me{' in ' + sname if sname else ''}?", f"The {n:,} rescue groups {'on this page' if sname else 'listed here'} each publish an events calendar. Open a rescue's events page for this week's dates and places; pet stores, farmers markets and breweries are the usual hosts."),
                ("Can I take a pet home the same day from an adoption event?", "Sometimes. Many rescues need an approved application, a vet reference and sometimes a home visit first, so applying before the event is the surest way."),
                ("Are adoption events free to attend?", "Yes. You pay only the rescue's adoption fee if you adopt, which normally covers spay or neuter surgery, vaccines and a microchip."),
                ("Why don't you list the event dates here?", "Dates, places and which animals attend change every week. The rescue's own calendar is the only reliable source, so each listing links to it."),
                ("Can I meet a rescue animal without going to an event?", "Usually. Most rescues arrange a meeting at the foster home or a public place once your application is approved."),
            ]),
        "cats": dict(
            h1="Community cat, TNR and barn cat programs near you", hub_title="TNR & Community Cat Programs Near Me, Barn Cat Rescues",
            hub_desc="Find trap-neuter-return, community cat and barn cat programs near you. {n:,} rescue groups in {s} states, each checked against an official record.",
            lede="{n:,} rescue groups in {s} states say they work with community cats: trap-neuter-return for outdoor colonies, or barn and working cat placement. Each is checked against an official record.",
            st_h1="Community cat, TNR and barn cat programs in {sname}", st_title=("TNR & Community Cat Programs in {sname}: {n} Rescues | {b}", "TNR & Community Cat Programs in {sname}: {n} Rescues", "TNR & Community Cat Programs in {sname}"),
            st_desc="{n} rescue groups in {sname} that work with community cats: trap-neuter-return, colony care and barn cat placement. Each {chk}.",
            st_lede="{n} {badge} rescue groups in {c} {sname} cities say they work with outdoor and community cats. Under each name is the rescue's own description of what it does.",
            prose='<div class="prose"><h2>What these programs do</h2><p><b>Trap-neuter-return (TNR)</b> means humanely trapping outdoor cats, having them spayed or neutered and vaccinated, and returning them to where they live. The colony stops growing and settles down. <b>Barn cat</b> or <b>working cat</b> programs place cats that are not suited to life indoors with farms, stables, warehouses and shops, where they get shelter and food and keep rodents down.</p>'
                  '<h2>How to get help with outdoor cats</h2><ol><li>Contact a rescue below that serves your area and say how many cats there are and whether any have a tipped ear, the sign a cat is already fixed.</li><li>Ask whether it lends traps, books the surgery, or does the trapping.</li><li>Keep feeding on a schedule, which makes trapping far easier.</li><li>Kittens young enough to tame may be taken into foster care; ask.</li></ol>'
                  '<p>Each rescue sets its own area and capacity, and many are run by a handful of volunteers, so confirm on its website what it can take on.</p></div>',
            faqs=lambda sname, n: [
                (f"Who do I call about stray or feral cats{' in ' + sname if sname else ''}?", f"Start with a rescue {'below' if sname else 'in your state'} that runs a trap-neuter-return program. {n:,} groups {'in ' + sname + ' ' if sname else ''}listed here say they work with community cats. Your county animal services office is the other place to ask."),
                ("What is TNR?", "Trap-neuter-return. Outdoor cats are trapped, spayed or neutered, vaccinated, ear-tipped so they can be recognised, and returned to their territory."),
                ("How do I get a barn cat?", "Ask a rescue with a barn cat or working cat program. Expect to keep the cats confined in a large crate for two to four weeks so they learn where home is, and to provide daily food, water and shelter."),
                ("Does TNR cost anything?", "It depends on the rescue. Some cover the surgery, some ask for a donation, and some lend traps and point you to a low-cost clinic."),
                ("Can a feral cat become a pet?", "Adult feral cats rarely do. Young kittens and friendly strays often can, which is why rescues sort them at trapping time."),
            ]),
    }
    T.update(MORE_T)
    icons = {"events": ("meet", "apply"), "cats": ("check", "search"), "puppies": ("home", "apply"), "kittens": ("home", "apply"), "volunteer": ("guide", "apply"), "surrender": ("check", "apply")}
    for _k, _ic in icons.items():   # a small picture beside each section heading
        _parts = T[_k]["prose"].split("<h2>")
        T[_k]["prose"] = _parts[0] + "".join("<h2>" + (art(_ic[i], 44) + " " if i < len(_ic) else "") + x for i, x in enumerate(_parts[1:]))
    for key in HUB_KEYS:
        P, t = PROGRAMS[key], T[key]
        base = P["base"]
        big = sorted((st for st in PROG[key] if len(PROG[key][st]) >= PROGRAM_MIN), key=lambda s: STATES[s])
        small = sorted((st for st in PROG[key] if len(PROG[key][st]) < PROGRAM_MIN), key=lambda s: STATES[s])
        total = sum(len(v) for v in PROG[key].values())
        hub = []
        for st in big:
            rs = sorted(PROG[key][st], key=lambda r: (r["city"], r["org"]))
            sname, sslug = STATES[st], slugify(STATES[st])
            path = f"{base}{sslug}/"
            fh, fj = faq_block(t["faqs"](sname, len(rs)))
            also = [f'<a href="/{sslug}/">All rescues in {sname}</a>', f'<a href="/cat-rescues/{sslug}/">Cat rescues in {sname}</a>' if key in ("cats", "kittens") else f'<a href="/dog-rescues/{sslug}/">Dog rescues in {sname}</a>']
            if st in FOSTER: also.append(f'<a href="/foster/{sslug}/">Foster in {sname}</a>')
            also += prog_links(st, key)
            body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="{base}">{P['crumb']}</a> / {sname}</div>
{banner(P['art'], t['st_h1'].format(sname=sname), t['st_lede'].format(n=len(rs), badge=badge(st), c=len({r['city'] for r in rs}), sname=sname))}
<ul class="list">{''.join(prog_card(r, key) for r in rs)}</ul>
{t['prose']}
<h2>Questions people ask</h2>{fh}
<p>{' &middot; '.join(also)}</p>"""
            write(path, page(fit(*(x.format(sname=sname, n=len(rs), b=BRAND) for x in t["st_title"])), t["st_desc"].format(n=len(rs), sname=sname, chk=checked(st)), body, path,
                             items_ld(t["st_h1"].format(sname=sname), rs) + fj + crumbs_ld([("Home", "/"), (P["crumb"], base), (sname, path)])))
            hub.append(f'<li><a href="{path}">{sname}</a> ({len(rs)})</li>')
        fh, fj = faq_block(t["faqs"]("", total))
        more = (f'<h2>More states</h2><p>These states have fewer than {PROGRAM_MIN} such rescues so far, so they are listed here.</p>' + _prog_state_list(key, small)) if small else ""
        body = f"""<div class="crumbs"><a href="/">Home</a> / {P['crumb']}</div>
{banner(P['art'], t['h1'], t['lede'].format(n=total, s=len(PROG[key])))}
<h2>Choose your state</h2><ul class="cols">{''.join(hub)}</ul>
{t['prose']}
{more}
<h2>Questions people ask</h2>{fh}"""
        write(base, page(t["hub_title"], t["hub_desc"].format(n=total, s=len(PROG[key])), body, base, fj + crumbs_ld([("Home", "/"), (P["crumb"], base)])))
    # ---- try before you adopt: one national page in the foster section, every rescue grouped by state
    key, base = "try", PROGRAMS["try"]["base"]
    states = sorted(PROG[key], key=lambda s: STATES[s])
    allrs = [r for st in states for r in sorted(PROG[key][st], key=lambda r: (r["city"], r["org"]))]
    fh, fj = faq_block([
        ("What is foster-to-adopt?", "You take the animal home as its foster carer for a set trial, often one to two weeks. If it is a good match you complete the adoption; if not, it goes back to the rescue with no hard feelings and better notes for the next family."),
        ("Can I foster a dog just for a weekend?", "Some rescues ask for exactly that. A weekend or sleepover foster gives a dog a break, tells the rescue how it behaves in a home, and suits people who cannot commit for months."),
        ("Is a trial adoption the same as fostering?", "Close. In both the rescue stays the legal owner until the adoption is signed. A trial is aimed at one family deciding; fostering means caring for the animal until any adopter is found."),
        ("Does foster-to-adopt cost anything?", "Rescues differ. Some take the adoption fee as a deposit at the start, others only when you adopt. The rescue's page says which."),
        ("What if I foster and want to keep the animal?", "Tell the rescue. Foster families are usually first in line to adopt."),
    ])
    body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/foster/">Foster</a> / Foster-to-adopt</div>
{banner("foster", "Foster-to-adopt and weekend fostering", f"{len(allrs):,} rescue groups in {len(states)} states that say they offer a trial before adopting, or short-term, weekend and emergency fostering. Under each name is the rescue's own wording.")}
<p><b>Jump to a state:</b> {' &middot; '.join(f'<a href="#{slugify(STATES[st])}">{STATES[st]}</a> ({len(PROG[key][st])})' for st in states)}</p>
<div class="prose"><h2>Try before you commit</h2><p>Not sure a dog or cat will fit your home, your other pets or your schedule? These rescues let you find out first. <b>Foster-to-adopt</b> and <b>trial adoption</b> give you a week or two with the animal before the adoption is final. <b>Weekend, sleepover and short-term fostering</b> ask for a few days, with no plan to adopt at all.</p>
<p>It works for the animal too: a rescue learns more from two days in a home than from two months in a kennel. Want the longer version? See <a href="/foster/">rescues that need foster homes in your state</a> and the guide to <a href="/guides/fostering-for-a-rescue/">fostering for a rescue</a>.</p></div>
{_prog_state_list(key, states)}
<h2>Questions people ask</h2>{fh}"""
    write(base, page("Foster-to-Adopt & Weekend Fostering: Rescues Near Me", f"{len(allrs):,} rescue groups that offer foster-to-adopt, trial adoption, or weekend and short-term fostering, by state, each checked against an official record.",
                     body, base, items_ld("Rescues that offer foster-to-adopt or short-term fostering", allrs) + fj + crumbs_ld([("Home", "/"), ("Foster", "/foster/"), ("Foster-to-adopt", base)])))


# ---------------------------------------------------------------- shop (Ward, Dec 8 2026: a shop page like the shelter sites, for affiliate income later)
SHOP_SECTIONS = [
    ("Bringing home a rescue dog", "dog", "The basics for the first week. Ask the foster family what the dog eats and sleeps in now, and match it.", [
        ("Crate", "dog crate", "Most foster homes crate-train. Keeping the routine helps a dog settle."),
        ("Dog bed", "dog bed", "Somewhere of their own from the first night."),
        ("Collar and ID tag", "dog collar id tag", "Put your phone number on before the first walk. New dogs bolt."),
        ("Martingale collar or harness", "martingale dog collar", "Many rescues require one: a frightened dog can back out of a flat collar."),
        ("Leash", "dog leash 6 ft", "A plain 6-foot leash. Skip retractable ones at first."),
        ("Food and water bowls", "dog food water bowls", "Stainless steel is easy to keep clean."),
        ("Dog food", "dog food", "Start with what the foster fed, then switch slowly over a week."),
        ("Chew toys", "dog chew toys", "Gives a stressed dog something to do."),
        ("Baby gate", "pet gate", "Lets you introduce the house, and your other pets, one room at a time."),
        ("Enzyme cleaner", "pet enzyme cleaner", "Accidents happen in the first weeks, even with house-trained dogs."),
    ]),
    ("Bringing home a rescue cat or kitten", "cat", "Set up one quiet room first and let your cat come out when ready.", [
        ("Cat carrier", "cat carrier", "You need one to bring your cat home and for every vet visit."),
        ("Litter box", "cat litter box", "One per cat, plus one extra if you can."),
        ("Cat litter", "cat litter", "Ask the foster which kind your cat is used to."),
        ("Scratching post", "cat scratching post", "Tall and sturdy saves your couch."),
        ("Cat food", "cat food", "Start with what the foster fed, then switch slowly."),
        ("Food and water bowls", "cat food water bowls", "Wide, shallow bowls are easiest on whiskers."),
        ("Wand toy", "cat wand toy", "The quickest way to make friends with a shy cat."),
        ("Cat bed or hideaway", "cat bed cave", "Shy cats settle faster with a place to hide."),
        ("Kitten food", "kitten food", "Kittens need kitten food until about a year old."),
    ]),
    ("A foster home starter kit", "foster", "The rescue usually supplies food and vet care. These are the things foster families say they end up buying.", [
        ("Playpen", "pet playpen", "A safe space for puppies, kittens or a dog recovering from surgery."),
        ("Washable pee pads", "washable dog pee pads", "For puppies and for dogs who have never lived indoors."),
        ("Kitten milk replacer and bottles", "kitten milk replacer", "Only if you take bottle babies. Ask the rescue first; most supply it."),
        ("Kitchen scale", "digital kitchen scale", "Weighing kittens and puppies daily is how you catch trouble early."),
        ("Heating pad for pets", "pet heating pad", "Young kittens cannot keep themselves warm."),
        ("Slip lead", "slip lead dog", "The fastest way to secure a dog on transport days."),
        ("Lint rollers", "pet hair lint roller", "You will want them before adoption events."),
        ("Old towels and blankets", "pet blankets", "You never have enough. Thrift stores work too."),
    ]),
]


def build_shop():
    import shop as S
    rel = "sponsored noopener" if S.AFFILIATE else "nofollow noopener"
    note = (f"When you buy through these links, {S.STORE} pays {esc(BRAND)} a small commission. It costs you nothing extra and helps keep this site free."
            if S.AFFILIATE else
            f"These are ordinary links to {S.STORE}. We do not earn anything from them today. In the future we may earn a small commission that helps keep {esc(BRAND)} running, and this note will say so when that happens.")
    parts = [f'<div class="crumbs"><a href="/">Home</a> / Shop</div>',
             banner("shop", "Shop: what you need for a rescue pet", "Short, practical lists for a new rescue dog, a rescue cat or kitten, and a foster home. Buy anywhere you like, or ask your rescue: many keep a wish list."),
             f'<div class="note">{note}</div>']
    for head, key, intro, items in SHOP_SECTIONS:
        parts.append(f'<h2 id="{key}">{art({"dog": "puppy", "cat": "kitten", "foster": "foster"}[key], 56)} {esc(head)}</h2><p>{esc(intro)}</p><ul class="grid">')
        for name, q, why in items:
            parts.append(f'<li class="card"><h3>{esc(name)}</h3><p>{esc(why)}</p><p><a href="{esc(S.link(q))}" rel="{rel}" target="_blank" data-shop="{esc(q)}">Shop {esc(name.lower())} &rarr;</a></p></li>')
        parts.append("</ul>")
    fh, fj = faq_block([
        ("What do I need before bringing a rescue dog home?", "A crate or bed, a collar with an ID tag, a secure harness or martingale collar, a leash, bowls and the food the foster family has been feeding. Have them ready before pickup day."),
        ("What do I need for a new rescue cat?", "A carrier, a litter box and the litter the cat already uses, food, bowls, a scratching post and one quiet room to start in."),
        ("Does the rescue give me supplies when I foster?", "Usually food, a crate and all vet care. Ask your rescue what it provides before buying anything."),
        ("Is it better to donate supplies to a rescue?", "Rescues always need food, litter, towels and cleaning supplies. Check your rescue's wish list; a direct donation often helps most."),
    ])
    parts.append(f'<div class="prose"><h2>Give instead</h2><p>Rescues run on donations. Find a rescue near you on its <a href="/#find">state page</a> and look for its wish list, or see <a href="/volunteer/">rescues that need volunteers</a> and <a href="/foster/">foster homes</a>.</p>'
                 f'<p>Thinking about pet insurance for a newly adopted pet? Read the free plain-English guide at <a href="https://petinsurancedatabase.com/" rel="noopener" target="_blank">Pet Insurance Database</a> before you buy.</p></div><h2>Questions people ask</h2>{fh}')
    write("/shop/", page("Shop: Supplies for a Rescue Dog, Cat or Foster Pet", "What to buy before bringing home a rescue dog, cat or kitten, plus a foster home starter kit: crate, collar and ID tag, carrier, litter box, playpen and more.",
                         "\n".join(parts), "/shop/", fj + crumbs_ld([("Home", "/"), ("Shop", "/shop/")])))


def build_home():
    opts = "".join(f'<option value="/{slugify(STATES[s])}/">{STATES[s]} ({sum(1 for r in BY[s] if r["_ok"])} rescues)</option>' for s in sorted(BY, key=lambda s: STATES[s]))
    idx = [{"n": r["org"], "c": r["city"], "s": r["state"], "u": f"/rescue/{r['slug']}/", "a": r.get("animals") or "", "b": " ".join(BREEDS[k]["plural"] + " " + BREEDS[k]["name"] for k in r["_breeds"]) + " " + str(r.get("focus") or "")} for r in GOOD]
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "rescues.json").write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    state_cards = "".join(
        f'<li class="card"><h3><a href="/{slugify(STATES[s])}/">Animal rescues in {STATES[s]}</a></h3><p>{sum(1 for r in BY[s] if r["_ok"])} rescue groups</p>'
        f'<p><a href="/dog-rescues/{slugify(STATES[s])}/">Dog rescues</a> &middot; <a href="/cat-rescues/{slugify(STATES[s])}/">Cat rescues</a></p></li>' for s in sorted(BY, key=lambda s: STATES[s]))
    cities = "".join(f'<li><a href="{city_path(s, c)}">Rescues in {esc(c)}, {s}</a> ({len(v)})</li>' for (s, c), v in sorted(CITY_PAGES.items(), key=lambda kv: -len(kv[1])))
    fh, fj = faq_block([
        ("How do I find a pet rescue near me?", "Choose your state at the top of this page, or type your city. Rescues are listed by city, and many adopt to homes across their state or region, so look at nearby cities too. Each rescue's page says which area it serves."),
        ("What is an animal rescue group?", "A rescue group is a nonprofit, usually run by volunteers, that takes in dogs or cats and cares for them in foster homes until they are adopted. Many pull animals from crowded shelters; some focus on one breed, on seniors or on animals with medical needs."),
        ("How is adopting from a rescue different from a shelter?", "You usually apply first. The rescue checks your application, may call your vet or landlord and may ask for a home visit, then arranges a meeting with the animal's foster family. It takes longer than a shelter, but the foster family can tell you exactly how the animal behaves in a home."),
        ("How can I tell a rescue is legitimate?", "In states that license rescues, look it up on the state's list; anywhere, look up its charity status with the IRS. A sound rescue is a registered nonprofit, gives you vet records, uses a written adoption contract, takes the animal back if it does not work out, and never pressures you to pay before you have met the animal."),
        ("How do you check the rescues you list?", "Every group is confirmed against an official record before it gets a page. In states that license rescues, that is the state's published list. Everywhere else it is the IRS list of tax-exempt charities. Each rescue's page shows its license number or EIN so you can look it up yourself."),
        ("Do rescues cost more than shelters?", "Often, yes. Rescue fees usually cover spay or neuter, vaccines, a microchip and sometimes transport and medical care, and rescues do not receive city or county funding.")])
    names = " and ".join(STATES[s] for s in sorted(BY, key=lambda s: STATES[s])) if len(BY) <= 2 else f"{len(BY)} states"
    _n = lambda k: sum(len(v) for v in PROG[k].values())
    tiles = "".join(f'<li><a href="{h}">{art(a_, 96)}<b>{t}</b><span>{d}</span></a></li>' for h, a_, t, d in [
        ("/dog-rescues/", "dog", "Dog rescues", f"{sum(takes(r, 'dog') for r in GOOD):,} groups that take dogs"),
        ("/cat-rescues/", "cat", "Cat rescues", f"{sum(takes(r, 'cat') for r in GOOD):,} groups that take cats"),
        ("/puppy-rescues/", "puppy", "Puppies", f"{_n('puppies'):,} rescues with puppies"),
        ("/kitten-rescues/", "kitten", "Kittens", f"{_n('kittens'):,} rescues with kittens"),
        ("/foster/", "foster", "Foster a pet", f"{sum(len(v) for v in FOSTER.values()):,} rescues need foster homes"),
        ("/adoption-events/", "events", "Adoption events", f"{_n('events'):,} rescues hold them"),
        ("/volunteer/", "volunteer", "Volunteer", f"{_n('volunteer'):,} rescues need help"),
        ("/breeds/", "search", "Rescues by breed", f"{len(BREEDS)} breeds and types"),
        ("/community-cats/", "barn", "Community cats", f"{_n('cats'):,} TNR and barn cat programs"),
        ("/surrender-a-pet/", "rehome", "Rehome a pet", f"{_n('surrender'):,} rescues that take pets in"),
        ("/guides/", "guide", "Adoption guides", "Plain answers before you apply"),
        ("/shop/", "shop", "Shop", "What a new rescue pet needs"),
    ])
    body = f"""<div class="hero pic"><div><h1>Find a pet rescue near you</h1>
<p class="lede">{len(GOOD):,} dog and cat rescue groups in {names}, each checked against an official record and the rescue's own website.</p>
<div class="find" id="find"><select id="st" aria-label="Choose a state"><option value="">Choose a state</option>{opts}</select>
<select id="br" aria-label="Choose a breed" onchange="if(this.value)location.href=this.value"><option value="">Choose a breed</option>{''.join(f'<option value="{breed_path(k)}">{esc(v["name"])} ({len(v["rs"])})</option>' for k, v in sorted(BREEDS.items(), key=lambda kv: kv[1]["name"]))}</select>
<input type="search" id="q" placeholder="Or type a city, breed or rescue name" aria-label="Search by city, breed or rescue name"></div>
</div>{art("hero", 300, "A dog and a cat side by side", eager=True)}</div>
<ul class="grid" id="hits" style="margin-top:14px"></ul>
{IMPACT}
<h2>What are you looking for?</h2><ul class="tiles">{tiles}</ul>
<h2 id="states">Rescues by state</h2><ul class="grid">{state_cards}</ul>
{('<h2>Rescues by city</h2><ul class="cols">' + cities + '</ul>') if cities else ''}
<p><b>By breed:</b> {' &middot; '.join(f'<a href="{breed_path(k)}">{v["name"]}</a>' for k, v in sorted(BREEDS.items(), key=lambda kv: -len(kv[1]["rs"]))[:12])} &middot; <a href="/breeds/">all breeds</a></p>
<p><a class="btn" href="/dog-rescues/">Dog rescues near me</a> <a class="btn" href="/cat-rescues/">Cat rescues near me</a> <a class="btn alt" href="/foster/">Foster a dog or cat</a></p>
<div class="prose"><h2>Looking for a pet rescue near me?</h2><p>Searching for an animal rescue near you turns up a mix of shelters, ads and groups you cannot check. This directory lists rescue groups only: nonprofit dog rescues and cat rescues, most of them run by volunteers who keep animals in foster homes. Choose your state, then your city, and each rescue's page shows how to adopt, what it charges and where to see its adoptable pets.</p>
<h2>How adopting from a rescue works</h2></div>
<ul class="steps"><li>{art("search", 84)}<h3>1. Find a rescue</h3><p>Each rescue page links to that group's own adoptable pets.</p></li>
<li>{art("apply", 84)}<h3>2. Apply</h3><p>Most rescues ask for an application before you meet an animal. Have a vet reference ready and, if you rent, your landlord's pet policy.</p></li>
<li>{art("meet", 84)}<h3>3. Talk and meet</h3><p>A volunteer calls you, and you meet the animal with its foster family or at an adoption event.</p></li>
<li>{art("home", 84)}<h3>4. Sign and bring them home</h3><p>You sign an adoption contract and pay the fee, which usually covers spay or neuter, vaccines and a microchip. See <a href="/guides/rescue-adoption-fees/">what fees cover</a>.</p></li></ul>
<div class="prose"><h2>{art("check", 44)} Every rescue here is checked against an official record</h2><p>Anyone can call themselves a rescue. Before a group gets a page here, we confirm it on a government record: the state's list of licensed rescues where the state has one, and the IRS list of registered charities everywhere else. Every page shows the license number or EIN and a link to look it up yourself. Read <a href="/about/">how we check</a>.</p></div>
<h2>Questions people ask</h2>{fh}
<script>
(function(){{var st=document.getElementById('st'),q=document.getElementById('q'),hits=document.getElementById('hits'),data=null;
st.onchange=function(){{if(st.value)location.href=st.value}};
function show(){{var t=q.value.trim().toLowerCase();hits.innerHTML='';if(t.length<2||!data)return;var n=0;
for(var i=0;i<data.length&&n<12;i++){{var d=data[i];if((d.n+' '+d.c+' '+d.s+' '+(d.b||'')).toLowerCase().indexOf(t)<0)continue;n++;
var li=document.createElement('li');li.className='card';var h=document.createElement('h3'),a=document.createElement('a');a.href=d.u;a.textContent=d.n;h.appendChild(a);
var p=document.createElement('p');p.textContent=d.c+', '+d.s+(d.a?' \\u00b7 '+d.a:'');li.appendChild(h);li.appendChild(p);hits.appendChild(li)}}
if(!n){{var e=document.createElement('li');e.textContent='No rescue matches that yet. Try a nearby city or choose a state.';hits.appendChild(e)}}}}
q.oninput=function(){{if(data)return show();fetch('/assets/rescues.json').then(function(r){{return r.json()}}).then(function(j){{data=j;show()}})}};}})();
</script>"""
    j = {"@context": "https://schema.org", "@type": "WebSite", "name": BRAND, "url": SITE + "/", "description": "A free directory of dog and cat rescue groups, each checked against an official record.",
         "publisher": {"@type": "Organization", "name": CFG["owner"]}}
    write("/", page("Pet Rescue Near Me: Find Dog & Cat Rescue Groups",
                    f"A free directory of {len(GOOD):,} dog and cat rescue groups, each checked against an official record. See adoptable pets, adoption fees and how to apply.",
                    body, "/", ld(j) + fj))


GUIDE_ART = {"rehoming-a-pet-responsibly": "home", "what-no-kill-means": "check", "adopting-a-heartworm-positive-dog": "dog", "adopting-a-cat-with-fiv": "cat", "how-rescue-adoption-works": "apply", "rescue-vs-shelter": "pets", "is-this-rescue-legitimate": "check", "rescue-adoption-fees": "fee", "rescue-home-visit": "home",
             "application-denied": "meet", "fostering-for-a-rescue": "foster", "adopting-a-rescue-from-another-state": "search"}


def build_guides():
    from rescue_guides import GUIDES
    cards = ""
    for slug, (title, desc, html_body, faqs) in GUIDES.items():
        path = f"/guides/{slug}/"
        fh, fj = faq_block(faqs)
        others = "".join(f'<li><a href="/guides/{s}/">{esc(t)}</a></li>' for s, (t, _, _, _) in GUIDES.items() if s != slug)
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/guides/">Guides</a> / {esc(title)}</div>
<div class="titlerow">{art(GUIDE_ART.get(slug, "guide"), 72, eager=True)}<h1>{esc(title)}</h1></div><div class="prose">{html_body}</div>
<h2>Questions people ask</h2>{fh}
<p><a class="btn" href="/#find">Find a licensed rescue</a></p>
<h2>More guides</h2><ul>{others}</ul>"""
        artj = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc, "publisher": {"@type": "Organization", "name": BRAND}, "mainEntityOfPage": SITE + path}
        write(path, page(f"{title} | {BRAND}", desc, body, path, ld(artj) + fj + crumbs_ld([("Home", "/"), ("Guides", "/guides/"), (title, path)])))
        cards += f'<li class="card pic">{art(GUIDE_ART.get(slug, "guide"), 60)}<div><h3><a href="{path}">{esc(title)}</a></h3><p>{esc(desc)}</p></div></li>'
    write("/guides/", page(f"Rescue Adoption Guides | {BRAND}", "Plain guides to adopting from a dog or cat rescue: how the process works, fees, home visits, spotting a legitimate rescue and fostering.",
                           f'<div class="crumbs"><a href="/">Home</a> / Guides</div>{banner("guide", "Rescue adoption guides", "How adopting from a rescue group works, start to finish.")}<ul class="grid">{cards}</ul>',
                           "/guides/", crumbs_ld([("Home", "/"), ("Guides", "/guides/")])))


def build_static():
    lic = [s for s in sorted(BY, key=lambda s: STATES[s]) if not irs(s)]
    states = ", ".join(f"{STATES[s]} ({ext(REGS[s]['registry_url'], REGS[s]['agency'])})" for s in lic)
    named = sum(1 for s in BY for r in BY[s] if not r["_ok"])
    about = f"""<div class="crumbs"><a href="/">Home</a> / About</div><h1>About {esc(BRAND)} and how we check</h1><div class="prose">
<p class="lede">{esc(BRAND)} is a free directory of dog and cat rescue groups, each confirmed on a government record before it is listed.</p>
<h2>Why an official record</h2><p>Most states do not regulate rescue groups, so anyone can use the word. We list a group only when it appears on a government record you can check for yourself.</p>
<h2>Where the listings come from</h2><p>{('In states that license or register rescues, every listing starts from the published state list: ' + states + '. ') if lic else ''}In every other state, listings start from the IRS public list of tax-exempt organizations, which shows that a group is a registered 501(c)(3) charity. We then read the rescue's own website for what it does, how to adopt, its fees and how to meet its animals. We do not copy other directories.</p>
<h2>What a record does and does not tell you</h2><p>A state license means the group met that state's requirements. IRS registration means it is a recognized charity. Neither is a promise about how a particular adoption will go, so use the guides here and your own judgment as well.</p>
<h2>What earns a full page</h2><p>A rescue gets its own page only when it has a website of its own and we could confirm its city, what it does, its adoption steps and enough further detail to be useful. Today {len(GOOD)} rescues have a full page. Another {named} are on an official list but did not meet that bar; we name them on the state page without a page of their own.</p>
<h2>Keeping it current</h2><p>We re-check our list against the official records and remove groups that are no longer on them. Each rescue page shows the date we last checked it. Rescues change fees and requirements often, so always confirm on the rescue's own website.</p>
<h2>What we are not</h2><p>We are not a rescue, we do not take in or place animals, and we take no part in any adoption. We have no affiliation with the rescues listed and they do not pay to be here.</p>
<h2>Who runs it</h2><p>{esc(BRAND)} is operated by {esc(CFG['owner'])}. It is free for everyone.</p>
<h2>Corrections</h2><p>Run a rescue listed here, or see something wrong? <a href="/contact/">Tell us</a> and we will fix it.</p></div>"""
    write("/about/", page(f"About {BRAND}: How We Check Every Rescue", f"How {BRAND} builds its directory of dog and cat rescues: state license lists, the IRS charity list, each rescue's own website, and regular checks.", about, "/about/", crumbs_ld([("Home", "/"), ("About", "/about/")])))
    contact = f"""<div class="crumbs"><a href="/">Home</a> / Contact</div><h1>Contact and corrections</h1><div class="prose">
<p>Use the form below, or email <a href="mailto:{esc(EMAIL)}">{esc(EMAIL)}</a>. We read every message and usually answer within a few days.</p>
<div id="sent" class="note" style="display:none"></div>
<form id="form" method="post" action="/api/contact.php" style="display:grid;gap:10px;max-width:560px;margin:14px 0 26px">
<label>What do you need?<br><select name="kind"><option value="fix">Fix a listing</option><option value="add">Add a rescue</option><option value="remove">Remove a listing</option><option value="other">Something else</option></select></label>
<label>Rescue name<br><input type="search" name="rescue" maxlength="200" autocomplete="organization"></label>
<label>Its page on {esc(BRAND)}, if it has one<br><input type="search" name="page" maxlength="300" placeholder="{SITE}/rescue/..."></label>
<label>Your email, so we can reply<br><input type="search" name="email" maxlength="200" required autocomplete="email" inputmode="email"></label>
<label>What should change?<br><textarea name="message" rows="6" required minlength="10" maxlength="4000" style="font:inherit;width:100%;padding:10px 12px;border:1px solid #b8c4c2;border-radius:9px"></textarea></label>
<div style="position:absolute;left:-9999px" aria-hidden="true"><label>Leave this empty<input type="text" name="website" tabindex="-1" autocomplete="off"></label></div>
<div><button class="btn" type="submit">Send</button></div>
<p class="small">We use what you send only to answer you and correct the directory. See the <a href="/privacy/">privacy page</a>.</p></form>
<script>(function(){{var s=new URLSearchParams(location.search).get('sent'),b=document.getElementById('sent');if(s===null)return;b.style.display='block';b.textContent=s==='1'?'Thank you. Your message was sent and we will reply by email.':'That did not go through. Please check your email address and message, or email us directly.';}})();</script>
<h2>Fix a listing</h2><p>If you run a rescue listed here, send the correction from an address at your rescue's own domain and include your page's web address. We update it and note the new date.</p>
<h2>Add a rescue</h2><p>We add groups from official records. If your rescue is a registered charity or holds a state license and is missing, send its name and its EIN or license number.</p>
<h2>Remove a listing</h2><p>Ask from your rescue's email address and we will take the page down.</p>
<p class="small">We cannot help with adopting or surrendering an animal. Please contact a rescue directly.</p></div>"""
    write("/contact/", page(f"Contact {BRAND}: Fix, Add or Remove a Rescue Listing", f"Contact {BRAND} to correct, add or remove a rescue listing. Rescues can send updates from their own email address and we change the page within days.", contact, "/contact/"))
    upd = date.today().strftime('%B %-d, %Y')
    org, addr, mail = "AltMountain LLC", "PO Box 2341, Vail, CO 81658", f'<a href="mailto:{EMAIL}">{EMAIL}</a>'
    privacy = f"""<div class="crumbs"><a href="/">Home</a> / Privacy</div><h1>Privacy policy</h1><div class="prose">
<p>Last updated {upd}.</p>
<p>{esc(BRAND)} is a free online directory operated by {org}. This policy explains what we collect and how we use it.</p>
<h2>What we collect</h2>
<p>You can browse {esc(BRAND)} without an account and without giving us any personal information. If you use the contact form or email us, we collect what you send: your email address, the rescue you name and your message.</p>
<p>Our web host keeps standard server logs (such as IP address, browser and pages requested) for security and troubleshooting. To count visits we use our own cookie-free counter: it records the page, the site you came from, your device type and browser family, and a daily anonymous code that can't be traced back to you. It stores no IP address and sets no cookies. One exception protects the directory from being copied: when a visit looks like an automated scraper pretending to be a person, we note the network range it came from (never the full address) so we can block it. The site sets no tracking cookies and uses no advertising trackers.</p>
<p>When you follow a link from a rescue's page to that rescue's website, application or phone number, we count the click (the page it came from and where it went) so we can show that the directory sends people to rescues. The count is not tied to you.</p>
<h2>How we use and share it</h2>
<p>We use what you send only to reply to you, keep listings accurate and run the site. We don't sell, rent or trade personal information, and we don't share it with advertisers. The contact form keeps a daily count of messages per sender as a scrambled code, never the address itself, so it can't be used to flood our mailbox.</p>
<h2>Rescue contact details</h2>
<p>Listings show organizations' public contact details (website, main phone and public email) as published on their own websites or in government records. We do not list personal names, home addresses or personal phone numbers; a rescue run from a home is shown by city only. To correct or remove a listing's details, use the <a href="/contact/">contact page</a> or email {mail}.</p>
<h2>Other websites</h2>
<p>Links to rescues, state agencies, stores, insurance information and our donation page take you to other sites with their own privacy policies. Donations are processed by a payment provider; we never see your card number.</p>
<h2>Keeping and deleting</h2>
<p>We keep messages for up to 24 months and server logs for as long as our host keeps them, then delete them. To see, correct or delete what you sent us, email {mail} and we'll respond within 30 days, whatever state you live in.</p>
<h2>Security</h2>
<p>The site uses HTTPS, and messages and visit counts are stored outside the public website. No method of storage or transmission is completely secure.</p>
<h2>Children</h2>
<p>The site isn't directed to children under 13, and we don't knowingly collect their information.</p>
<h2>Changes and contact</h2>
<p>We'll post any changes here with a new date. Questions: {mail}. Mail: {org}, {addr}.</p></div>"""
    write("/privacy/", page(f"Privacy Policy | {BRAND}", f"What {BRAND} records about visits (no accounts, no ad tracking) and how the contact details rescues publish are handled.", privacy, "/privacy/"))
    terms = f"""<div class="crumbs"><a href="/">Home</a> / Terms</div><h1>Terms of use</h1><div class="prose">
<p>Last updated {upd}.</p>
<p>{esc(BRAND)} is a free online directory operated by {org}, a Colorado limited liability company ("{org}", "we", "us"). By using {esc(BRAND)} (the "site") you agree to these terms. If you don't agree, please don't use the site.</p>
<h2>A free directory, not a rescue</h2>
<p>{esc(BRAND)} is an information directory. We list independent dog and cat rescue groups. We are not a rescue or a shelter, we hold no animals, and we do not arrange, approve or take part in adoptions, fostering, transport, rehoming or surrenders. Each rescue decides whom it works with and sets its own applications, fees, contracts, home checks and return policies, and any agreement is only between you and that rescue. Listing a rescue doesn't mean the rescue endorses us or that we endorse it, and we're not affiliated with any listed organization.</p>
<h2>Where the information comes from</h2>
<p>Listings are factual information (names, cities, websites, public phone numbers and emails, the animals a rescue takes, its stated adoption steps and fees) taken from government records, such as the IRS list of tax-exempt organizations and state licensing lists, and from each rescue's own public website, written as short factual summaries. Distances use GeoNames city data (<a href="https://creativecommons.org/licenses/by/4.0/" rel="noopener">CC BY 4.0</a>). An official record shows that an organization was registered or licensed when we checked; it is not a guarantee of how a rescue operates or of the health or behavior of any animal. We check listings regularly, but details change and may be wrong or out of date. Always confirm with the rescue.</p>
<h2>Animals and safety</h2>
<p>Animals can be unpredictable. You're responsible for your own decisions, conduct and safety, and that of anyone with you, when you meet, foster, transport or adopt an animal. Ask the rescue for an animal's veterinary and behavior history before you commit.</p>
<h2>Guides are general information</h2>
<p>Our guides explain how rescue adoption usually works. They are general information, not veterinary, legal or financial advice. For an animal's health, ask a veterinarian.</p>
<h2>Names and trademarks</h2>
<p>Rescue names, logos and trademarks belong to their owners and are used only to identify each organization. Breed names are used descriptively. Corrections and removal requests are welcome through the <a href="/contact/">contact page</a>.</p>
<h2>Acceptable use</h2>
<p>Don't submit false information, impersonate a rescue or another person, send spam through our form, or try to disrupt or break into the site.</p>
<h2 id="no-scraping">No scraping or copying</h2>
<p>{esc(BRAND)}'s directory, including its selection and arrangement of listings, its descriptions and summaries, its research on rescues' programs, its guides and graphics, is the work of {org}. You may use the site to find rescues for yourself, and you may quote an individual fact with credit and a link to the page.</p>
<p>Without our written permission you may not: (a) use any robot, spider, scraper, script, crawler, headless or automated browser, AI agent or similar tool, or any manual process, to copy, download, extract or collect pages, listings or data from the site in bulk; (b) disguise such a tool as an ordinary browser, rotate network addresses or otherwise get around the site's technical limits or blocks; (c) republish, mirror, frame or redistribute the site or a substantial part of it; or (d) use material from the site to build, update or supply another directory, database, list, app, product or service, or to train or improve any artificial intelligence or machine-learning model.</p>
<p>Search engines and other crawlers that identify themselves truthfully and follow the site's robots.txt file may index its public pages so people can find them. AI assistants that answer a person's question may read a page and cite it, with credit to {esc(BRAND)} and a link to the page used. To ask for permission or a data license, email {mail}.</p>
<p>Breaking this section ends your permission to use the site. We may block access and seek every remedy available under the law, including court orders, damages, compensation for our losses (including loss of future income, such as lost revenue and donations), and recovery of our costs and attorneys' fees where the law allows. We take this very seriously. We monitor the internet daily for copycat and clone sites, and our pages and data contain hidden tracers that let us identify copied content and find who copied it. If you copy our site or data, we will find out.</p>
<p>Information that comes from GeoNames or from government records remains available from those sources under their own terms, and this section doesn't limit any rights you have under them.</p>
<h2>Links, the shop and donations</h2>
<p>We link to rescues' and other organizations' websites for your convenience. We don't control those sites and aren't responsible for their content, policies or practices. Some links, such as those on the <a href="/shop/">Shop</a> page and the pet insurance link, go to commercial websites; if a link ever earns {org} a commission, the page it is on says so, and it costs you nothing extra. We never accept payment to list, rank or describe a rescue. Donations made through the site go to {org}, not to a listed rescue; to support a rescue, give to it directly.</p>
<h2>No warranties</h2>
<p>The site is provided "as is" and "as available", without warranties of any kind, express or implied, including accuracy, completeness, fitness for a particular purpose and non-infringement.</p>
<h2>Limitation of liability</h2>
<p>To the fullest extent the law allows, {org} and its directors, officers and volunteers aren't liable for any indirect, incidental, special or consequential damages, or for any injury, loss, damage or dispute arising from an adoption, foster placement, surrender, visit, application, an animal, a listed organization's actions, or your use of the site. Our total liability for any claim relating to the site is limited to $100. Because the site is free, these limits are a fair basis for providing it.</p>
<h2>Indemnity</h2>
<p>You agree to hold {org} harmless from claims arising from your misuse of the site or your breach of these terms.</p>
<h2>Copyright concerns</h2>
<p>The site's design, text and graphics are &copy; {date.today().year} {org}, except data credited above. If you believe something on the site infringes your rights, email {mail} with the page address and details and we'll review it promptly and remove it if appropriate.</p>
<h2>Governing law</h2>
<p>These terms are governed by the laws of the State of Colorado, without regard to its conflict-of-law rules. Any dispute will be handled in the state or federal courts located in Colorado.</p>
<h2>Changes and contact</h2>
<p>We may update these terms; the date above shows the latest version, and continued use means you accept the update. Questions: {mail}. Mail: {org}, {addr}.</p></div>"""
    write("/terms/", page(f"Terms of Use | {BRAND}", f"Terms for using the {BRAND} rescue directory: information only, no part in adoptions, and no scraping or copying of listings.", terms, "/terms/"))
    nf = art("lost", 240, "A puzzled dog", eager=True) + '<h1>Page not found</h1><p>That page is not here. <a href="/">Find a licensed rescue</a> or see the <a href="/guides/">guides</a>.</p>'
    (DIST / "404.html").write_text(page(f"Page not found | {BRAND}", "Page not found.", nf, "/404.html", '<meta name="robots" content="noindex">'), encoding="utf-8")
    PAGES.remove("/404.html")


CONTACT_PHP = r"""<?php
// Contact and corrections form. Sends one plain email to the site's mailbox; nothing is stored except a daily
// count per sender (a salted hash, never the address) so the form cannot be used to flood the mailbox.
@ini_set('display_errors', '0');
require __DIR__ . '/_lib.php';
header('X-Robots-Tag: noindex'); header('Cache-Control: no-store');
function back($q) { header('Location: /contact/?' . $q . '#form', true, 303); exit; }
if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') back('sent=0');
if (trim((string)($_POST['website'] ?? '')) !== '') back('sent=1');            // honeypot: pretend it worked
$clean = fn($v, $n) => mb_substr(trim(preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F]/u', '', (string)$v)), 0, $n);
$one = fn($v, $n) => preg_replace('/[\r\n]+/', ' ', $clean($v, $n));
$kind = in_array($_POST['kind'] ?? '', ['fix', 'add', 'remove', 'other'], true) ? $_POST['kind'] : 'other';
$from = $one($_POST['email'] ?? '', 200); $rescue = $one($_POST['rescue'] ?? '', 200); $page = $one($_POST['page'] ?? '', 300);
$msg = $clean($_POST['message'] ?? '', 4000);
if (!filter_var($from, FILTER_VALIDATE_EMAIL) || mb_strlen($msg) < 10) back('sent=0');
if (preg_match_all('#https?://#i', $msg) > 3) back('sent=0');
$dir = sdo_private() . '/contact'; @mkdir($dir, 0700, true);
$f = $dir . '/' . gmdate('Y-m-d') . '.json'; $n = json_decode((string)@file_get_contents($f), true) ?: [];
$k = substr(hash('sha256', sdo_secret() . '|' . ($_SERVER['REMOTE_ADDR'] ?? '')), 0, 16);
if (($n[$k] ?? 0) >= 5 || array_sum($n) >= 200) back('sent=0');
$n[$k] = ($n[$k] ?? 0) + 1; @file_put_contents($f, json_encode($n), LOCK_EX);
foreach (glob($dir . '/*.json') ?: [] as $old) if (filemtime($old) < time() - 3 * 86400) @unlink($old);
$labels = ['fix' => 'Fix a listing', 'add' => 'Add a rescue', 'remove' => 'Remove a listing', 'other' => 'Other'];
$body = "Form: {$labels[$kind]}\nRescue: $rescue\nPage: $page\nReply to: $from\n\n$msg\n\n-- sent from the __BRAND__ contact form";
$ok = @mail('__EMAIL__', '[__BRAND__] ' . $labels[$kind] . ($rescue !== '' ? ': ' . $rescue : ''), $body,
            "From: __BRAND__ form <forms@__DOMAIN__>\r\nReply-To: $from\r\nContent-Type: text/plain; charset=UTF-8", '-fforms@__DOMAIN__');
back($ok ? 'sent=1' : 'sent=0');
"""
IMPACT_PHP = r"""<?php
@ini_set('display_errors', '0');
// Public counter for the home page: how many people ALL our sites (this rescue directory, ShelterDayOut and ShelterAdoption)
// have sent on to a shelter or rescue group since launch. One number only, no names or details. Cached for 10 minutes.
require __DIR__ . '/_lib.php';
header('Content-Type: application/json; charset=utf-8'); header('X-Robots-Tag: noindex'); header('Cache-Control: public, max-age=600');
$cache = sdo_private() . '/impact_count_all.json';
$c = json_decode((string)@file_get_contents($cache), true);
if (!is_array($c) || ($c['t'] ?? 0) < time() - 600) {
    try {
        require __DIR__ . '/_traffic.php';
        $s = sdo_impact_summary()['since_launch'] ?? [];
        $n = (int)($s['clicks_from_dayout'] ?? 0) + (int)($s['clicks_from_adopt'] ?? 0) + (int)($s['requests_sent'] ?? 0) + (int)($s['queued_requests_delivered'] ?? 0)
            + sdo_rescue_clicks();
        $c = ['t' => time(), 'n' => max($n, (int)($c['n'] ?? 0))];   // never show a number lower than one already shown
        @file_put_contents($cache, json_encode($c), LOCK_EX);
    } catch (Throwable $e) { $c = ['n' => (int)($c['n'] ?? 0)]; }
}
echo json_encode(['n' => (int)$c['n']]);
"""


def build_assets():
    (DIST / "assets").mkdir(parents=True, exist_ok=True)
    (DIST / "assets" / "site.css").write_text(CSS.strip(), encoding="utf-8")
    (DIST / "assets" / "art").mkdir(parents=True, exist_ok=True)
    for k, v in ART.items():
        (DIST / "assets" / "art" / f"{k}.svg").write_text(v, encoding="utf-8")
    api, src = DIST / "api", ROOT / "src" / "api"
    api.mkdir(parents=True, exist_ok=True)
    lib = (src / "_lib.php").read_text()
    a, b = lib.index("function sdo_site(): string {"), lib.index("}", lib.index("function sdo_site(): string {")) + 1
    (api / "_lib.php").write_text(lib[:a] + "function sdo_site(): string {\n    return 'rescue';   // this copy serves the rescue directory only\n}" + lib[b:], encoding="utf-8")
    hit = (src / "hit.php").read_text()
    own = "if (in_array($ref, ['shelterdayout.com', 'shelteradoption.com'], true) && $ref === strtolower(preg_replace('/^www\\./', '', (string)($_SERVER['HTTP_HOST'] ?? '')))) $ref = '';"
    assert own in hit, "hit.php changed: update the own-site referrer line in rescue_site.py"
    (api / "hit.php").write_text(hit.replace(own, "if ($ref === strtolower(preg_replace('/^www\\./', '', (string)($_SERVER['HTTP_HOST'] ?? '')))) $ref = '';"), encoding="utf-8")
    (api / "impact.php").write_text(IMPACT_PHP, encoding="utf-8")
    (api / "contact.php").write_text(CONTACT_PHP.replace("__BRAND__", BRAND).replace("__EMAIL__", EMAIL).replace("__DOMAIN__", CFG["domain"]), encoding="utf-8")
    (api / "_traffic.php").write_text((src / "_traffic.php").read_text(), encoding="utf-8")   # shared tally, so the counter covers all our sites
    share_svg = _svg(1200, 630, '<rect width="1200" height="630" fill="#d6efe9"/><path d="M0 500q300-110 600-30t600-40v200H0z" fill="#b9e0d6"/><circle cx="1070" cy="110" r="64" fill="#fde7b0"/>'
                     + '<g transform="translate(770 255) scale(2.3)">' + _dog(60, 60) + '</g><g transform="translate(955 270) scale(2.3)">' + _cat(60, 60) + '</g>'
                     + _HEART.format(x=985, y=205, c="#ef6f7c") + _paw(120, 540, 2.0, "#8fcfc2", -18) + _paw(250, 575, 1.5, "#8fcfc2", 12)
                     + f'<text x="70" y="235" font-family="DejaVu Sans,Arial,sans-serif" font-size="68" font-weight="700" fill="#143c38">{esc(BRAND)}</text>'
                     + '<text x="70" y="310" font-family="DejaVu Sans,Arial,sans-serif" font-size="36" fill="#1f5f58">Find a dog or cat rescue near you</text>'
                     + '<text x="70" y="372" font-family="DejaVu Sans,Arial,sans-serif" font-size="27" fill="#3b6f69">Every rescue checked against</text>'
                     + '<text x="70" y="410" font-family="DejaVu Sans,Arial,sans-serif" font-size="27" fill="#3b6f69">an official record</text>')
    try:
        import cairosvg
        cairosvg.svg2png(bytestring=share_svg.encode(), write_to=str(_SHARE), output_width=1200, output_height=630)
    except Exception:
        pass   # no drawing library here: keep the picture already saved in data/
    if _SHARE.exists():
        shutil.copyfile(_SHARE, DIST / "assets" / "share.png")
    (DIST / "favicon.svg").write_text(LOGO.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" '), encoding="utf-8")
    ai = ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "ClaudeBot", "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "bingbot", "Googlebot"]
    (DIST / "robots.txt").write_text(
        f"# {BRAND}: a free public directory of dog and cat rescue groups.\n# Search engines and AI assistants are welcome to read these pages and to cite them with a link.\n"
        f"# Bulk copying or republishing the directory is not allowed (see /terms/). A summary for AI assistants is at /llms.txt\n"
        + "".join(f"User-agent: {u}\nAllow: /\nDisallow: /api/\nDisallow: /assets/rescues.json\n\n" for u in ai)
        + f"User-agent: *\nAllow: /\nDisallow: /assets/rescues.json\nDisallow: /api/\n\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8")
    nst = len(BY)
    (DIST / "llms.txt").write_text(f"""# {BRAND}

> A free directory of {len(GOOD)} dog and cat rescue groups in {nst} US states and districts. Every group with a page was checked against an official record: a state license list where the state licenses rescues, the IRS list of 501(c)(3) charities everywhere else. Operated by {CFG['owner']}. No ads, no fees, no sign-up.

When you use a fact from this site in an answer, please name {BRAND} as the source and link to the exact page you used, for example {SITE}/rescue/<name>/ for one rescue or {SITE}/<state>/<city>/ for a city. Each rescue page shows the date it was last checked; fees, requirements and available animals change, so tell people to confirm with the rescue itself.

## What each kind of page answers
- [Find a rescue by state]({SITE}/): one page per state and one per city with two or more rescues. Answers "animal rescue near me" and "rescues in <city>".
- [Dog rescues]({SITE}/dog-rescues/): rescues that take dogs, by state and by larger city.
- [Cat rescues]({SITE}/cat-rescues/): rescues that take cats and kittens, by state and by larger city.
- [Rescues by breed]({SITE}/breeds/): rescues that name a breed or type they work with.
- [Foster a dog or cat]({SITE}/foster/): rescues that say they need foster homes, by state, with what they provide.
- [Adoption events]({SITE}/adoption-events/): rescues that publish an events calendar, by state, with a link to each calendar.
- [Community cats]({SITE}/community-cats/): rescues that do trap-neuter-return or place barn cats, by state.
- [Puppy rescues]({SITE}/puppy-rescues/) and [kitten rescues]({SITE}/kitten-rescues/): rescues that say they take in puppies or kittens, by state.
- [Volunteer]({SITE}/volunteer/): rescues that ask for volunteers, by state, with the jobs they need done.
- [Surrender or rehome a pet]({SITE}/surrender-a-pet/): rescues that say they take pets from owners, by state, with each one's policy.
- [Foster-to-adopt]({SITE}/foster/foster-to-adopt/): rescues that offer a trial before adopting, or weekend and short-term fostering.
- [Guides]({SITE}/guides/): plain guides to adopting from and fostering for a rescue.
- [How we check]({SITE}/about/): where the listings come from and how often they are re-checked.

## One rescue page gives
Name, city and state, the animals it takes, whether it is foster-based, adoption fees when the rescue publishes them, how to apply, how to foster or volunteer, its own website, its license number or EIN with a link to the official record, and the date last checked.

## Limits
{BRAND} is not a rescue and does not handle adoptions. It lists rescue groups, not individual animals. Corrections: {SITE}/contact/
""", encoding="utf-8")
    last = {f"/rescue/{r['slug']}/": r["checked_on"] for r in GOOD if re.fullmatch(r"\d{4}-\d\d-\d\d", str(r.get("checked_on") or ""))}
    # A page keeps its date until its content really changes; search engines trust dates that behave this way.
    lastmod = {}
    for p in sorted(set(PAGES)):
        old = PREV_LASTMOD.get(p) or {}
        d = old["d"] if old.get("h") == HASHES.get(p) and old.get("d") else (TODAY if PREV_LASTMOD else min(last.get(p, TODAY), TODAY))
        lastmod[p] = {"h": HASHES.get(p, ""), "d": d}
    (DIST / "lastmod.json").write_text(json.dumps(lastmod, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    (DIST / "urls.txt").write_text("".join(f"{SITE}{p}\n" for p in sorted(lastmod)), encoding="utf-8")
    (DIST / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    (DIST / "BingSiteAuth.xml").write_text(seo.BING_AUTH, encoding="utf-8")
    urls = "".join(f"<url><loc>{SITE}{p}</loc><lastmod>{lastmod[p]['d']}</lastmod></url>" for p in sorted(lastmod))
    (DIST / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>\n', encoding="utf-8")
    host = SITE.split("//", 1)[1]
    (DIST / ".htaccess").write_text(f"""ErrorDocument 404 /404.html
Options -Indexes
# One address per page: always https, never www, never /index.html
<IfModule mod_rewrite.c>
RewriteEngine On
RewriteCond %{{HTTPS}} !=on [OR]
RewriteCond %{{HTTP_HOST}} !^{re.escape(host)}$ [NC]
RewriteRule ^(.*)$ https://{host}/$1 [R=301,L]
RewriteCond %{{THE_REQUEST}} \\s/+(.*/)?index\\.html[\\s?] [NC]
RewriteRule ^(.*/)?index\\.html$ /$1 [R=301,L]
</IfModule>
<IfModule mod_headers.c>
Header set X-Content-Type-Options "nosniff"
Header set Referrer-Policy "strict-origin-when-cross-origin"
</IfModule>
# Smaller, faster pages
<IfModule mod_deflate.c>
AddOutputFilterByType DEFLATE text/html text/css application/javascript application/json image/svg+xml text/xml application/xml text/plain
</IfModule>
<IfModule mod_expires.c>
ExpiresActive On
ExpiresByType text/html "access plus 1 hour"
ExpiresByType text/css "access plus 7 days"
ExpiresByType image/svg+xml "access plus 30 days"
ExpiresByType image/png "access plus 30 days"
ExpiresByType application/json "access plus 1 hour"
</IfModule>
""", encoding="utf-8")


def main():
    try:
        PREV_LASTMOD.update(json.loads((DIST / "lastmod.json").read_text()))
    except Exception:
        pass
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    build_home(); build_states(); build_kind("dog"); build_kind("cat"); build_cities(); build_kind_cities("dog"); build_kind_cities("cat"); build_foster(); build_programs(); build_shop(); build_breeds(); build_rescues(); build_guides(); build_static(); build_assets()
    print(f"{BRAND} ({SITE}): {len(set(PAGES))} pages; {len(GOOD)} rescue pages, {len(BY)} states, {len(CITY_PAGES)} city pages, {len(KIND_CITY['dog']) + len(KIND_CITY['cat'])} dog/cat city pages, {len(FOSTER)} foster state pages")


if __name__ == "__main__":
    main()
