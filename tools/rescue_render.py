#!/usr/bin/env python3
"""Third reader for rescue websites: a real browser (Dec 8 2026).

Many small rescues build their site with a page builder that draws the text with JavaScript, so the plain reader saw an almost
empty page and the record was saved with a web address and nothing else. This pass opens those sites in headless Chromium, waits
for the page to draw, and saves the visible text in the same part format the research runs already use.

Same manners as the plain reader (tools/phone_fill.py): robots.txt is respected, directories and social sites are refused, one
site is read by one tab at a time with a pause between pages, and a page that answers with a bot check is left alone, never
worked around. Read-only on the web. Called from rescue_prefetch.py when RENDER=true.

Which groups: a record that has a website but is too thin for its own page, and either has no description at all or was never
pre-read (its website was found by search). Each is tried once (`render_tried` in the state's index.json)."""
import asyncio, json, os, re, sys, urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
import phone_fill as pf
from page_reader import page_links

PAGES = "https://raw.githubusercontent.com/CopernicusHedgeFund/shelterdayout/rescue-pages/{}/index.json"
WANT = re.compile(r"adopt|available|our[-_ ]?(dogs|cats|animals|pets)|fee|appl|process|how[-_ ]?to|about|who[-_ ]?we|mission|foster|volunteer|donat|event|faq|contact", re.I)
ORDER = ["adopt", "appl", "fee", "process", "about", "foster", "faq", "event", "volunteer", "donat", "contact"]
CHALLENGE = re.compile(r"just a moment|verify (that )?you are (a )?human|checking your browser|attention required|captcha|access denied|are you a robot|unusual traffic|enable javascript and cookies", re.I)
MIN_TEXT = 400      # visible characters across the pages read; less than this is not worth a research run's time
TABS = 6


def targets(st, old):
    import rescues as R
    f = ROOT / "data" / "rescues" / f"{st}.json"
    recs = json.loads(f.read_text()) if f.exists() else []
    d = lambda v: re.sub(r"\D", "", str(v or ""))
    out = []
    for r in recs:
        if not isinstance(r, dict) or not re.match(r"https?://", r.get("url") or "") or not d(r.get("ein")) or r.get("removed"):
            continue
        try: urlparse(r["url"]).netloc
        except Exception: continue          # a malformed address in one record must not stop the whole state
        why = R.why_not(r)
        if not why:
            continue
        ein = d(r["ein"])
        if ein in old.get("render_tried", []):
            continue
        if why.startswith("about text too short") or ein not in old.get("part_of", {}):
            out.append({"ein": ein, "name": r.get("org") or "", "city": r.get("city") or "", "state": st, "web": r["url"]})
    return out


async def read_page(ctx, url):
    """Visible text and raw HTML of one page, or None. A bot check or an error is a None, never something to get around."""
    if pf.BLOCK.search(url) or not await asyncio.to_thread(pf.allowed, url):
        return None
    page = await ctx.new_page()
    try:
        resp = await page.goto(url, wait_until="domcontentloaded", timeout=25000)
        if resp is None or resp.status >= 400:
            return None
        try: await page.wait_for_load_state("networkidle", timeout=8000)
        except Exception: pass
        await page.wait_for_timeout(600)
        text = " ".join((await page.inner_text("body")).split())
        if CHALLENGE.search(text[:600]) and len(text) < 1500:
            return None
        return page.url, text, await page.content()
    except Exception:
        return None
    finally:
        await page.close()
        await asyncio.sleep(1)


async def read_group(browser, g, sem):
    out = {"ein": g["ein"], "name": g["name"], "city": g["city"], "state": g["state"], "web": g["web"], "pages": [], "reread": True, "rendered": True}
    async with sem:
        ctx = await browser.new_context(user_agent=pf.UA_BROWSER, locale="en-US", java_script_enabled=True)
        await ctx.route(re.compile(r"\.(png|jpe?g|gif|webp|svg|woff2?|ttf|mp4|webm|ico)(\?|$)", re.I), lambda route: route.abort())
        try:
            try: first = await read_page(ctx, g["web"])
            except Exception: first = None
            if not first:
                return out
            final, text, html = first
            host = urlparse(final).netloc.replace("www.", "")
            out.update(final=final, mailto=sorted(set(re.findall(r'href=["\']mailto:([^"\'?]+)', html, re.I)))[:6],
                       tel=sorted(set(re.findall(r'href=["\']tel:([^"\']+)', html, re.I)))[:6])
            out["pages"].append({"url": final, "text": text[:7000]})
            links = page_links(final, html)
            inner = [(l, u) for l, u in links if urlparse(u).netloc.replace("www.", "") == host and u.rstrip("/") != final.rstrip("/")
                     and WANT.search(l + " " + urlparse(u).path) and not re.search(r"\.(pdf|jpg|png|docx?)$", u, re.I)]
            inner.sort(key=lambda lu: next((i for i, k in enumerate(ORDER) if k in (lu[0] + " " + lu[1]).lower()), 99))
            out["links"] = [[l, u] for l, u in inner[:25]]
            out["offsite"] = [[l, u] for l, u in links if urlparse(u).netloc.replace("www.", "") != host and re.search(r"adopt|appl|petfinder|adoptapet|shelterluv|petstablished|donat", l + u, re.I)][:8]
            seen = set()
            for l, u in inner:
                if len(out["pages"]) >= 7: break
                if u.split("#")[0] in seen: continue
                seen.add(u.split("#")[0])
                got = await read_page(ctx, u)
                if got and len(got[1]) > 80:
                    out["pages"].append({"url": got[0], "label": l, "text": got[1][:7000]})
        finally:
            await ctx.close()
    return out


async def read_all(groups):
    from playwright.async_api import async_playwright
    sem = asyncio.Semaphore(TABS)
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        try:
            res = await asyncio.gather(*(read_group(browser, g, sem) for g in groups), return_exceptions=True)
            # one site with a broken link on it (an "Invalid IPv6 URL", say) must not lose the whole state
            return [r if isinstance(r, dict) else {"ein": g["ein"], "name": g["name"], "city": g["city"], "state": g["state"], "web": g["web"], "pages": []}
                    for r, g in zip(res, groups)]
        finally:
            await browser.close()


def render_state(st, d):
    try: old = json.load(urllib.request.urlopen(PAGES.format(st), timeout=120))
    except Exception: old = {"state": st, "read": 0, "parts": 0, "not_loaded": [], "part_of": {}}
    want = targets(st, old)
    res = asyncio.run(read_all(want)) if want else []
    good = [r for r in res if sum(len(p["text"]) for p in r["pages"]) >= MIN_TEXT]
    parts = [good[i:i + 10] for i in range(0, len(good), 10)]
    for i, p in enumerate(parts, old["parts"] + 1):
        (d / f"part-{i:03d}.json").write_text(json.dumps(p, ensure_ascii=False))
        for r in p: old["part_of"][r["ein"]] = i
    old["rendered"] = sorted(set(old.get("rendered", [])) | {r["ein"] for r in good})
    old["render_tried"] = sorted(set(old.get("render_tried", [])) | {g["ein"] for g in want})
    old["read"] = old.get("read", 0) + len(good); old["parts"] += len(parts)
    (d / "index.json").write_text(json.dumps(old, ensure_ascii=False))
    print(st, "browser read tried", len(want), "read", len(good), "new parts", len(parts))
