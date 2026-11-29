# Round 7: overnight events + programs sweep (instructions for one cloud run)

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**First step, before anything else: load the web tools.** WebFetch and WebSearch are often deferred in cloud runs, so they may not show in your tool list at the start. Call ToolSearch with query "select:WebFetch,WebSearch" to load them, then use WebFetch to read each shelter's own pages. This is the approved way to read sites. Do not use curl or the shell for websites (the network allowlist blocks them), and do not stop because the shell is blocked. If ToolSearch cannot load WebFetch (normal in cloud scheduled runs: it returns only WebSearch), read each page with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", run in the foreground, one or a few URLs per call, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. Never stop just because WebFetch is missing. **The reader can only open URLs that already appeared in this conversation from a WebSearch result or an earlier reader report.** A URL you only saw in a repo file (data/sweep/*.json, these instructions) fails with PROVENANCE_REQUIRED ("permission request ... not answered in time"), because nobody is there to approve it. **Fastest way: WebSearch with allowed_domains set to the shelter's own domain** (e.g. query "Anderson Humane events adoption", allowed_domains ["ahconnects.org"]); that returns the site's own events, volunteer and program pages, which the reader can then open. Plain searches mostly return directories and news. So for each entry: first WebSearch its name + city + state (e.g. "Austin Animal Services doggie day out Austin TX"), then give the reader URLs from those results; for further pages, WebSearch again (e.g. name + "events" or "contact") so the page itself appears in results; links the reader listed in an earlier report work only sometimes (on a host already seen in search results), and links it finds inside one call are never followed. If an entry's site never shows up in search results, skip it and leave its checked_on unchanged.

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

**Tools:** WebSearch and WebFetch are approved for this run: use them freely, directly, as often as the job needs. Nobody needs to approve anything.

**Stay in the foreground until the job is finished.** Do every step yourself in this one session. No Agent/Task tool, no subagents (the only exception: the foreground "web-fetch" page-reader agent, used just to read web pages when WebFetch is missing), no background commands. Do not end your reply until your scope is saved and pushed. Commit and push after every 10 shelters changed or added, so progress is never lost.

Follow every rule, data permission and save step in tools/sweep_round5.md (facts only from shelters' own sites and government pages, robots.txt, no headless browsers, no directories as sources), with these changes. Commit messages say "round 7".

Round 6 already searched counties for missing shelters. Round 7 goes shelter by shelter for what changes most: events and programs.

## Pass E: every listed shelter's own site (main work)
For each entry in data/sweep/<STATE>.json in your scope that has a website ("url"), in order:
1. Open its events / calendar / news / "adopt" specials page (find it from the home page menu). Add every upcoming adoption event or fee special dated Nov 28, 2026 to Mar 31, 2027 that is not already in its "events" list (holiday adoption events, Black Friday / Giving Tuesday specials, Empty the Shelters / Holiday Hope, Santa paws days, mobile adoptions at stores, New Year specials, winter fee waivers). Same event format as round 5.
2. **Hunt hard for day-out and cat programs on every visit** (Ward's top priority). Shelters name them many different ways, often buried in volunteer, foster, "get involved", "ways to help", FAQ or news pages, PDFs and sign-up forms. Open the volunteer, foster, programs and "get involved" pages (and their sub-pages) and search the text for ANY of these:
   - Dogs: day out, dog day out, doggy day out, dog's day out, day trip, field trip, foster field trip, adventure, dogventure, pupventure, outing, excursion, day pass, dog date, doggie date, "borrow a", "rent a", "take a dog", "check out a dog", walk-and-go, hike, hiking buddy, trail buddy, running buddy, jogging, "shelter skip day", "break from the shelter", "kennel break", staycation, daycation, sleepover, slumber party, overnight, weekend foster, weekend getaway, holiday foster, foster for a day, short-term foster, fospice is NOT one, "pup cup", "Pup Crawl", "pawty", "Tails around town", "out and about", "snout and about", "barks and rec", "furlough", "respite foster".
   - Cats: cat lounge, cat café / cafe, cat room, catio, kitty lounge, cat visiting hours, "cuddle", "lap cat", "reading to cats", "book buddies", "cat socializer" open to the public, kitten cuddling, kitten shower, "Purr", cat sleepover, cat foster for a weekend, "Kitty Day Out", "cat hangout", yoga with cats.
   - Also: dog yoga with shelter dogs, "puppy yoga", walk-in dog walking open to the public (not only trained volunteers), community dog walking days, "Dogs Day Out" events.
   If the program is open to the public (anyone can sign up, maybe after a short orientation), set status "Open to public"; if only for trained volunteers, "Volunteers only". Fill program (its own name), offers (Day trip / Sleepover / Cat lounge etc.), and url (the program's own page). If the entry says "No day-out program yet" but you find one, this is the most valuable change you can make.
3. Remove events that are already past.
Skip entries with no website. Don't re-check things unrelated to events and programs.

## Record the direct pages on EVERY visit (makes monthly checks fast)
For every shelter you visit, add or update these fields in its entry (leave a field out if the site has no such page):
- "events_url": the page that lists its events / adoption specials
- "programs_url": the page with its day-out, foster or volunteer programs (the program's own page if it has one)
- "contact_url": its contact page
- "checked_on": today's date as YYYY-MM-DD
Also fill or fix "phone" (main public line, "(555) 555-5555") and "email_main" (public general email) if the site shows them.

## Pass F2: program search by name (after Pass E)
WebSearch the scope with several of the words above plus the state name (e.g. "field trip" shelter dog <state>, "cat lounge" humane society <state>, "sleepover" shelter dog <state>, "dog date" shelter <state>, "kennel break" <state>, "cat cafe" adoptable cats <state>). Confirm each hit on the shelter's own site and update or add it.

## Pass F: rescues with adoption centers (only after Pass E)
Search the scope for "rescue adoption center" <state>, "cat adoption center" <state>, "pet adoption center" <state>. Add real nonprofit rescues that have a public, physical adoption center with regular hours (confirmed on their own site). No foster-only rescues, no breeders, no pet stores.

End with exact counts per state: shelters visited, events added, events removed (past), programs added, rescues added, anything left unchecked.
