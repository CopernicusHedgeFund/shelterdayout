**First step, before anything else: load the web tools.** WebFetch and WebSearch are often deferred in cloud runs, so they may not show in your tool list at the start. Call ToolSearch with query "select:WebFetch,WebSearch" to load them, then use WebFetch to read each shelter's own pages. This is the approved way to read sites. Do not use curl or the shell for websites (the network allowlist blocks them), and do not stop because the shell is blocked. If ToolSearch cannot load WebFetch (normal in cloud scheduled runs: it returns only WebSearch), read each page with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", run in the foreground, one or a few URLs per call, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. Never stop just because WebFetch is missing. **The reader can only open URLs that already appeared in this conversation from a WebSearch result or an earlier reader report.** A URL you only saw in a repo file (data/sweep/*.json, these instructions) fails with PROVENANCE_REQUIRED ("permission request ... not answered in time"), because nobody is there to approve it. So for each entry: first WebSearch its name + city + state (e.g. "Austin Animal Services doggie day out Austin TX"), then give the reader URLs from those results; for further pages, WebSearch again (e.g. name + "events" or "contact") so the page itself appears in results; links the reader listed in an earlier report work only sometimes (on a host already seen in search results), and links it finds inside one call are never followed. If an entry's site never shows up in search results, skip it and leave its checked_on unchanged.

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

# Round 6: discovery sweep (instructions for one cloud run)


**Tools:** WebSearch and WebFetch are approved for this run: use them freely, directly, as often as the job needs. Nobody needs to approve anything.

**Stay in the foreground until the job is finished.** Do every step yourself in this one session. Never start background work: no Agent/Task tool, no subagents (the only exception: the foreground "web-fetch" page-reader agent, used just to read web pages when WebFetch is missing), no `run_in_background` commands, no Monitor, no sleeping until later. Do not end your reply (and so the session) until your whole scope is checked, saved and pushed. If you end early, everything still running is killed and nothing is saved. If the scope is too big, save and push every ~25 entries and keep going.

Round 5 already opened every listed shelter's site (each has "checked": "November 2026"). Round 6 hunts for what is
still MISSING: shelters we don't list, day-out programs we marked "No day-out program yet", and upcoming adoption events.
Follow every rule, data permission and save step in tools/sweep_round5.md, with these changes:

- Commit messages say "round 6" instead of "round 5".
- Order of work: Pass B first (new shelters), then Pass C (programs), then Pass D (events). Skip round 5's full Pass A,
  except: for every NEW shelter you add, check it fully as in Pass A.
- Your trigger message names your SCOPE (states, sometimes a city letter range). For a city range, add or edit only
  entries whose "city" starts with a letter in that range.

## Pass B (deeper than round 5): find shelters still missing
1. Build the list of every county in your scope (use the state's government county list) and every city over 5,000 people.
   Mark which already have an entry (match on city and county seat).
2. For each county or city with no entry, search: "<county> County animal shelter", "<county> County animal control
   adoption", "<county> County humane society", "<city> animal shelter", "<city> SPCA", "<city> animal services".
3. Also search the scope for: "dog warden" (OH, PA, NC, WV, KY), "pound" with the county name, the state agriculture
   department's licensed-shelter or animal-facility list, and "adoption center" + the state name.
4. Add every real shelter with a physical adoption facility for dogs and/or cats (county/city shelters, animal control
   that adopts out, humane societies, SPCAs, nonprofit shelters with an adoption center). Confirm on its own site or a
   government page. No duplicates by name+city (also check spelling variants and "Humane Society of X" vs "X Humane Society").

## Pass C: day-out programs we may have missed
1. Search the scope for program words: "doggy day out", "dog day out", "field trip" dog shelter, "day trip" shelter dog,
   "sleepover" shelter dog, "weekend foster", "foster for a day", "staycation" shelter dog, "hiking buddy" shelter,
   "borrow a dog" shelter, "dog for a day", "cat lounge" shelter, each with the state name.
2. For every hit on a shelter's OWN site: if the shelter is listed, update its program fields (Pass A step 1 in
   round 5); if not listed, add it (Pass B) with the program.
3. For listed shelters still marked "No day-out program yet" that have a website with a volunteer, foster or programs
   page, open that page once more and look for any of the program words above.

## Pass D: adoption events
1. For every listed shelter in scope whose site has an events, calendar or news page, open it and add upcoming events
   through March 31, 2027 (round 5 Pass A step 2 rules): holiday adoption events, Black Friday / Clear the Shelters style
   fee-waived specials, Santa paws photo + adoption days, New Year specials, mobile adoption stops at stores.
2. Search the scope for "adoption event" December 2026 <state>, "fee waived adoption" <state>, "holiday adoption event"
   <state>, and add any event that the shelter itself lists on its own site.

## Record direct pages
For every shelter you visit or add, also save "events_url", "programs_url", "contact_url" (when the site has them) and "checked_on" (YYYY-MM-DD), so monthly checks can go straight to those pages.

## Saving
Same as round 5 (save about every 25 entries and at the end of each state; pull --rebase before push; on dist/ or
dist_adopt/ conflicts take either side, rebuild, recommit). Count exactly; never round.

End with exact counts per state: counties/cities searched, shelters added and removed, programs added, events added,
and anything left unchecked.
