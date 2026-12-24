# Rescue site upkeep (approved by Ward Dec 7 2026: "yes ok do it")

Ward's decision: a small free check every month, the heavy refresh once a quarter, to save work and usage. Nothing here may change
the site's structure (page types, menus, layout are frozen at launch). Only facts on existing pages change, and single rescue
listings are added or removed. Set these up AT LAUNCH, after the sweep lanes are switched off.

## Never many new pages at once (Ward, Dec 7 2026: "i never want to be adding bunch of pages at once")
After launch a rescue new to the site gets its own page only through the weekly limit built into `rescue_site.py`
(`NEW_PER_WEEK = 25`, tracked in `data/rescues/rescue_live.json`). Rescues over the limit wait in the named list and get their
page in a later week, so a quarterly refresh that finds hundreds of new groups still reaches the site 25 pages a week. Never
raise the limit, delete `rescue_live.json`, or add a new page type without Ward saying so. A weekly rebuild (GitHub Actions, no
model, free) lets the next 25 in; set it up at launch.

## Monthly (close to no credits)
1. Site health, by GitHub Actions on the 1st (no model): open each rescue's own website once (robots.txt respected). Keep a
   count of consecutive failures per rescue on the `rescue-health` branch.
2. One cloud task on the 3rd (a lesser model is fine; no approvals; no email unless Ward must act):
   - a rescue whose site failed two months running gets `"site_down": "<date>"` and drops from a full page to the named list;
     a rescue whose site is back loses the flag;
   - run the website-guess job (`rescue_prefetch.yml`, guess=true) for groups still without a website, and write full records
     for confirmed hits;
   - add ONE guide to `rescue_guides.py` (600+ words, plain and practical, no invented numbers, no new page type);
     **Guide topic for the January 2027 run (Ward, Dec 18 2026: "what about veteran dog programs to add?"):** adopting or
     getting a dog as a military veteran. Cover the three kinds of help and keep them apart: (1) companion-pet adoption
     help for veterans (Pets for Patriots and shelters' or rescues' own veteran fee waivers), (2) service dogs trained for
     veterans, many of them from shelters (K9s For Warriors, Working Dogs for Vets), (3) ways veterans volunteer with
     shelter dogs. Take every fact (who qualifies, what it costs, how to apply) from each organization's OWN website on
     the day you write, link to those pages, say plainly that a companion pet is not a service dog, and invent nothing.
     Never use bestfriends.org, Petfinder or Adopt a Pet as a source. After January, go back to choosing the topic yourself.
   - `python3 rescue_site.py`, run the audit (0 duplicate titles, 0 broken links, every description 70 to 160 characters), push.

## Quarterly (the only part that uses real credits)
Months 3, 6, 9, 12.
1. Day 8, GitHub Actions: refresh the IRS list (`irs_rescues.yml`) and re-read every rescue's website (`rescue_prefetch.yml`,
   all states). New IRS groups become `todo` rows; rescues whose pages were re-read are marked for refresh.
2. Days 10 to 14: four refresh lanes on a lesser model, every two hours, write updated records from the re-read pages and
   search for the new groups, under the same rules as `tools/rescue_registry.md` (one real search per group, a record of the
   searches, website named elsewhere counts). They are scheduled only for that window, so they cost nothing the rest of the
   quarter and nothing has to be switched on or off.
3. Day 15: rebuild, audit, push.

## At launch
- Switch off the 20 sweep lanes (Ward agreed: "switch them off again").
- Create the monthly task and the quarterly tasks above; tell Ward which approval setting each got.

## How it is set up (Dec 9, 2026, launch day)
- Weekly, free: `.github/workflows/rescue_weekly.yml` (Tuesdays) rebuilds, audits and publishes; it lets the next 25 waiting rescues in.
- Monthly, free: `.github/workflows/rescue_health.yml` on the 1st writes `health.json` on the `rescue-health` branch
  (`git fetch origin rescue-health && git show FETCH_HEAD:health.json`). `fails` is the count of consecutive months a site failed;
  blocks, bot checks and timeouts are never counted as failures.
- Monthly cloud task "Rescue site monthly upkeep" on the 3rd: does the Monthly list above, using health.json for step 1 of its part.
  The website-guess job is started with
  `gh api -X POST repos/CopernicusHedgeFund/shelterdayout/actions/workflows/rescue_prefetch.yml/dispatches -f ref=main -f "inputs[states]=<ST ST ...>" -f "inputs[guess]=true"`
  (up to 10 states per call; records are written from its results by `tools/rescue_registry.md`, section "FINISH THE PRE-READ BACKLOG").
  Guides go in `rescue_guides.py` only. Messages from rescues are handled by the inbox task under `tools/rescue_inbox.md`.
- Quarterly cloud task "Rescue quarterly prep" on the 8th of March, June, September and December: starts `irs_rescues.yml` and
  `rescue_prefetch.yml` (all states, 10 per call, `inputs[retry]=false`) and does nothing else.
- Quarterly cloud task "Rescue quarterly refresh", every two hours on the 10th to 15th of those months: writes updated records from
  the re-read pages and searches the new IRS groups under `tools/rescue_registry.md`; on the 15th it rebuilds, audits and pushes.
  One lane to start with: if it cannot finish in the window, tell Ward how much is left instead of adding lanes yourself.
- None of these may raise `NEW_PER_WEEK`, delete `rescue_live.json`, add a page type, or email Ward unless he must act.

## "You're listed" emails to rescues (started Dec 15, 2026, Ward: "the slow \"you're listed\" email to rescues")
Why: Google demoted the site on Dec 14 (tools/google_watch.md). This is the one source of visitors and links that does
not run through a search engine.
- List: `data/outreach/rescue_list.json`, written by rescue_site.py on every build: live rescue pages whose rescue
  publishes a contact email on its own website (2,685 on day one), fullest pages first. build.py turns it into
  `forms/_outreach_rescue_list.php`.
- Sender: `forms/_outreach.php` (same hourly tick as the shelter emails): at most 30 rescues a weekday, 4 per tick,
  7am to 3pm Mountain; never twice within a year; never to an address a shelter email reached this year; never to a
  rescue whose website already sends us visitors; opt-outs and bounces are never emailed.
- The email: "<org> is listed free on PetRescueNearMe", their page, "reply with fixes or to be removed", one small ask
  to link to the page (link code is in the email; the site has no badge page because its pages are frozen). Signed
  Philip "Ward" McKinley III, Founder, PetRescueNearMe. From hello@petrescuenearme.com (see below).
- Replies land in the shared inbox and are marked as rescue-site items (tools/rescue_inbox.md). A removal request must
  be honored: take the page out of the live list and the data.
- Counts: outreach `rescues_emailed` and by_day `rescues` in the traffic snapshot.

## The rescue site's own email address (Dec 15, 2026, Ward: "dosn recue site needd it own email?")
- hello@petrescuenearme.com is a cPanel forwarder piped to the same inbox program as the two shelter addresses
  (public_html/shelterdayout.com/forms/_inbox_mail.php). Mail to it is queued as a PetRescueNearMe item and answered
  from that address in that site's name.
- DNS added at GoDaddy for petrescuenearme.com: MX @ -> mail.petrescuenearme.com (priority 0) and
  TXT @ "v=spf1 a mx ptr include:secureserver.net ~all" (the same pair shelteradoption.com has). The domain's DMARC is
  p=quarantine, so mail from this address needs that SPF record to be delivered.
- forms/_email.php and forms/_outreach.php send rescue mail from hello@petrescuenearme.com.
- NOT changed: the rescue site's pages still show hello@shelterdayout.com as the contact address, because the pages
  are frozen. Both addresses reach the same inbox.

## Dec 16 2026: outreach emails were bouncing (all sites), found and fixed

- From Nov 30 to Dec 16 8:27am the outreach sender line was `Ward McKinley, ShelterDayOut <address>` with no quotes round the
  name. Mail servers read the comma as two senders and refused the message. Bounces nearly matched sends every day (Dec 2: 51
  bounces for 40 sends; Dec 16 first three batches: 33 sent, bounces within minutes). The first batch with the name in quotes
  (8:39am Dec 16, 11 emails) had 0 bounces in the next 12 minutes.
- Each refusal had been filed as a bounce and the address put on the do-not-email list. `outreach_repair_dec16()` in
  forms/_outreach.php runs once: it takes those addresses off the list (people who asked to stop stay on it) and forgets the
  sends, so shelters, rescues and press pitches go out again at the normal daily limits. Its counts show in the traffic
  snapshot under outreach.repair_dec16. Backups: optouts.bak_dec16.txt, outreach_state.bak_dec16.json in the private folder.
- Health rule from now on: "emailed" counts mean nothing without the bounce count. The relay log line "mail in last 24h" shows
  bounces and `bounce_why` (the servers' refusal lines). If a day's bounces are more than a fifth of its sends, stop and find
  out why before the next batch. Any sender name with a comma must be in quotes.

## Dec 16 2026: private inbox log (all three sites)

Ward asked to be able to read what people write to the hello@ addresses and what is answered ("yes! and find out what the
email said"). The server (forms/_inbox.php, INBOX_LOG_NOTE) now adds a note to every queued item telling the inbox task to
add an entry to the private Claude Doc "Site inbox log" (https://claude.ai/artifact/TfQjRC73cLpe6dLrWA1EeK): organization,
gist, what was answered; never a person's name, personal phone or home address. `inbox_backfill_log()` ran once to put the
already-answered messages of the last 30 days in front of the task as one read-only item. The server also keeps the text of
each reply with the finished item for 30 days. The inbox task's own instructions were not changed (its task id was not
found in the first 90 scheduled tasks listed); if entries stop appearing, that task's prompt needs the same line.
