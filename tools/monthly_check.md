**First step, before anything else: load the web tools.** WebFetch and WebSearch are often deferred in cloud runs, so they may not show in your tool list at the start. Call ToolSearch with query "select:WebFetch,WebSearch" to load them, then use WebFetch to read each shelter's own pages. This is the approved way to read sites. Do not use curl or the shell for websites (the network allowlist blocks them), and do not stop because the shell is blocked. If ToolSearch cannot load WebFetch (normal in cloud scheduled runs: it returns only WebSearch), read each page with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", run in the foreground, one or a few URLs per call, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. Never stop just because WebFetch is missing. **The reader can only open URLs that already appeared in this conversation from a WebSearch result or an earlier reader report.** A URL you only saw in a repo file (data/sweep/*.json, these instructions) fails with PROVENANCE_REQUIRED ("permission request ... not answered in time"), because nobody is there to approve it. So for each entry: first WebSearch its name + city + state (e.g. "Austin Animal Services doggie day out Austin TX"), then give the reader URLs from those results; for further pages, WebSearch again (e.g. name + "events" or "contact") so the page itself appears in results; links the reader listed in an earlier report work only sometimes (on a host already seen in search results), and links it finds inside one call are never followed. If an entry's site never shows up in search results, skip it and leave its checked_on unchanged.

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

# Monthly listing check (instructions for one cloud run)

**Tools:** WebSearch and WebFetch are approved for this run: use them freely, directly, as often as the job needs. Nobody needs to approve anything.

**Stay in the foreground until the job is finished.** Do every step yourself in this one session. No Agent/Task tool, no subagents (the only exception: the foreground "web-fetch" page-reader agent, used just to read web pages when WebFetch is missing), no background commands. Do not end your reply until your scope is saved and pushed. Commit and push after every 20 listings checked.

**A batch push is NOT the end of the job.** "Your scope" means every listing `tools/worklist.py <STATES>` prints, not the first 20. After each push, go straight back to the worklist and take the next listing. Only stop when every listing has checked_on = today or was skipped because its site never appeared in search results (or you are truly out of time). Before your final reply, re-run `python3 tools/worklist.py <STATES>` and count listings whose checked_on is not today; if that number is more than about 10% of your scope and you still have time, keep going. (On 2026-12-01 the NY, OH and GA runs each pushed one batch of 11-20 listings and then ended after 5-11 minutes, leaving 130-160 listings unchecked.)

**Big scopes (over about 200 listings, e.g. TX, CA) run out of session room after roughly an hour** (on 2026-12-01 TX stopped at 143/326 and CA at 112/291). To get further: check listings with a program (status "Open to public", "Volunteers only", "Paused", "Needs check") first, then the rest oldest-checked first; give the reader several URLs per call and ask for a short report with only the facts you need; don't re-read a page you've already confirmed; skip a listing at once when its own site doesn't show up in search. Push every 20 as usual so nothing is lost when the session ends.

Follow the data rules in tools/sweep_round5.md (facts only from shelters' own sites and government pages, respect robots.txt, no headless browsers, never use directories as sources). Commit messages: "Monthly check <STATE>: N checked, +E events, -P past events, +G programs, F fixes".

## The fast path
1. `python3 tools/worklist.py <STATES>` lists every listing in your scope, oldest-checked first, with its saved direct pages
   (events_url, programs_url, contact_url) plus phone and email.
2. For each listing, open the saved pages directly (no hunting):
   - events_url: add upcoming adoption events / fee specials for the next 4 months; remove past events.
   - programs_url: confirm the day-out / sleepover / cat program still runs (name, status, offers); if the entry has no
     program, check for one under any name (see the word list in tools/sweep_round7.md, Pass E step 2).
   - contact_url (or home page): confirm phone and email_main; fix if changed.
   - If a saved page is gone (404) or moved, find the new page on the shelter's site and save the new address.
   - If the shelter has closed for good (its own site or the government says so), remove the entry.
3. **If `data/SITE_HOLD` exists, skip this step** (no new listings while the hold is on).
   **Quick new-shelter check (after all listings are done).** For each state in your scope, run 2 to 3 WebSearches such as
   "new animal shelter opens <state>", "new humane society <state> <current year>", "animal shelter grand opening <state>".
   For any shelter that is not already in data/sweep/<STATE>.json (match by name and city), confirm it on its own site or a
   government page and add it using the new-entry format and rules in tools/sweep_round5.md, Pass B. The full county-by-county
   search happens in the quarterly sweep; this is just a fast catch for openings in between.
4. Set "checked_on" to today (YYYY-MM-DD) for every listing you checked, and save any missing events_url / programs_url /
   contact_url you found along the way, so next month is even faster.
5. Rebuild (`python3 build.py`), `python3 tools/site_check.py`, commit, `git pull --rebase` (on dist/ or dist_adopt/ conflicts
   take either side, rebuild, recommit), push.

End with exact counts: listings checked, new shelters added, events added, past events removed, programs added or changed, phones/emails fixed,
pages re-found, entries removed, and any listings left unchecked (they will be first in line next month).
