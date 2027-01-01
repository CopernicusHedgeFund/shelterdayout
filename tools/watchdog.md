# Sweep watchdog (instructions for one cloud run)

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

Your job: find problems with the ShelterDayOut sweeps and the sites, and **fix them yourself in this run**. Ward doesn't want to approve anything or be emailed unless he truly has to act.

**First:** call ToolSearch with query "select:WebFetch,WebSearch" to load the web tools. Then call ToolSearch with query "list_triggers" to load the tool that lists scheduled tasks (read-only use).

**If `git clone` says the folder already exists:** the cloud machine may come with an OLD copy of this repo already checked out (from before main was rewritten; it has no tools/sweep_round7.md or tools/worklist.py). Do not stop. Run `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main` and carry on. Never push that old copy.

**Rules:**
- Stay in the foreground and do every step yourself: no subagents (the only exception: the foreground "web-fetch" page-reader agent, used just to read web pages when WebFetch is missing) and no background commands.
- Never create, change, pause, fire or delete scheduled tasks.
- Don't email Ward unless he must act on something only he can do (for example, a password or a host setting). Write to mckinley@copernicushedgefund.com and sign it "ShelterDayOut watchdog", since this is an automatic notice.
- Data rules are in tools/sweep_round5.md. They apply to anything you add.
- Never round numbers.

## 1. Check the sweep runs
1. `git log --since="3 hours ago" --pretty='%ad %s' --date=iso`. That shows what each run saved.
2. List the scheduled tasks whose names start with "ShelterDayOut". Take every one that last ran between 25 minutes and 3 hours ago (sweeps, monthly checks M01–M25, quarterly sweeps, vet sweeps).
3. A run **failed** if any of these is true:
   - it has no commits that mention its scope (its state codes and round)
   - it lasted under 5 minutes
   - its commits say it couldn't read sites
4. For each failed run:
   - **Find the cause.** Known causes so far:
     - WebFetch was deferred and wasn't loaded. Fix: the "load the web tools" step at the top of the instructions.
     - The wording made the run think tools needed approval.
     - Push conflicts in dist/.
     - The run thought it needed subagents.
     - WebFetch does not exist at all in these cloud scheduled runs (ToolSearch "select:WebFetch,WebSearch" returns only WebSearch; the harness offers a foreground "web-fetch" reader agent instead). The instructions say to stop if WebFetch can't load, and the task prompts forbid the Agent tool, so runs end in about 1 minute. Only Ward can decide to allow the web-fetch reader in the task prompts. Seen 2026-11-28.
     - The cloud machine came with an old, unrelated copy of the repo already in ./shelterdayout, so `git clone` failed and the run found no instructions (runs end in about 1 minute). Fix: the "folder already exists" step in the instruction files; the scheduled task prompts themselves also need that step, which only Ward can change.
     - The instruction files under tools/ still said "no Agent/Task tool" and "if WebFetch can't load, stop", contradicting the R9 task prompts that allow the web-fetch reader; R9-02 TX A-K and R9-04 IL ended after about 7 minutes with no commits. Fixed 2026-11-28 16:30Z: every instruction file now allows the foreground web-fetch reader when WebFetch is missing.
     - The web-fetch reader refuses URLs that only appear in repo files (PROVENANCE_REQUIRED, unanswered permission prompt in unattended runs). URLs that came from a WebSearch result or an earlier reader report work. Fix: search first, then read (added to every instruction file 2026-11-28). Seen 2026-11-28 16:40Z.
     - Texas city-government sites (CivicPlus "/NNN/Page" pages such as alvin-tx.gov, brownsvilletx.gov, cityofcarrollton.com sub-pages) mostly fail at the site through the reader (client_error), and pets.georgetown.org gives ROBOTS_UNREACHABLE, even when they came from search results. Not a run failure; skip those entries and leave checked_on unset. Seen 2026-11-28 20:45Z.
     - Plain WebSearch rarely returns a shelter's own pages, so the reader can't open them and entries get skipped. Fix: WebSearch with allowed_domains set to the shelter's domain (added to sweep_round7.md 2026-11-28 17:50Z).
     - The run hit the account usage limit (list_triggers shows last_run FAILED with failure_reason USAGE_LIMIT_REACHED). R9-19 OK AR ended after about 6 minutes at 01:46Z on 2026-11-29 with only OK parts 1-2 committed. Nothing to fix in the files; do the scope yourself, and expect that your own run can hit the same limit, so commit and push often.
     - Builds depended on the build machine's time zone: UTC containers hid events dated the current US day (the 02:25Z WI commit showed 662 events, an Eastern container 720). Fixed 2026-11-29 02:35Z: build.py now pins "today" to America/New_York. A "past event" means dated before today in US Eastern time.
     - Sites that redirect https to http (e.g. streetcatstulsa.org, a 302 loop) can't be read by the reader, which always upgrades to https. Not a run failure; skip the entry and leave checked_on unset. Seen 2026-11-29 05:45Z.
     - Monthly check runs ended right after their first batch push (M03 NY 15/172 in 5 minutes, M04 OH 20/177 in 7 minutes, M05 GA 12/149 in 11 minutes, all on 2026-12-01; list_triggers still said SUCCEEDED). Likely read "until the scope is saved and pushed" as done after one push. Fixed 2026-12-01 08:55Z: monthly_check.md now says a batch push is not the end and to re-count the worklist before finishing. Also count a run as failed when it checked under half its scope (compare checked_on = today against the state file).
     - The two biggest monthly scopes run out of session after about an hour: M23 TX (326 listings) checked 143 in 57 min and M24 CA (291) checked 112 in 64 min on 2026-12-01, with steady commits and smaller batches at the end (CA part 8: 1 listing), so they ran out of room, not out of instructions. The files can't fix this fully (splitting a task into two scopes is a scheduled-task change, which only Ward can make); monthly_check.md now tells big-scope runs to save room (several URLs per reader call, short reports) and to take program listings first. Leftovers sort first next month. Don't redo every leftover in the watchdog: TX leftovers are almost all "No program yet" entries whose own sites rarely appear in search. Do program listings first.
     - A run can stop mid-scope waiting on a permission prompt nobody answers (list_triggers shows last_run PENDING with status_bucket BLOCKED long after it fired). M24 CA fired 2027-01-01 12:50Z, committed parts 1-3 (65/290) by 13:17Z, then sat BLOCKED. The prompt's text isn't visible from here; the likely trigger is a reader fetch of a URL not from a WebSearch result. Count it as failed. Do its program listings yourself. If the owner later answers in that session, it carries on, so pull before every push.
   - **If you can see the cause, fix it** in the instruction files under tools/ (or in build code) and push. Future runs read those files when they start, so the fix spreads on its own.
   - **Do the failed scope yourself.** Use `python3 tools/worklist.py <STATES>` and follow tools/sweep_round7.md with "round 9" commits. Work oldest-checked first. Commit and push every 10 entries. Keep going until your time is close to running out.
   - If several runs failed, take them in order, starting with the largest number of entries that have no checked_on yet.

## 2. Check that the data and build are healthy
1. `git pull`. Look for leftover merge-conflict markers (`<<<<<<<`) and for JSON in data/ that won't load. Fix any you find.
2. Run `python3 build.py && python3 build_adopt.py && python3 tools/site_check.py`. Fix every broken link, duplicate title and script error. Commit and push.
3. Check for duplicate entries: the same name and city twice in one state. Merge them, keeping the most complete one.
4. Check for past events still listed (dated before today) and remove them.

## 3. Check the live sites (no page fetches)
Don't fetch our own pages: it triggers an approval prompt that nobody can answer. Instead, confirm the deploy is current from git: the host pulls main every hour at :37, so a site is current when the newest commit on main is at least 1 hour old or the build passes. If WebSearch happens to return one of our pages in results, you may open that one, but don't go looking for it.

## 4. Log
Append one line to data/watchdog_log.json:
`{"at": "<UTC time>", "runs_checked": n, "failed": [...], "causes_fixed": [...], "entries_done_by_watchdog": n, "site_ok": true/false}`

Commit and push. End with exact counts.

## Note (2026-11-28 23:25Z): live homepage is fine
The "old homepage (3,291 shelters / 269 events)" seen at 19:45Z came from a stale cached or search copy, not the live site. A direct fetch of https://shelteradoption.com/ at 23:25Z showed the current build: 4,101 shelters and 685 events. Don't email Ward about it. Count the site as stale only if a direct fetch of the live page shows old numbers.

## Note (2026-11-28 23:45Z): live /events/ may be stuck at 651
Two direct reader fetches of https://shelteradoption.com/events/ at 23:40Z showed "651 Upcoming Dates", the same as at 19:35Z, while the live homepage showed 685 events (the 22:09Z build) and every build since 20:56Z has had 672-703 on /events/. Next run: fetch /events/ again (after the :37 pull). If it still says 651 while the homepage has moved on, the host is serving an old /events/ page (likely a cached or leftover copy there) — email Ward once, since that needs host access. If /events/ now matches a recent build, it was a fetch-tool cached copy; note it and move on.

## Outreach check (added Nov 29, 2026)
Automatic outreach runs on the server: each hourly relay pull calls forms/_outreach.php, which on weekdays 7am-3pm Mountain
emails up to 40 shelters a day (badge invite, each address once) and up to 8 local press pitches a day (queued weekly in
data/outreach/press_queue.json by the "weekly local press pitches" task). Check `git show origin/traffic-data:data/traffic_live.json`:
its "outreach" block (shelters_emailed, press_pitches_sent, by_day) should grow on weekdays. If it hasn't grown for 2 weekdays,
find the cause in src/forms/_outreach.php or src/api/inbox.php, fix it and push. Never send outreach email yourself.
