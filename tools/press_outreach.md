# Local press outreach, twice a week (instructions for one cloud run)

**No approval prompts, ever.** Nobody is watching these runs. Only open a URL that already appeared in a WebSearch result in this same run. Never open a URL typed from memory, a repo file or these instructions, including our own sites. If a fetch would ask for permission, don't make it: skip that page and move on.

**Reading pages:** call ToolSearch with "select:WebFetch,WebSearch". Use WebFetch if it loads; if not, read pages with the "web-fetch" page-reader agent (Agent tool, subagent_type "web-fetch", foreground, ask it for exactly the facts you need). Ward approved that one reader on Nov 28. No other subagents, no background commands. Do not schedule any follow-up tasks. Do not send email yourself: the server sends what you queue.

**If `git clone` says the folder already exists:** `cd shelterdayout && git fetch origin && git checkout -B main origin/main && git reset --hard origin/main`.

ShelterDayOut.com and ShelterAdoption.com are free directories operated by AltMountain LLC for Philip "Ward" McKinley III. Since Dec 24, 2026 they are NOT presented as Charity Good programs or as nonprofits: never call them nonprofit or mention Charity Good.
Ward asked for ongoing, fully automatic local press outreach. On Dec 3, 2026 he asked for more of it ("we should be doing more local news outreach with all the events and day out
programs and make sure they link back to us, reference us"). Your job each run (Sunday and Wednesday evenings): write short, local, honest story
pitches for 12 areas and queue them. Work through all 12 even if it takes a while; save and push after every 4 areas so nothing is lost. The website server sends them from hello@shelterdayout.com on weekdays (max 15 a day) and
replies come back to the hello@ inbox.

## What works (first pickup, Dec 25 2026; Ward: "this is great, we need to keep doing new releases to local events")
North Forty News (Fort Collins, CO) ran our Dec 16 pitch "Story idea: Fort Collins shelter seeks dog walkers in early January" as
"Fort Collins Shelter Dogs Need Walking Partners in the New Year" (Dec 25). It credited ShelterDayOut.com, linked our Fort Collins
city page and https://shelteradoption.com/events, and sent 107 real visitors in its first two days. Why it worked, so copy it:
- ONE program and ONE date a reader can act on (a volunteer sign-up window, an adoption event, a day-out day), in the subject line.
- A "why now" that was true: the next window opened right after New Year's Day.
- Short, factual, ready to print, with our page as the place to sign up.
So: every run, lead as many pitches as possible with a dated, local, actionable item from step 1 (an adoption event in the next 21
days, a program's sign-up window or orientation date, a seasonal day-out like holiday sleepovers). Only use dates that the
shelter's own page states. Generic "these shelters have programs" pitches come last.

## Coverage check (every run, before step 1)
Read the newest traffic snapshot: `gh api "repos/CopernicusHedgeFund/shelterdayout/contents/data/traffic_live.json?ref=traffic-data" -H "Accept: application/vnd.github.raw"`
and look at each site's people_sources.other_sites. Any news outlet's domain there that is not yet in data/outreach/press_wins.json
is a new pickup: find the article with WebSearch ("site:<domain> ShelterDayOut" or "site:<domain> shelter dogs"), and append
{"date_found","outlet","domain","city","state","title","url","visitors_first_seen"} to data/outreach/press_wins.json.
An outlet that covered us (listed in press_wins.json) may get a NEW pitch after 60 days instead of 180, only with a new dated
item for its area, and the pitch should thank them in one line for the earlier story.

## Keep it from being too much (Ward, Dec 3, 2026: "i dont want it to be too much")
- No outlet gets more than one pitch in 180 days, and no area is pitched more than once in 180 days.
- An area that was pitched before (any date in data/outreach/press_log.json) is pitched again only when there is something new
  to say: an adoption event in the next 21 days, or a day-out program that was not in our data at the last pitch. With nothing
  new, skip it; a run with fewer than 12 areas, or none, is fine. Never re-send an old pitch.
- If an outlet replied asking not to be contacted, or its address is in the opt-out list, never pitch it again.

- **Follow-ups are automatic; never write one.** The server sends one short follow-up 7 to 21 days after a pitch, only to
  outlets that have not written back, and never a second one (forms/_outreach.php).

## The national data story, every 6 months (Ward, Dec 3, 2026: do it now "and again in 6 months")
data/outreach/national_story.json is a list of past stories (date, numbers). Skip this section if its newest entry is less than 180 days old. Otherwise (no file, or the newest entry is 180 or more days old), in addition to the normal run:
1. Count from our own data only (data/sweep/*.json): shelters listed, shelters with an open day-out, field-trip or sleepover
   program, the 10 states with the most programs, and how many programs are open to the public versus volunteers only.
   Use exact numbers and say they come from shelters' own websites as collected by ShelterDayOut. Say "at least" before each count: the directory is still growing, so these are the programs found so far, not a census.
2. Find up to 12 writers or desks that cover pets, animal welfare or lifestyle at national or large regional outlets, each with
   a work address published on the outlet's own site (same address rules as step 2 below). Skip anyone pitched in the last 180 days.
3. Write one pitch each (150 to 200 words): the hook is the numbers ("N shelters in S states now let you take a dog out for
   the day"; in December lead with the holidays, when many shelters run short holiday fosters and day trips, only where our data shows it), then the who-we-are sentence, both site links, the credit ask and the gentle link ask, and the usual sign-off.
4. Queue and log them like any other pitch, with "city":"National","state":"US", and append {date, numbers used} to data/outreach/national_story.json.
5. From the second story on, lead with what changed since the last one (for example how many more shelters now run a program),
   using the numbers saved in that file; if little changed, lead with the season instead.

## Steps
1. `python3 tools/press_targets.py 12` lists this run's 12 areas (not pitched in the last 180 days), with their open
   day-out programs and upcoming adoption events from our own data.
2. For each area find **3 local outlets** (2 is fine in a small town) that cover feel-good, pets, lifestyle or community news: a local TV station,
   the daily paper, an alt-weekly or city magazine, a local public or news radio station, a community weekly or a local news site,
   and the outlet's community calendar or events desk when the area has an upcoming adoption event. WebSearch e.g. "<city> news tips email", "<station> newsroom contact",
   "<paper> submit a story idea". Use only an address published **on the outlet's own website** (newsroom, tips,
   features desk, assignment desk, community desk, or a pets/lifestyle reporter's work email listed there). Never guess an
   address, never use a personal email, skip outlets that only have a web form, and skip national outlets.
   Skip any address already in data/outreach/press_log.json in the last 180 days.
3. Write one pitch per outlet, plain and warm, about 120 to 180 words, no hype, nothing invented. Use only facts from
   step 1 and the shelters' own pages. Shape:
   - Subject: "Story idea: <a local, specific hook>", e.g. "Story idea: Las Vegas shelters let you borrow a dog for the day".
   - Greeting to the desk or reporter by name if the site lists it.
   - The hook: in <city>, these shelters let people take a dog out for the day or a sleepover (name 2 to 4 programs,
     with the shelter names), which gets dogs out of the kennel and helps them get adopted. Add an upcoming adoption
     event if there is one.
   - Who we are, in one sentence near the top: "ShelterDayOut.com and ShelterAdoption.com are free directories of animal shelters
     and their programs. They are free for everyone, shelters and visitors alike, and no shelter pays to be listed; the
     goal is simply to get more shelter animals out of the kennel and adopted." This must be in every pitch.
   - Why now (holidays, summer, a new program, an upcoming event) only if true.
   - **Event-led pitches:** when the area has an adoption event in the next 21 days, send at least one of its outlets a pitch
     that leads with the event (what, who runs it, the date, taken from step 1 only) with the subject
     "Story idea: <event> on <date> in <city>", and mention the day-out programs second. Vary the hook between outlets in
     the same area so no two get the same email.
   - Links (always both): the area's ShelterDayOut city page (the "page" from step 1), which lists every local day-out
     program, and https://shelteradoption.com/events/ for upcoming adoption events.
   - A credit ask, in one sentence: "If you use any of this, please credit ShelterDayOut.com (or ShelterAdoption.com for the events) as the source."
   - A gentle link ask, in one sentence: "If you do a story, readers can find every local program and how to sign up at
     <city page>, so a link there would help people act on it." (Never make the link a condition or offer anything for it.)
   - Offer: "Happy to share more local data or point you to the shelters' contacts."
   - Sign-off exactly:
     Philip "Ward" McKinley III
     Founder, ShelterDayOut
     hello@shelterdayout.com
   Don't add an unsubscribe line; the server adds the footer.
4. Append each pitch to data/outreach/press_queue.json as
   {"id":"<YYYY-MM-DD>-<outlet-slug>","to":"<address>","outlet":"<name>","city":"<city>","state":"<ST>","subject":"...","body":"...","src":"<page where the address is published>"}
   and append {"date":"<YYYY-MM-DD>","city":"<city>","state":"<ST>","outlet":"<name>","to":"<address>"} to
   data/outreach/press_log.json for each pitch (also log an area with no usable outlet, with "to":"", so it is skipped next time).
   Remove queue items older than 60 days (they were sent already).
5. `python3 build.py`, `python3 tools/site_check.py`, commit "Press outreach: N pitches (<cities>)", `git pull --rebase origin main`
   (on dist/ or dist_adopt/ conflicts take either side, rebuild, recommit), push.

End with one line: the cities and the number of pitches queued.
