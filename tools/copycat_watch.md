**First step, before anything else: load the web tools.** WebFetch and WebSearch are often deferred in cloud runs, so they may not show in your tool list at the start. Call ToolSearch with query "select:WebFetch,WebSearch" to load them, then use WebFetch to read each shelter's own pages. This is the approved way to read sites. Do not use curl or the shell for websites (the network allowlist blocks them), and do not stop because the shell is blocked. If ToolSearch cannot load WebFetch (normal in cloud scheduled runs: it returns only WebSearch), read each page with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", run in the foreground, one or a few URLs per call, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. Never stop just because WebFetch is missing. **The reader can only open URLs that already appeared in this conversation from a WebSearch result or an earlier reader report.** A URL you only saw in a repo file (data/sweep/*.json, these instructions) fails with PROVENANCE_REQUIRED ("permission request ... not answered in time"), because nobody is there to approve it. So for each entry: first WebSearch its name + city + state (e.g. "Austin Animal Services doggie day out Austin TX"), then give the reader URLs from those results; for further pages, WebSearch again (e.g. name + "events" or "contact") so the page itself appears in results; links the reader listed in an earlier report work only sometimes (on a host already seen in search results), and links it finds inside one call are never followed. If an entry's site never shows up in search results, skip it and leave its checked_on unchanged.

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

# Daily copycat watch (ShelterDayOut + ShelterAdoption)

Runs once a day as a cloud scheduled task. Goal: find sites that copied our pages or data.

1. Clone https://github.com/CopernicusHedgeFund/shelterdayout (main).
2. Pick 12 distinctive sentences at random from our own content: 6 from dist/listings/*/index.html
   (program descriptions, "offers" text) and 6 from dist_adopt (guides, shelter pages, event write-ups).
   Prefer long, specific sentences that only we would have written.
   Once petrescuenearme.com is live (dist_rescue; see tools/rescue_launch.md), also pick 4 sentences from its rescue pages
   and guides, and treat petrescuenearme.com as one of our own sites in step 4. Its pages carry the same marks (site code PRN).
3. WebSearch each sentence in quotes (standard mode). Also search 3 of our page titles and
   "ShelterDayOut" / "ShelterAdoption" brand names to spot clones using our names.
4. Ignore: shelterdayout.com, shelteradoption.com, charitygood.org, search engines, the shelter's own
   site quoting its own program, and normal news or blog posts that quote a line and link to us.
5. For a suspected copy, WebFetch the page. Save its text to a temp file and run
   `python3 -I tools/find_tracer.py <file>`. Any mark found names the exact page or record copied.
   Note how much matches (one quoted line vs. many listings).
6. Log every run in data/copycat_log.json (append: date, sentences checked, suspects with URL,
   evidence, tracer ids). Commit with message "Copycat watch YYYY-MM-DD". On a merge conflict in
   dist/ take theirs (`git checkout --theirs dist dist_adopt`), do not rebuild.
7. Email Ward (mckinley@copernicushedgefund.com) ONLY when a site has copied many listings, a guide,
   or our data in bulk (confirmed tracer marks or 5+ matching passages). Subject
   "Copycat found: <domain>"; include URLs, what was copied, tracer ids and the whois/host if public.
   This is an automatic notice: sign it "ShelterDayOut copycat watch". No email when nothing is found.
8. Respect robots.txt and the sites' terms when fetching; no headless browsers, no logins.
   Do not schedule any follow-up tasks.
