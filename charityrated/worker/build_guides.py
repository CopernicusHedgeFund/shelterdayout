#!/usr/bin/env python3
"""Compile guides/*.json into src/guides.js (bundled into the Worker). Fails if a guide breaks the content rules."""
import glob, json, re, sys
ALLOWED = {"h2","h3","p","ul","ol","li","table","tr","th","td","a","strong","em","thead","tbody"}
BANNED = re.compile(r"charity ?navigator|guidestar|candid\.org|charitywatch|give\.org|wise giving|givewell|propublica", re.I)
out, bad = {}, []
for p in sorted(glob.glob("guides/*.json")):
    g = json.load(open(p)); slug = g["slug"]
    tags = set(t.lower() for t in re.findall(r"</?([a-zA-Z0-9]+)", g["body_html"]))
    words = len(re.sub(r"<[^>]+>", " ", g["body_html"]).split())
    probs = []
    if tags - ALLOWED: probs.append(f"tags {tags - ALLOWED}")
    if BANNED.search(g["body_html"] + json.dumps(g.get("faq", []))): probs.append("names another rating site")
    if len(g["title"]) > 62: probs.append(f"title {len(g['title'])} chars")
    if words < 800: probs.append(f"only {words} words")
    if not g.get("sources"): probs.append("no sources")
    if any(not re.match(r"https://([a-z0-9-]+\.)*(irs|ftc|usa|fema|ready|consumerfinance|congress)\.gov/|https://[a-z0-9.-]+\.gov/|https://(www\.)?ag\.state\.[a-z]{2}\.us/", s["url"]) for s in g["sources"]): probs.append("non-.gov source")
    if probs: bad.append((slug, probs)); continue
    g["words"] = words; out[slug] = g
open("src/guides.js", "w").write("export const GUIDES = " + json.dumps(out, ensure_ascii=False) + ";\n")
print("guides ok:", len(out), sorted(out)); [print("HELD", s, p) for s, p in bad]
