# Rescue site (petrescuenearme.com) launch checklist

Ward will not launch until the rescue sweep is totally done (Dec 5 2026: "i dont ant to launch until our rescue sweep is totally done").
He owns petrescuenearme.com and petrescuenearme.org. He must add the .com to hosting himself (sign-in), folder `dist_rescue`, not shared.

Before launch
1. Sweep finished: no `todo` rows in any `data/rescues/<ST>_registry.json`; rows saved with `"reread": true` re-read; the 943 sites that never loaded retried once more.
2. `python3 rescue_site.py`; 0 duplicate titles, 0 broken internal links.
3. On the live domain: visit counter (`/api/hit.php`), impact counter (`/api/impact.php`), contact mailbox and correction form working; .org forwards to .com.
4. Submit the sitemap to Google and Bing. Add the site to the traffic report (`src/api/_traffic.php` site list: key `rescue`).

At launch (Ward's decisions, Dec 6 2026)
5. ShelterAdoption ONLY: add a "Looking for a specific breed?" box linking to the rescue site's breed pages (`/breeds/` and the per-breed pages). Ward: "do this only on shelteradoption. shelterday out is frozen its ranking well. once the rescue site is up". Do NOT add it, or any other change, to ShelterDayOut.
6. Reword the two shelter home pages' impact line to cover shelters and rescue groups (ShelterAdoption only unless Ward says otherwise for ShelterDayOut, which is frozen).
7. No menu links between the sites beyond item 5 (Ward wants the sites to stand on their own). No redirects.

After launch
8. Structure frozen. Upkeep as in tools/rescue_upkeep.md (Ward approved Dec 7: free monthly check plus one guide a month; heavy refresh quarterly). Switch off the 20 sweep lanes and create the upkeep tasks.

## Weekly page limit (added Dec 7 2026)
On launch day, after the final rebuild and audit, run `RESCUE_FREEZE=1 python3 rescue_site.py` once and commit
`data/rescues/rescue_live.json`. From then on at most 25 new rescue pages a week go live (see `tools/rescue_upkeep.md`).
Add a weekly rebuild workflow so waiting rescues are let in without anyone running it.

## Contact form and inbox (added Dec 8 2026)
- The contact page has a form (`/api/contact.php`) that mails hello@shelterdayout.com. On launch day send one test message
  through it and confirm it reaches the inbox queue and a reply goes out signed PetRescueNearMe.
- Give the shelter inbox task the rules in `tools/rescue_inbox.md` (Ward asked for the same monitoring and replies as the
  shelter sites). A record with `"removed"` is left off the site entirely (`rescue_site.py` skips it).

## Program spotlight pages (added Dec 8 2026, Ward: "yes")
Three page types built before the freeze: `/adoption-events/` (hub plus a page per state with 5 or more rescues that publish
an events page), `/community-cats/` (trap-neuter-return and barn cat programs, same rule) and `/foster/foster-to-adopt/` (one
national page). A rescue is listed only on its own events page or its own sentence in the record; denials are skipped. Event
dates are never copied, only linked. These count as part of the frozen structure.

## More page types, shop and insurance link (added Dec 8 2026, Ward: "yes")
- `/puppy-rescues/`, `/kitten-rescues/`, `/volunteer/`, `/surrender-a-pet/`: a hub plus a page per state with 5 or more rescues,
  same rule as the program pages (listed only on the rescue's own words; refusals are skipped).
- Four more guides (rehoming, no-kill, heartworm-positive dogs, FIV cats); 12 guides in all.
- `/shop/` built from `shop.py`'s store link (set `AFFILIATE` there when Charity Good joins a program; the disclosure changes by
  itself). Top menu and footer link to petinsurancedatabase.com ("Pet insurance"), as on the shelter sites. This is the one
  cross-site menu link Ward asked for; there are still none to the shelter sites.
- Shop and insurance clicks are kept out of the impact count.

## Search engines (added Dec 8 2026)
Built in: one sitemap with a true last-changed date per page (`dist_rescue/lastmod.json` keeps a fingerprint of each page, so a
date moves only when the page's content does), `urls.txt`, the IndexNow key file, and `BingSiteAuth.xml` (same Bing account as
the shelter sites). Every page is in the sitemap and within two clicks of the home page.
On launch day, once the site answers on its own address:
1. Bing Webmaster Tools: add petrescuenearme.com (the auth file is already in place) and submit `/sitemap.xml`.
2. Google Search Console: add the property. A domain property needs a DNS record at Ward's registrar; a URL-prefix property can
   be verified with a file placed in the site. Either way it is done in Ward's Google account, with his go-ahead. Submit
   `/sitemap.xml` and add `petrescuenearme.com` to `PROPS` in `tools/gsc_daily.py`.
3. Run the IndexNow workflow once with all=1. After that it announces changed pages by itself (it skips this site until
   `data/rescues/rescue_live.json` exists).

## LAUNCHED Dec 9, 2026 (about 6:55am Denver)
- Hosting: GoDaddy plan upgraded by Ward to Maximum (50 sites). Site added, docroot `public_html/petrescuenearme.com`. Publishing is a
  cPanel cron job at :52 every hour (git pull + copy `dist_rescue/.`); `.cpanel.yml` is NOT what publishes these sites.
- Live build: 5,404 pages, 4,186 rescue pages; 0 broken links, 0 duplicate titles or descriptions. Page list frozen (`data/rescues/rescue_live.json`).
- Bing Webmaster: verified by XML file, sitemap submitted. Google Search Console: domain property verified by a TXT record in GoDaddy DNS
  (do not delete it), sitemap submitted, property added to `tools/gsc_daily.py`. IndexNow run with all=1.
- Rescue research tasks 2 to 16 and 19 to 22 switched off. Lane 1 (trig_01EvdbpyzV35YJATsZwKJLye) could not be switched off from the launch session; it has no work left.
- STILL TO DO: contact form test + reply; forward petrescuenearme.org; add `rescue` to the traffic reports; inbox task rules (tools/rescue_inbox.md);
  weekly rebuild workflow; monthly and quarterly upkeep tasks; breed box and impact-line wording on ShelterAdoption only; copycat watch.
- Dec 9 later: petrescuenearme.org forwards (301, https) to the .com. Full terms and privacy written (Ward: as thorough as the shelter sites).
  Rescue site added to `src/api/_traffic.php` and `tools/report_email.py` (the 1st/15th report email picks it up by itself).
  Weekly rebuild, monthly health check, monthly upkeep task (trig_01SmAgzipyA9pWFRihqUwbHo), quarterly prep (trig_01Ni5hSQM6SznVVAMFopCGKU)
  and quarterly refresh (trig_01CykcuV1JF5bD37Cow4pTjZ, does nothing before March 2027) are set up. ShelterAdoption home has the breed box
  and the reworded impact line. Contact form test sent 8:38am (form answered sent=1); reply not yet seen.
- The task named "ShelterAdoption rescue registry sweep" (trig_01EvdbpyzV35YJATsZwKJLye) is the old lane 1 and is still on.
- STILL OPEN: the inbox task's stored instructions do not mention tools/rescue_inbox.md yet (the task was not found in the first 55
  scheduled tasks listed; it is older than Nov 28). Copycat watch does not cover the rescue site yet.

## Dec 10, 2026: outing request stuck 7 hours (fixed)
- An outing request to Oahu SPCA (requester on Hotmail) failed 13 sends. Cause found by A/B on the server: GoDaddy's mail program
  exits 1 with no message when Reply-To is the requester's Hotmail address; the identical note without Reply-To sends.
  Gmail, iCloud and .edu reply-to addresses had all sent fine. Both addresses verify (sendmail -bv).
- Fix in forms/_email.php sdo_mail(): if mail() fails and a Reply-To was set, send again without it, with a banner
  "Please answer this person at <address>". forms/_inbox.php adds a handling note so a shelter's reply that lands in
  hello@ is passed on to the requester. The name in Reply-To is now encoded too.
- Diagnostics kept: api _traffic.php requests_retry.items (listing, tries, address check; no personal details) and a
  longer log_tail. The temporary test code in _retry.php was removed.
