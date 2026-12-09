#!/usr/bin/env python3
"""What pre-read work is still waiting for a state: websites the guess job found (index.json `guessed`) that have no finished record
yet, and second reads (`reread`) whose record still carries "reread": true.  Usage: python3 tools/rescue_guess_left.py TX [CA ...]
Prints one line per state and, with --list, the EINs and which part file holds each."""
import json, os, re, subprocess, sys

ENRICH = {}


def left(st):
    subprocess.run(["git", "fetch", "-q", "origin", "rescue-pages"], check=False)
    try: ix = json.loads(subprocess.run(["git", "show", f"origin/rescue-pages:{st}/index.json"], capture_output=True, text=True).stdout)
    except Exception: return [], [], {}
    d = lambda v: re.sub(r"\D", "", str(v or ""))
    recs = {d(r.get("ein")): r for r in (json.load(open(f"data/rescues/{st}.json")) if os.path.exists(f"data/rescues/{st}.json") else []) if isinstance(r, dict)}
    rows = {d(r.get("ein")): r for r in json.load(open(f"data/rescues/{st}_registry.json"))}
    g = [e for e in ix.get("guessed", {}) if not recs.get(e, {}).get("url") and not rows.get(e, {}).get("guess_rejected")]
    r = [e for e in ix.get("reread", []) if recs.get(e, {}).get("reread")]
    # browser pass (tools/rescue_render.py): a page the plain reader saw as empty has now been read; waiting until the row says render_done
    r += [e for e in ix.get("rendered", []) if e in recs and not rows.get(e, {}).get("render_done") and e not in r]
    # enrich pass: a record that was written from its pre-read pages but is still too thin for its own page. One more careful look.
    import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import rescues as R
    part = ix.get("part_of", {})
    global ENRICH
    ENRICH[st] = [(e, R.why_not(x)) for e, x in recs.items() if e in part and e not in g and e not in r and x.get("url") and R.why_not(x)
                  and not rows.get(e, {}).get("enrich_done") and not rows.get(e, {}).get("render_done")]
    return g, r, part

if __name__ == "__main__":
    show = "--list" in sys.argv
    for st in [a for a in sys.argv[1:] if not a.startswith("-")]:
        g, r, part = left(st)
        print(f"{st}: {len(g)} guessed websites and {len(r)} second reads still to write; {len(ENRICH.get(st, []))} thin records to enrich")
        if show:
            for e in g: print(f"  guessed {e} part {part.get(e)}")
            for e in r: print(f"  reread  {e} part {part.get(e)}")
            for e, why in ENRICH.get(st, []): print(f"  enrich  {e} part {part.get(e)} missing: {why}")
