**First step, before anything else: load the web tools.** WebFetch and WebSearch are often deferred in cloud runs, so they may not show in your tool list at the start. Call ToolSearch with query "select:WebFetch,WebSearch" to load them, then use WebFetch to read each shelter's own pages. This is the approved way to read sites. Do not use curl or the shell for websites (the network allowlist blocks them), and do not stop because the shell is blocked. If ToolSearch cannot load WebFetch (normal in cloud scheduled runs: it returns only WebSearch), read each page with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", run in the foreground, one or a few URLs per call, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. Never stop just because WebFetch is missing. **The reader can only open URLs that already appeared in this conversation from a WebSearch result or an earlier reader report.** A URL you only saw in a repo file (data/sweep/*.json, these instructions) fails with PROVENANCE_REQUIRED ("permission request ... not answered in time"), because nobody is there to approve it. So for each entry: first WebSearch its name + city + state (e.g. "Austin Animal Services doggie day out Austin TX"), then give the reader URLs from those results; for further pages, WebSearch again (e.g. name + "events" or "contact") so the page itself appears in results; links the reader listed in an earlier report work only sometimes (on a host already seen in search results), and links it finds inside one call are never followed. If an entry's site never shows up in search results, skip it and leave its checked_on unchanged.

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

# Round 5: final national deep sweep (instructions for one cloud run)


**Tools:** WebSearch and WebFetch are approved for this run: use them freely, directly, as often as the job needs. Nobody needs to approve anything.

**Stay in the foreground until the job is finished.** Do every step yourself in this one session. Never start background work: no Agent/Task tool, no subagents (the only exception: the foreground "web-fetch" page-reader agent, used just to read web pages when WebFetch is missing), no `run_in_background` commands, no Monitor, no sleeping until later. Do not end your reply (and so the session) until your whole scope is checked, saved and pushed. If you end early, everything still running is killed and nothing is saved. If the scope is too big, save and push every ~25 entries and keep going.

Also used by the QUARTERLY full sweeps (the 6th of February, May, August and November). If your trigger message says "quarterly", follow
everything below the same way, but write "quarterly" instead of "round 5" in commit messages, set "checked" to the current
month and year, and add events through the end of the second month after the current one (this replaces the fixed "through March 31, 2027" date in Pass A). Pass B (new shelters) is required in quarterly runs: do it for every state in your scope.

ShelterDayOut.com and ShelterAdoption.com are free shelter directories operated by AltMountain LLC for Philip "Ward" McKinley III.
This is the last big national pass and the foundation for both sites, so be thorough. Your trigger message names your
SCOPE (states, sometimes a city range). Work in the cloud without asking questions.

## Rules for this run
- Finish inside this one session. Do NOT schedule any follow-up or continuation tasks (no send_later, no create_trigger).
- Pace web requests (other runs share the limits): on an error or 429, wait 2 minutes and retry; after 5 failures in a row, save what you have and stop.
- Never send email.
- Data permissions: use only shelters' own websites and government pages for facts. Directory sites (Petfinder, Adopt-a-Pet, shelterlist, causeiq) only to discover names; never copy from them. Never scrape bestfriends.org's dashboard; skip Shelter Animals Count data. Respect robots.txt. Never use Facebook, Yelp, Google listings or search snippets as the source of a fact. Don't use a headless browser to get past bot blocks; if a site blocks you, move on.

## Repo
GitHub CopernicusHedgeFund/shelterdayout, branch main (push access is attached; use `gh api` REST, not GraphQL). Pushing to main publishes both sites within the hour.
Each state's list is data/sweep/<STATE>.json (format in data/sweep/README.md). Edit ONLY the files for your scope, and for a city range only entries whose "city" starts with a letter in that range.

## Pass A (most important): check every existing entry in your scope
For each entry, open its own site with WebFetch: the listed page, then up to 4 more same-site pages that matter (home, events or calendar, programs, volunteer, foster, "get involved"). Then:
1. **Day-out programs.** If the shelter's own site describes a program where the public or volunteers take an animal out or home for a short time (doggy day out, dog for a day, field trip, day trip, daycation, staycation, sleepover, weekend foster, hiking or trail buddy, running buddy, beach day, rent-a-dog, borrow a buddy, foster for a day, cat lounge or cat visits), set "program" (its name), "status" (Open to public / Volunteers only / Needs check / Paused), "offers" (short, e.g. "Day trips, sleepovers"), "animals", "notes" (one plain sentence of how it works), "url" (the program page) and "email_program" if listed. If an existing program is clearly gone from the site, set status "Needs check" and say so in "notes".
2. **Adoption events.** Add every upcoming event from the shelter's own site through March 31, 2027 to "events": [{"date":"YYYY-MM-DD","end":"YYYY-MM-DD" (optional),"title":"...","url":"...","place":"..."}]: adoption days, open houses, fee-waived or reduced-fee specials, holiday adoption events, mobile adoption stops. Future dates only; drop past ones; no duplicates.
3. **Fill gaps from the same pages:** missing "phone" (main public line, written "(555) 555-5555", never fax, clinic or a staff direct line), missing "email_main" (public email on their own site), a wrong name or city, or a "url" that has clearly moved to a new official address.
4. If the official site says the shelter has closed for good, remove the entry. Remove entries that turn out not to be shelters (vets, boarding, foster-only rescues with no facility, wildlife or farm sanctuaries).
5. Set "checked" to the current month and year (e.g. "November 2026") on every entry you open.

## Pass B: find shelters still missing
Then list which counties and cities in your scope already have entries and search the rest: "<county> County animal shelter <state>", "<county> County humane society", "animal shelter <city>" for every city over ~10,000 people, and the state's licensed-shelter list if one exists. Add every shelter that houses adoptable dogs and/or cats (county/city shelters, animal services and animal control, dog wardens, humane societies, SPCAs, nonprofit shelters with a physical adoption facility), no duplicates by name+city, confirmed on its own website or a government page. New entry:
{"state","city","org","program":"No day-out program yet","status":"No program yet","animals":"Dogs and cats","offers":"","url":"<official site>","notes":"","checked":"November 2026","phone":"","email_program":"","email_main":"","source_list":"shelter website","events":[]}
then check it as in Pass A.

## Saving
Save after about every 25 entries checked and at the end of each state: `python3 build.py`, check for warnings, commit "Sweep <STATE> (round 5, part N): +S shelters, +P programs, +E events" (data file plus dist/ and dist_adopt/), `git pull --rebase origin main` (on dist/ or dist_adopt/ conflicts take either side, rebuild and recommit; on a data file conflict keep both sides' changes), push. Count numbers exactly; never round.

End with exact counts per state: entries checked, shelters added and removed, programs added, events added, phones filled, and anything left unchecked.
