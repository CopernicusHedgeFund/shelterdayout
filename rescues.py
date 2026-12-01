"""Rescue groups on ShelterAdoption (Ward, Dec 1 2026: "do ALL states with a registry - make sure the pages are
optimized for long term SEO with good full content info, NOT thin").

Only states where the government licenses or registers rescue groups and publishes the list. Data:
  data/rescues/registries.json   one entry per state: agency, what the law requires (our words), registry address
  data/rescues/<ST>.json         one record per rescue group, researched from the group's own website
Records are written by cloud runs following tools/rescue_registry.md. A rescue gets its own page only when its
record is full enough (see ok()); the rest are named on the state page with their license number and no page.

  python3 rescues.py check [ST]   counts: records, with a page, without (and why)
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
DATA = ROOT / "data" / "rescues"
MIN_ABOUT_WORDS = 45
RICH_FIELDS = ("adopt_url", "apply_url", "fees", "serves", "focus", "foster_url", "volunteer_url", "events_url", "meet", "founded", "donate_url")


def load():
    if (DATA / "HOLD").exists() and "check" not in sys.argv:
        return {}, []   # research continues, but no rescue pages are published while this file exists (it says why)
    regs = {}
    if (DATA / "registries.json").exists():
        regs = json.loads((DATA / "registries.json").read_text())
    rows = []
    for st in sorted(regs):
        f = DATA / f"{st}.json"
        if regs[st].get("status") != "public list" or not f.exists():
            continue
        for r in json.loads(f.read_text()):
            if r.get("state") == st and r.get("org"):
                rows.append(r)
    return regs, rows


def why_not(r):
    """Empty string when the record is full enough for its own page; otherwise the reason."""
    if not re.match(r"https?://", r.get("url") or ""):
        return "no website of its own"
    if not r.get("city"):
        return "no city"
    words = len((r.get("about") or "").split())
    if words < MIN_ABOUT_WORDS:
        return f"about text too short ({words} words)"
    if len(r.get("process") or []) < 2:
        return "adoption steps missing"
    rich = sum(1 for k in RICH_FIELDS if r.get(k))
    if rich < 4:
        return f"only {rich} of the detail fields filled (needs 4)"
    if not (r.get("email_main") or r.get("phone") or r.get("apply_url")):
        return "no way to contact or apply"
    return ""


def ok(r):
    return not why_not(r)


def animal_word(r):
    a = (r.get("animals") or "").lower()
    d, c = "dog" in a, "cat" in a
    if d and not c:
        return "dog"
    if c and not d:
        return "cat"
    return "pet"


def host(u):
    return re.sub(r"^https?://(www\.)?", "", u or "").split("/")[0]


def build(me, shelters):
    """me: the build_adopt module (page, write, esc, faq_block, crumbs_ld, BRAND, SITE, SDO, STATES, slugify)."""
    esc, write, page, faq_block, crumbs_ld = me.esc, me.write, me.page, me.faq_block, me.crumbs_ld
    STATES, slugify, BRAND = me.STATES, me.slugify, me.BRAND
    regs, rows = load()
    if not rows:
        return 0
    seen = set()
    for r in rows:
        base = slugify(f"{r['org']} {r.get('city') or ''} {r['state']}")
        s, i = base, 2
        while s in seen:
            s, i = f"{base}-{i}", i + 1
        seen.add(s)
        r["slug"] = s
        r["_ok"] = ok(r)
        digits = re.sub(r"\D", "", r.get("phone") or "")[-10:]
        if len(digits) == 10:
            r["tel"] = "+1" + digits
        else:
            r.pop("phone", None)
    by = {}
    for r in rows:
        by.setdefault(r["state"], []).append(r)
    sh_by_city = {}
    for s in shelters:
        sh_by_city.setdefault((s["state"], s["city"].lower()), []).append(s)

    def ext(u, text, cls=""):
        return f'<a {cls}href="{esc(u)}" rel="noopener nofollow" target="_blank">{esc(text)}</a>'

    built = 0
    for r in rows:
        if not r["_ok"]:
            continue
        built += 1
        st, sname, sslug = r["state"], STATES[r["state"]], slugify(STATES[r["state"]])
        reg = regs[st]
        aw = animal_word(r)
        path = f"/rescue/{r['slug']}/"
        lic = r.get("license_no")
        lic_word = reg.get("license_word", "license")
        facts = [("Type", "Foster-based rescue group" if r.get("foster_based", True) else "Rescue group with an adoption center"),
                 ("Based in", f"{esc(r['city'])}, {sname}")]
        if r.get("serves"):
            facts.append(("Area served", esc(r["serves"])))
        facts.append(("Animals", esc(r.get("animals") or "Dogs and cats")))
        if r.get("focus"):
            facts.append(("Focus", esc(r["focus"])))
        facts.append((f"State {lic_word}", (f"No. {esc(lic)}, " if lic else "Listed by the ") + ext(reg["registry_url"], reg["agency"])))
        if r.get("nonprofit"):
            facts.append(("Nonprofit status", esc(r["nonprofit"])))
        if r.get("founded"):
            facts.append(("Founded", esc(str(r["founded"]))))
        if r.get("fees"):
            facts.append(("Adoption fees", esc(r["fees"])))
        facts.append(("Website", ext(r["url"], host(r["url"]))))
        facts_html = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in facts) + me.sdo.phone_dd(r) + me.contact_html(r) + \
            f"<dt>Last checked</dt><dd>{esc(r.get('checked_on', ''))}</dd>"
        steps = "".join(f"<li>{esc(x)}</li>" for x in r["process"])
        btns = []
        if r.get("adopt_url"):
            btns.append(ext(r["adopt_url"], f"See their adoptable {aw}s", 'class="btn" '))
        if r.get("apply_url"):
            btns.append(ext(r["apply_url"], "Adoption application", 'class="btn alt" '))
        help_links = [ext(r[k], t) for k, t in (("foster_url", "Foster for them"), ("volunteer_url", "Volunteer"), ("donate_url", "Donate"), ("events_url", "Their events")) if r.get(k)]
        evs = [e for e in (r.get("events") or []) if e.get("date", "") >= date.today().isoformat()]
        ev_html = "".join(f"<li><b>{esc(e['date'])}</b> &middot; {ext(e['url'], e['title']) if e.get('url') else esc(e['title'])}{(' &middot; ' + esc(e['place'])) if e.get('place') else ''}</li>" for e in evs[:8])
        near_sh = [s for s in sh_by_city.get((st, r["city"].lower()), [])][:6]
        near_rs = [x for x in by[st] if x is not r and x["_ok"] and x["city"].lower() == r["city"].lower()][:6]
        if len(near_rs) < 3:
            near_rs += [x for x in by[st] if x is not r and x["_ok"] and x not in near_rs and animal_word(x) == aw][:6 - len(near_rs)]
        near = ""
        if near_sh:
            near += f"<h2>Animal shelters in {esc(r['city'])}</h2><ul>" + "".join(f'<li><a href="/shelters/{s["slug"]}/">{esc(s["org"])}</a></li>' for s in near_sh) + "</ul>"
        if near_rs:
            near += f"<h2>Other licensed rescues in {sname}</h2><ul>" + "".join(f'<li><a href="/rescue/{x["slug"]}/">{esc(x["org"])}</a> &middot; {esc(x["city"])}{(" &middot; " + esc(x["focus"])) if x.get("focus") else ""}</li>' for x in near_rs) + "</ul>"
        visit_a = ("No. It is a foster-based rescue, so its animals live in volunteer foster homes and there is no building to walk into. "
                   + (esc(r["meet"]) if r.get("meet") else "You meet an animal after you apply, by appointment or at an adoption event.")) \
            if r.get("foster_based", True) else (esc(r["meet"]) if r.get("meet") else "Yes, by its posted adoption hours or by appointment. Check its website before you go.")
        faqs = [(f"How do I adopt from {r['org']}?", " ".join(f"{i}. {esc(x)}" for i, x in enumerate(r["process"], 1))),
                (f"Is {r['org']} a licensed rescue?", f"Yes. It appears on the {esc(reg['agency'])} list of {esc(reg.get('list_name', 'licensed shelters and rescues'))}"
                 + (f" ({lic_word} no. {esc(lic)})" if lic else "") + f". We last checked on {esc(r.get('checked_on', ''))}."),
                (f"Can I visit {r['org']} to see the animals?", visit_a)]
        if r.get("fees"):
            faqs.append((f"How much does it cost to adopt from {r['org']}?", esc(r["fees"]) + ". Fees are set by the rescue and can change, so confirm on its website."))
        if r.get("foster_url"):
            faqs.append((f"Can I foster for {r['org']}?", "Yes, it is looking for foster homes. Foster-based rescues can only take in as many animals as they have foster homes for."))
        faq_html, faq_ld = faq_block(faqs)
        ld = {"@context": "https://schema.org", "@type": "AnimalShelter", "name": r["org"], "url": r["url"],
              "address": {"@type": "PostalAddress", "addressLocality": r["city"], "addressRegion": st, "addressCountry": "US"},
              **({"areaServed": r["serves"]} if r.get("serves") else {}),
              **({"foundingDate": str(r["founded"])} if r.get("founded") else {})}
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/rescues/">Rescue groups</a> / <a href="/rescues/{sslug}/">{sname}</a> / {esc(r['org'])}</div>
<h1>{esc(r['org'])}</h1>
<p class="lede">A state-{lic_word}d {aw} rescue in {esc(r['city'])}, {sname}{(', serving ' + esc(r['serves'])) if r.get('serves') else ''}.</p>
<dl class="facts">{facts_html}</dl>
<p>{' '.join(btns)}</p>
<h2>About {esc(r['org'])}</h2>
<div class="prose"><p>{esc(r['about'])}</p></div>
<h2>How to adopt from {esc(r['org'])}</h2>
<ol>{steps}</ol>
{f'<p><b>Adoption fees:</b> {esc(r["fees"])}.</p>' if r.get("fees") else ""}
{f'<h2>Meeting their animals</h2><p>{esc(r["meet"])}</p>' if r.get("meet") else ""}
{f'<h2>Upcoming adoption events</h2><ul class="evlist">{ev_html}</ul>' if ev_html else ""}
{f'<h2>Ways to help</h2><p>{" &middot; ".join(help_links)}</p>' if help_links else ""}
<h2>State {lic_word}</h2>
<div class="prose"><p>{esc(reg['law'])} {esc(r['org'])} is on that list{(' under ' + lic_word + ' number ' + esc(lic)) if lic else ''}. You can look it up yourself on the {ext(reg['registry_url'], reg['agency'] + ' website')}.</p></div>
<h2>Questions people ask</h2>
{faq_html}
{near}
<div class="note">{BRAND} isn't affiliated with this rescue and doesn't handle adoptions. Fees, requirements and available animals are set by the rescue and change often, so confirm on its website. See all <a href="/rescues/{sslug}/">licensed rescues in {sname}</a> and <a href="/states/{sslug}/">animal shelters in {sname}</a>.</div>
<p class="animal">Something out of date? <a href="{me.SDO}/suggest/?type=report&amp;listing={r['slug']}" rel="noopener">Report a problem</a>. Run this rescue? Add our <a href="/badge/">free website badge</a>.</p>"""
        focus = f" ({r['focus']})" if r.get("focus") and len(r["focus"]) < 40 else ""
        desc = (f"Adopt a rescue {aw} from {r['org']} in {r['city']}, {sname}{focus}: how to apply, adoption fees, "
                f"where to see adoptable {aw}s, and its state {lic_word}.")
        write(path, page(f"{r['org']} ({r['city']}, {st}): Adopt a Rescue {aw.capitalize()} | {BRAND}", desc[:300], body, path,
                         f'<script type="application/ld+json">{json.dumps(ld)}</script>' + faq_ld
                         + crumbs_ld([("Home", "/"), ("Rescue groups", "/rescues/"), (sname, f"/rescues/{sslug}/"), (r["org"], path)])))

    # one page per registry state
    state_cards = []
    for st in sorted(by, key=lambda s: STATES[s]):
        sname, sslug, reg = STATES[st], slugify(STATES[st]), regs[st]
        good = sorted([r for r in by[st] if r["_ok"]], key=lambda r: (r["city"], r["org"]))
        rest = sorted([r for r in by[st] if not r["_ok"]], key=lambda r: r["org"])
        if not good:
            continue
        lic_word = reg.get("license_word", "license")
        cities = {}
        for r in good:
            cities.setdefault(r["city"], []).append(r)
        lst = ""
        for c in sorted(cities):
            lst += f"<h3>{esc(c)}</h3><ul>" + "".join(
                f'<li><a href="/rescue/{r["slug"]}/">{esc(r["org"])}</a> &middot; {esc(r.get("animals") or "Dogs and cats")}'
                f'{(" &middot; " + esc(r["focus"])) if r.get("focus") else ""}{(" &middot; " + lic_word + " no. " + esc(r["license_no"])) if r.get("license_no") else ""}</li>'
                for r in cities[c]) + "</ul>"
        rest_html = ""
        if rest:
            rest_html = (f"<h2>Also on the {sname} list</h2><p>These groups hold a state {lic_word} too. We list their names from the state's record; "
                         "we could not confirm enough detail from a website of their own to give them a page.</p><ul class=\"cols\">"
                         + "".join(f"<li>{esc(r['org'])}{(', ' + esc(r['city'])) if r.get('city') else ''}{(' &middot; no. ' + esc(r['license_no'])) if r.get('license_no') else ''}</li>" for r in rest) + "</ul>")
        dogs = sum(1 for r in good if animal_word(r) in ("dog", "pet"))
        cats = sum(1 for r in good if animal_word(r) in ("cat", "pet"))
        faqs = [(f"Do rescue groups in {sname} need a {lic_word}?", esc(reg["law"])),
                (f"How do I check that a {sname} rescue is {lic_word}d?", f"Look it up on the {ext(reg['registry_url'], reg['agency'] + ' list')}. Every rescue with a page here was on that list when we last checked."),
                (f"How do I adopt a dog or cat from a rescue in {sname}?", "Pick a rescue below, look at its adoptable animals on its own website and fill in its application. Most rescues check references, talk with you by phone or video, and then arrange a meeting with the animal's foster family."),
                ("What is the difference between a rescue and a shelter?", "A shelter has a building you can visit and is often run by a city, a county or a humane society. A rescue group is usually run by volunteers who keep animals in foster homes, so you apply first and meet the animal by appointment."),
                (f"How many licensed rescues are in {sname}?", f"We list {len(good)} with full details" + (f" and name {len(rest)} more from the state's record" if rest else "") + f". The state's own list is the official count; see the {esc(reg['agency'])} website.")]
        faq_html, faq_ld = faq_block(faqs)
        ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Licensed animal rescues in {sname}",
              "itemListElement": [{"@type": "ListItem", "position": i, "name": r["org"], "url": f"{me.SITE}/rescue/{r['slug']}/"} for i, r in enumerate(good[:200], 1)]}
        path = f"/rescues/{sslug}/"
        body = f"""<div class="crumbs"><a href="/">Home</a> / <a href="/rescues/">Rescue groups</a> / {sname}</div>
<h1>Animal rescues in {sname}</h1>
<p class="lede">{len(good)} state-{lic_word}d dog and cat rescue groups in {sname}, each checked against the state's official list and the rescue's own website. {dogs} take dogs and {cats} take cats.</p>
<div class="prose"><h2>How rescue licensing works in {sname}</h2><p>{esc(reg['law'])}</p>
<p>Official list: {ext(reg['registry_url'], reg['agency'])}. We compare our list with the state's every month and remove groups that are no longer on it.</p></div>
<h2>{sname} rescue groups by city</h2>
{lst}
{rest_html}
<h2>Questions people ask</h2>
{faq_html}
<div class="prose"><h2>Prefer to visit a shelter?</h2><p>Shelters have a building and walk-in hours. See <a href="/states/{sslug}/">animal shelters in {sname}</a>, <a href="/dogs-for-adoption/">dogs for adoption</a> and <a href="/cats-for-adoption/">cats for adoption</a>, or read <a href="/adopt-a-shelter-pet/">how to adopt a shelter pet</a>.</p></div>"""
        write(path, page(f"Animal Rescues in {sname}: {len(good)} Licensed Dog & Cat Rescue Groups | {BRAND}",
                         f"Find a licensed dog or cat rescue in {sname}. {len(good)} rescue groups checked against the {reg['agency']} list, with how to apply, fees and adoptable pets.",
                         body, path, f'<script type="application/ld+json">{json.dumps(ld)}</script>' + faq_ld
                         + crumbs_ld([("Home", "/"), ("Rescue groups", "/rescues/"), (sname, path)])))
        state_cards.append((sname, sslug, len(good), reg))

    if state_cards:
        total = sum(n for _, _, n, _ in state_cards)
        cards = "".join(f'<li><a href="/rescues/{sl}/">Animal rescues in {sn}</a> <span class="animal">({n} licensed rescue groups)</span></li>' for sn, sl, n, _ in state_cards)
        faqs = [("What is an animal rescue group?", "A rescue group is a nonprofit, usually run by volunteers, that takes in dogs or cats and cares for them in foster homes until they are adopted. Many pull animals from crowded shelters; some focus on one breed, on seniors or on animals with medical needs."),
                ("How is adopting from a rescue different from a shelter?", "You usually apply first. The rescue checks your application, may call your vet or landlord and may ask for a home visit, then arranges a meeting with the animal's foster family. It takes longer than a shelter, but the foster family can tell you exactly how the animal behaves in a home."),
                ("How can I tell a rescue is legitimate?", "In states that license rescues, look it up on the state's list. Anywhere, a sound rescue is a registered nonprofit, gives you vet records, uses a written adoption contract, takes the animal back if it does not work out, and never pressures you to pay before you have met the animal."),
                ("Why do you only list rescues in some states?", "We list rescue groups only in states where the government licenses or registers them and publishes the list. That lets us confirm every group against an official record and take it down if it loses its license."),
                ("Do rescues cost more than shelters?", "Often, yes. Rescue fees usually cover spay or neuter, vaccines, a microchip and sometimes transport and medical care, and rescues do not receive city or county funding.")]
        faq_html, faq_ld = faq_block(faqs)
        body = f"""<div class="crumbs"><a href="/">Home</a> / Rescue groups</div>
<img class="guide-ic" src="/assets/art/home.svg" alt="" width="72" height="72"><h1>Dog and cat rescue groups near you</h1>
<div class="prose"><p class="lede">{total:,} state-licensed animal rescue groups in {len(state_cards)} state{'s' if len(state_cards) != 1 else ''}, each checked against the government's official list and the rescue's own website.</p>
<p>Rescue groups keep animals in foster homes instead of a shelter building. We list them only in states that license or register rescues, so every group here can be confirmed on an official record.</p></div>
<h2>Choose your state</h2><ul class="cols">{cards}</ul>
<div class="prose"><h2>How adopting from a rescue works</h2>
<h3>1. Find a rescue and look at its animals</h3><p>Each rescue page links to that group's own adoptable pets.</p>
<h3>2. Apply</h3><p>Most rescues ask for an application before you meet an animal. Be ready with a vet reference and, if you rent, your landlord's pet policy.</p>
<h3>3. Talk and meet</h3><p>A volunteer calls you, and you meet the animal with its foster family or at an adoption event.</p>
<h3>4. Sign and pay</h3><p>You sign an adoption contract and pay the fee, which usually covers spay or neuter, vaccines and a microchip. See <a href="/adoption-fees/">what adoption fees cover</a>.</p></div>
<h2>Questions people ask</h2>
{faq_html}
<div class="prose"><h2>Looking for a shelter instead?</h2><p><a href="/#find">Search animal shelters by city</a>, see <a href="/rescue-dogs-near-me/">rescue dogs near you</a> and <a href="/rescue-cats-near-me/">rescue cats near you</a>, or read <a href="/fostering-vs-adopting/">fostering vs. adopting</a>.</p></div>"""
        write("/rescues/", page(f"Dog & Cat Rescue Groups Near Me: State-Licensed Animal Rescues | {BRAND}",
                                f"Find a licensed dog or cat rescue group near you. {total:,} animal rescues in {len(state_cards)} states, each checked against the state's official list, with how to apply and adopt.",
                                body, "/rescues/", faq_ld + crumbs_ld([("Home", "/"), ("Rescue groups", "/rescues/")])))
    return built


if __name__ == "__main__":
    regs, rows = load()
    want = sys.argv[2].upper() if len(sys.argv) > 2 else None
    for st in sorted({r["state"] for r in rows}):
        if want and st != want:
            continue
        rs = [r for r in rows if r["state"] == st]
        bad = [(r["org"], why_not(r)) for r in rs if why_not(r)]
        print(f"{st}: {len(rs)} records, {len(rs) - len(bad)} with a page, {len(bad)} name-only")
        for o, w in bad:
            print(f"   - {o}: {w}")
    if not rows:
        print("no rescue records yet")
