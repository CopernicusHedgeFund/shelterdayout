#!/usr/bin/env python3
"""Build the twice-monthly ShelterDayOut + ShelterAdoption impact & traffic email for Ward.

Usage:  python3 tools/report_email.py <traffic_live.json> <out_dir>
Writes <out_dir>/email.html, chart PNGs, and <out_dir>/manifest.json:
  {"subject": ..., "text": <plain-text fallback>, "images": [png paths in cid:att0.. order]}
The HTML references each chart as cid:attN, matching the order in "images".
Counts only (no visitor details). Exact numbers, never rounded.
"""
import json, glob, os, sys, datetime as dt
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

SRC, OUT = sys.argv[1], sys.argv[2]
# Optional third argument: a JSON file of short, nameless notes from people's outing requests, written by the report task
# from the private inbox log (Ward, Dec 17 2026: "maybe add some of those to the monthly traffic reports").
# Format: [{"date": "Dec 17", "shelter": "North Shore Animal League America (Port Washington, NY)", "text": "..."}]
STORIES = []
if len(sys.argv) > 3 and os.path.exists(sys.argv[3]):
    try: STORIES = [x for x in json.load(open(sys.argv[3])) if isinstance(x, dict) and str(x.get("text", "")).strip()][:6]
    except Exception: STORIES = []
os.makedirs(OUT, exist_ok=True)
d = json.load(open(SRC))
SITES = [("shelterdayout.com", "ShelterDayOut"), ("shelteradoption.com", "ShelterAdoption"), ("petrescuenearme.com", "PetRescueNearMe")]
TEAL, ORANGE, PURPLE, PINK, GOLD, GREEN, GRAY = "#1f9e89", "#f28e2b", "#7b61ff", "#e15779", "#e8b100", "#4caf50", "#9aa5b1"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 13, "figure.dpi": 110})

# ---- combine both sites by day
days = {}
for host, _ in SITES:
    for x in d["sites"].get(host, {}).get("daily", []):
        a = days.setdefault(x["date"], {"views": 0, "visitors": 0, "pv": 0, "pu": 0})
        a["views"] += x["views"]; a["visitors"] += x["visitors"]
        a["pv"] += x["people_views"]; a["pu"] += x["people_visitors"]
dates = sorted(days)
today = dt.date.fromisoformat(d["generated"][:10])
period_start = today - dt.timedelta(days=15)
labels = [dt.date.fromisoformat(x).strftime("%b %-d") for x in dates]

def cum(key):
    t, out = 0, []
    for x in dates:
        t += days[x][key]; out.append(t)
    return out

def in_period(x): return dt.date.fromisoformat(x) > period_start
P = {k: sum(days[x][k] for x in dates if in_period(x)) for k in ("views", "visitors", "pv", "pu")}
T = {k: sum(days[x][k] for x in dates) for k in ("views", "visitors", "pv", "pu")}
best_day = max(dates, key=lambda x: days[x]["pu"]) if dates else None

imgs = []
def save(fig, name):
    p = os.path.join(OUT, name); fig.tight_layout(); fig.savefig(p, facecolor="white"); plt.close(fig)
    imgs.append(p); return f"cid:att{len(imgs) - 1}"

def thin_ticks(ax):
    n = len(labels); step = max(1, n // 10)
    ax.set_xticks(range(0, n, step)); ax.set_xticklabels(labels[::step], rotation=0)

def line_chart(title, a, b, la, lb, ca, cb, name):
    fig, ax = plt.subplots(figsize=(8, 3.2))
    x = range(len(dates))
    ax.plot(x, a, color=ca, lw=3, marker="o", ms=4, label=la); ax.fill_between(x, a, color=ca, alpha=.08)
    ax.plot(x, b, color=cb, lw=3, marker="o", ms=4, label=lb)
    ax.set_title(title); ax.legend(frameon=False, loc="upper left"); thin_ticks(ax)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True)); ax.grid(axis="y", alpha=.25)
    return save(fig, name)

def bar_chart(title, a, b, la, lb, ca, cb, name):
    fig, ax = plt.subplots(figsize=(8, 2.8))
    x = range(len(dates)); w = .4
    ax.bar([i - w / 2 for i in x], a, w, color=ca, label=la); ax.bar([i + w / 2 for i in x], b, w, color=cb, label=lb)
    ax.set_title(title); ax.legend(frameon=False, loc="upper left"); thin_ticks(ax)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True)); ax.grid(axis="y", alpha=.25)
    return save(fig, name)

c1 = line_chart("Running total since launch (incl. bots)", cum("views"), cum("visitors"), "Page views", "Visitors", GRAY, TEAL, "c1.png")
c2 = bar_chart("Daily volume (incl. bots)", [days[x]["views"] for x in dates], [days[x]["visitors"] for x in dates], "Page views", "Visitors", GRAY, TEAL, "c2.png")
c3 = line_chart("Real people only: running total", cum("pv"), cum("pu"), "Page views", "Visitors", ORANGE, PURPLE, "c3.png")
c4 = bar_chart("Real people only: daily volume", [days[x]["pv"] for x in dates], [days[x]["pu"] for x in dates], "Page views", "Visitors", ORANGE, PURPLE, "c4.png")

# ---- sources per site (period)
src_html, src_text = "", ""
for host, nice in SITES:
    ps = d["sites"].get(host, {}).get("people_sources", {})
    per = {}
    for day, m in ps.get("daily", {}).items():
        if in_period(day):
            for k, v in m.items(): per[k] = per.get(k, 0) + v
    tot = ps.get("since_launch", {})
    keys = sorted(set(per) | set(tot), key=lambda k: -(per.get(k, 0) * 1000 + tot.get(k, 0)))
    if keys:
        fig, ax = plt.subplots(figsize=(8, 0.45 * len(keys) + 1))
        ks = keys[::-1]; vals = [per.get(k, 0) for k in ks]
        cols = [ {"google": "#4285f4", "bing": "#008373", "facebook": "#1877f2", "instagram": "#c13584", "direct": GOLD}.get(k, GREEN) for k in ks]
        ax.barh(ks, vals, color=cols)
        for i, v in enumerate(vals): ax.text(v, i, f" {v}", va="center")
        ax.set_title(f"{nice}: where real visitors came from (last 15 days)"); ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        cid = save(fig, f"src_{nice}.png")
        rows = "".join(f"<tr><td style='padding:4px 10px'>{k}</td><td style='padding:4px 10px;text-align:right'><b>{per.get(k,0)}</b></td><td style='padding:4px 10px;text-align:right;color:#666'>{tot.get(k,0)}</td></tr>" for k in keys)
        src_html += f"""<img src="{cid}" width="600" style="width:100%;max-width:600px;display:block;margin:10px 0">
<table style="border-collapse:collapse;font-size:14px;margin:0 0 18px"><tr style="color:#666"><td style='padding:4px 10px'>Source</td><td style='padding:4px 10px'>Last 15 days</td><td style='padding:4px 10px'>Since launch</td></tr>{rows}</table>"""
        src_text += f"\n{nice} sources (last 15 days / since launch): " + ", ".join(f"{k} {per.get(k,0)}/{tot.get(k,0)}" for k in keys)

# ---- impact
imp = d.get("impact") or {}
idays = {x["date"]: x for x in imp.get("daily", [])}
idates = sorted(set(idays) | set(dates))
ilabels = [dt.date.fromisoformat(x).strftime("%b %-d") for x in idates]
ACTIONS = [("requests_sent", "Outing requests to shelters", PINK), ("clicks_website", "Clicks to shelter websites", TEAL),
           ("clicks_program", "Clicks to day-out program pages", ORANGE), ("clicks_adopt", "Clicks to adoptable animals", PURPLE),
           ("clicks_events", "Clicks to adoption events", GOLD), ("clicks_phone", "Taps to call a shelter", GREEN),
           ("clicks_email", "Taps to email a shelter", "#00acc1"), ("suggestions", "Suggestions from visitors", GRAY)]
present = [a for a in ACTIONS if any(idays.get(x, {}).get(a[0], 0) for x in idates)] or ACTIONS[:3]
fig, ax = plt.subplots(figsize=(8, 3.4))
n = len(present); w = .8 / n
for j, (k, lab, col) in enumerate(present):
    ax.bar([i - .4 + w / 2 + j * w for i in range(len(idates))], [idays.get(x, {}).get(k, 0) for x in idates], w, color=col, label=lab)
ax.set_title("Impact daily volume: how people reached shelters"); ax.legend(frameon=False, fontsize=9, ncol=2, loc="upper left")
step = max(1, len(idates) // 10); ax.set_xticks(range(0, len(idates), step)); ax.set_xticklabels(ilabels[::step])
ax.yaxis.set_major_locator(MaxNLocator(integer=True)); ax.grid(axis="y", alpha=.25)
c6 = save(fig, "impact.png")
fig, ax = plt.subplots(figsize=(8, 2.6))
a = [idays.get(x, {}).get("clicks_from_adopt", 0) for x in idates]; b = [idays.get(x, {}).get("clicks_from_dayout", 0) for x in idates]
r = [idays.get(x, {}).get("clicks_from_rescue", 0) for x in idates]   # petrescuenearme.com, live Dec 9, 2026
ax.bar([i - .27 for i in range(len(idates))], a, .27, color=PURPLE, label="From ShelterAdoption")
ax.bar([i for i in range(len(idates))], b, .27, color=TEAL, label="From ShelterDayOut")
ax.bar([i + .27 for i in range(len(idates))], r, .27, color=ORANGE, label="From PetRescueNearMe")
ax.set_title("Click-throughs to shelters and rescues, by site"); ax.legend(frameon=False, loc="upper left")
ax.set_xticks(range(0, len(idates), step)); ax.set_xticklabels(ilabels[::step]); ax.yaxis.set_major_locator(MaxNLocator(integer=True)); ax.grid(axis="y", alpha=.25)
c7 = save(fig, "impact_sites.png")

def isum(k, period=False): return sum(v.get(k, 0) for x, v in idays.items() if (not period or in_period(x)))
clicks_p = sum(isum(k, True) for k in ("clicks_from_adopt", "clicks_from_dayout", "clicks_from_rescue"))
clicks_t = sum(isum(k) for k in ("clicks_from_adopt", "clicks_from_dayout", "clicks_from_rescue"))
req_p, req_t = isum("requests_sent", True), isum("requests_sent")
helped_p = clicks_p + req_p
ins_p = isum("insurance_clicks", True); ins_t = isum("insurance_clicks")   # pet-insurance guide link on Find a Vet pages (added Nov 30, 2026)
ov_p = isum("onlinevet_clicks", True); ov_t = isum("onlinevet_clicks")   # online-vet link on Find a Vet pages (test, added Nov 30, 2026)
top = list((imp.get("top_shelters_by_clicks") or {}).items())[:10]
def pretty(slug): return " ".join(w.capitalize() if len(w) > 2 else w.upper() for w in slug.split("-"))
top_html = "".join(f"<li>{pretty(s)} <span style='color:#888'>({c})</span></li>" for s, c in top) or "<li>Counting started Nov 28, 2026; the first shelters will show here.</li>"

# ---- directory size
sh = pr = op = ev = 0
for f in glob.glob("data/sweep/*.json"):
    for r in json.load(open(f)):
        sh += 1; ev += len(r.get("events") or [])
        st = r.get("status"); pr += st in ("Open to public", "Volunteers only", "Needs check", "Paused"); op += st == "Open to public"

# ---- feel-good lines (true, from the numbers)
cheer = []
if helped_p: cheer.append(f"In the last 15 days, your sites pointed people to shelters <b>{helped_p}</b> times. Every one of those is someone looking at a dog or cat who needs a home or a day out.")
if best_day: cheer.append(f"Your busiest day so far was <b>{dt.date.fromisoformat(best_day).strftime('%B %-d')}</b>, with <b>{days[best_day]['pu']}</b> real visitors.")
cheer.append(f"Right now <b>{sh:,}</b> shelters are listed, <b>{pr}</b> with day-out or cat programs (<b>{op}</b> open to the public), and <b>{ev}</b> upcoming adoption events, kept fresh every month without you lifting a finger.")
cheer.append("Shelters say even one day out helps a dog relax, shows off its personality, and gets it noticed by adopters. You built the map that helps people find those chances.")

def card(num, label, color):
    return f"<td style='padding:6px'><div style='background:{color};color:#fff;border-radius:14px;padding:14px 10px;text-align:center'><div style='font-size:26px;font-weight:800'>{num}</div><div style='font-size:12px'>{label}</div></div></td>"

period_label = f"{(period_start + dt.timedelta(days=1)).strftime('%B %-d')} to {today.strftime('%B %-d, %Y')}"
_o = d.get("outreach") or {}
_ob = [v for k, v in (_o.get("by_day") or {}).items() if k >= period_start.isoformat()]
def _esc(x): return str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
stories_html = "" if not STORIES else ('<h2 style="color:#e15779;margin:22px 0 6px">🐶 In their own words: why people asked</h2>'
    '<p style="font-size:15px;margin-bottom:6px">A few of the outing requests people sent through ShelterDayOut (names left out):</p>'
    + "".join(f'<div style="border-left:4px solid #f4b6c5;background:#fff6f8;padding:9px 12px;margin:8px 0;font-size:15px;line-height:1.5">'
              f'{_esc(x.get("text", "").strip())}<div style="font-size:12.5px;color:#888;margin-top:3px">{_esc(" · ".join(v for v in (str(x.get("shelter", "")).strip(), str(x.get("date", "")).strip()) if v))}</div></div>'
              for x in STORIES))
outreach_html = "" if not _o else (f'<h2 style="color:#e15779;margin:22px 0 6px">📣 Outreach</h2><p style="font-size:15px">Last 15 days: <b>{sum(v.get("shelters", 0) for v in _ob)}</b> shelters invited to add our badge and <b>{sum(v.get("press", 0) for v in _ob)}</b> local press pitches sent. '
    f'Since the start: <b>{_o.get("shelters_emailed", 0)}</b> shelters invited and <b>{_o.get("press_pitches_sent", 0)}</b> press pitches. '
    f'Shelter websites now sending visitors to us (badge or link): <b>{_o.get("shelter_sites_linking_to_us", 0)}</b>.</p>')
html = f"""<!DOCTYPE html><html><body style="margin:0;background:#fff7ee;font-family:Helvetica,Arial,sans-serif;color:#222">
<div style="max-width:640px;margin:0 auto;background:#ffffff">
<div style="background:linear-gradient(135deg,#f28e2b,#e15779);background-color:#f28e2b;color:#fff;padding:28px 24px;text-align:center">
<div style="font-size:40px">🐶 🐾 🐱</div>
<h1 style="margin:8px 0 4px;font-size:26px">You're helping shelter animals get seen</h1>
<div style="font-size:15px;opacity:.95">ShelterDayOut + ShelterAdoption impact report · {period_label}</div></div>
<div style="padding:18px 20px">
<table width="100%" style="border-collapse:collapse"><tr>
{card(helped_p, "times people were sent to a shelter (15 days)", PINK)}{card(P['pu'], "real visitors (15 days)", PURPLE)}{card(T['pu'], "real visitors since launch", TEAL)}
</tr></table>
<h2 style="color:#e15779;margin:22px 0 6px">💛 What you did this half-month</h2>
<ul style="font-size:15px;line-height:1.55;padding-left:20px">{''.join(f'<li>{c}</li>' for c in cheer)}</ul>

<h2 style="color:#e15779;margin:22px 0 6px">🐾 Impact: people you sent to shelters</h2>
<p style="font-size:15px">Last 15 days: <b>{clicks_p}</b> click-throughs to shelters' own pages and <b>{req_p}</b> outing requests emailed straight to shelters. Since launch: <b>{clicks_t}</b> click-throughs and <b>{req_t}</b> outing requests.</p>
<p style="font-size:15px">Online vet link (Find a Vet pages, test): <b>{ov_p}</b> clicks in the last 15 days, <b>{ov_t}</b> since it was added on Nov 30, 2026. These are counted apart from shelter click-throughs.</p>
<p style="font-size:15px">Pet insurance guide link (Find a Vet pages, to petinsurancedatabase.com): <b>{ins_p}</b> clicks in the last 15 days, <b>{ins_t}</b> since it was added on Nov 30, 2026. Also counted apart from shelter click-throughs.</p>
<img src="{c6}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">
<img src="{c7}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">
<p style="font-size:15px;margin-bottom:4px"><b>Shelters people were sent to most:</b></p><ol style="font-size:14px;margin-top:4px">{top_html}</ol>

{stories_html}
{outreach_html}
<h2 style="color:#1f9e89;margin:26px 0 6px">📈 Traffic, both sites</h2>
<p style="font-size:15px">Last 15 days: <b>{P['pu']}</b> real people viewed <b>{P['pv']}</b> pages (including bots: <b>{P['visitors']}</b> visitors, <b>{P['views']}</b> page views).<br>
Since launch: <b>{T['pu']}</b> real people, <b>{T['pv']}</b> real page views (including bots: <b>{T['visitors']}</b> visitors, <b>{T['views']}</b> page views).</p>
<img src="{c1}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">
<img src="{c2}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">
<img src="{c3}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">
<img src="{c4}" width="600" style="width:100%;max-width:600px;display:block;margin:6px 0">

<h2 style="color:#1f9e89;margin:26px 0 6px">🔎 Where real visitors came from</h2>
{src_html}
<div style="background:#fff2e6;border-radius:14px;padding:16px 18px;margin:24px 0;font-size:15px;line-height:1.5">
🐕 <b>Thank you, Ward.</b> Behind every number here is a dog or cat waiting in a kennel, and a person who found their way to them because of what you built. That matters.</div>
<p style="font-size:12px;color:#888;text-align:center">Counts only, no visitor details. Real people = bot visits removed. Data as of {d['generated'][:16].replace('T',' ')} UTC.<br>ShelterDayOut and ShelterAdoption are free directories run by Charity Good.</p>
</div></div></body></html>"""
open(os.path.join(OUT, "email.html"), "w").write(html)
# ---- PDF copy to keep: same page, images as local files, printed by headless Chrome (wkhtmltopdf fallback)
import re, subprocess, shutil
page = re.sub(r'cid:att(\d+)', lambda m: "file://" + os.path.abspath(imgs[int(m.group(1))]), html)
page = page.replace("<body ", "<body style=\"-webkit-print-color-adjust:exact;print-color-adjust:exact\" data-x ", 1)
pdf_html = os.path.abspath(os.path.join(OUT, "report_print.html")); open(pdf_html, "w").write(page)
pdf = os.path.abspath(os.path.join(OUT, f"ShelterDayOut-impact-report-{today.isoformat()}.pdf"))
chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
ok = False
if chrome:
    r = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files",
                        "--no-pdf-header-footer", f"--print-to-pdf={pdf}", "file://" + pdf_html], capture_output=True, timeout=120)
    ok = os.path.exists(pdf) and os.path.getsize(pdf) > 10000
if not ok and shutil.which("wkhtmltopdf"):
    subprocess.run(["wkhtmltopdf", "--enable-local-file-access", "-q", pdf_html, pdf], capture_output=True, timeout=120)
    ok = os.path.exists(pdf) and os.path.getsize(pdf) > 10000
text = (f"ShelterDayOut + ShelterAdoption impact report, {period_label}\n"
        f"People sent to shelters (15 days): {helped_p} ({clicks_p} click-throughs, {req_p} outing requests)\n"
        f"Real visitors: {P['pu']} (15 days), {T['pu']} since launch. Incl. bots: {P['visitors']} / {T['visitors']}.\n"
        f"Directory: {sh} shelters, {pr} programs ({op} open to the public), {ev} upcoming events.{src_text}\n")
json.dump({"subject": f"🐾 Your shelter sites helped {helped_p} times in the last 15 days ({today.strftime('%b %-d')})",
           "text": text, "images": imgs, "pdf": pdf if ok else None}, open(os.path.join(OUT, "manifest.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps({"subject": f"helped {helped_p}", "images": len(imgs)}))
