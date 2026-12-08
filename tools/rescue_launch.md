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
