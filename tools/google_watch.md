# Google watch (one short cloud run, daily)

Why: on Nov 30 2026 at about 8:30pm Pacific, Google demoted ShelterAdoption.com across the whole site (impressions fell
from about 800 an hour at position 21 to about 60 an hour at position 57). ShelterDayOut.com was not affected. On Dec 1
all 2,162 ShelterAdoption county pages were set to noindex, and Ward put new pages on hold (data/SITE_HOLD,
data/rescues/HOLD). Ward went hands-off the same day ("im going hand off for a long time now ... do your best") and was
promised he would hear when the numbers move. This run is that watch.

Rules: read-only on the sites. Never remove or edit a HOLD file, never release county or rescue pages, never change
site code, pages, titles or scheduled tasks. No subagents. No web pages. Do not schedule follow-ups.

## Steps
1. Get the repo (clone CopernicusHedgeFund/shelterdayout, or in an existing checkout:
   `git fetch -q origin && git checkout -q -B main origin/main && git reset -q --hard origin/main`).
2. Fresh numbers: `gh api -X POST repos/CopernicusHedgeFund/shelterdayout/actions/workflows/gsc_daily.yml/dispatches -f ref=main`,
   wait about 90 seconds (`timeout 90 tail -f /dev/null`), then `git fetch -q origin gsc-data && git show
   origin/gsc-data:data/gsc_daily.json > ../gsc.json`. If the dispatch fails, use the copy already on the branch.
3. For each site take the daily rows (date, clicks, impressions, position). Ignore today and yesterday (Google's
   newest two days are incomplete). Work out, for the last 3 complete days: average impressions per day and the
   impression-weighted average position.
   Reference points for ShelterAdoption: before the drop (Nov 27 to 29) about 15,700 impressions a day at position
   about 22 to 25; at the bottom (Dec 1) position about 58.
4. Append one line to `data/google_watch.json` (a JSON list; create it if missing):
   `{"date", "adopt": {"impr_3d", "pos_3d", "clicks_3d"}, "dayout": {"impr_3d", "pos_3d", "clicks_3d"}, "state", "emailed"}`
   where `state` is one of:
   - `recovered`: ShelterAdoption's last 3 complete days all have 8,000+ impressions and position 35 or better
   - `improving`: position better than 45 or impressions above 4,000 a day, but not yet `recovered`
   - `down`: neither of the above
   - plus `dayout_drop: true` if ShelterDayOut's last 2 complete days are both under 40% of the average of the 7 days
     before them.
   - plus `dayout_clicks_low: true` if ShelterDayOut's last 3 complete days average under 15 clicks a day (added
     Dec 13 2026; see "What the Dec 13 look found" below. Clicks, not impressions, are the number that matters there).
   Commit ("Google watch: <state>") with the attribution lines this session supplies, pull --rebase, push.
5. Email Ward ONLY in these cases, and only once per case (check earlier lines' `emailed` field first):
   - first day the state is `recovered`: he needs to decide whether to start the slow release (about 25 rescue pages
     first, a week of watching, then the next batch; county pages the same way).
   - `dayout_drop` is true: ShelterDayOut has dropped too. (Emailed Dec 13 2026. Do not email this case again.)
   - `dayout_clicks_low` is true: ShelterDayOut's real search visits have now fallen too, not just its impressions.
   - 21 days after Dec 1 2026 with the state still `down`: say so plainly and that the next options need his decision
     (keep waiting, or review the thinnest page types).
   One short plain email to mckinley@copernicushedgefund.com with the exact numbers (never rounded), what changed and
   the one decision needed. Sign it "ShelterAdoption Google watch" (an automatic notice: not his name). In every other
   case send nothing.
5b. Mail health (added Dec 20 2026, after 24 incoming emails were lost Dec 4 to 20 because the mail pipe crashed on any
   message not written in UTF-8, and nobody noticed for 16 days). Read the newest completed inbox.yml run:
   `gh run view $(gh run list -R CopernicusHedgeFund/shelterdayout --workflow inbox.yml -L 5 --json databaseId,status -q '[.[]|select(.status=="completed")][0].databaseId') -R CopernicusHedgeFund/shelterdayout --log | grep "mail in last 24h"`.
   If `pipe_errors` is above 0, or `failed_kept` is above 0, the sites are losing or holding mail. Email Ward once per
   new `pipe_error_last` value (check earlier lines' `mail_alert` field in data/google_watch.json): subject "Site mail is
   failing", body = the counts, the `pipe_error_last` line exactly as given, and one sentence that the messages are saved
   and retried but the cause needs fixing in a chat with Claude. Record `"mail_alert": "<pipe_error_last>"` on today's line.
   Sign it "ShelterAdoption Google watch". Do not change any code yourself.
6. Finish with one line: "google watch: <state>, adopt <impr_3d>/day at position <pos_3d>".

## What the Dec 13 look found (ShelterDayOut impressions down about 80%, clicks down about 45%)
Read-only comparison of Dec 1-5 against Dec 9-12 (`compare` block in gsc_daily.json, added to tools/gsc_daily.py):
- Impressions per day 4,329.8 -> 893.75; clicks per day 50.2 -> 27.75. All of it is ordinary web search in the USA, on
  phones and computers alike. Not image search, not one country, not one device.
- Pages shown at all: 2,653 -> 733. Searches we were shown for: 4,857 -> 761.
- What vanished: individual shelter pages (/listings/<shelter>/) that had been shown around position 8 to 12 for the
  shelter's own name ("tri city animal shelter", "clinton county animal shelter") and broad searches ("animal shelter
  near me", "humane society", "animal hospital"). Most went from 10-35 impressions a day to 0. They earned almost no
  clicks, because the shelter's own site wins those searches.
- What held: the day-out searches. "doggy day out" position 5.85 -> 6.55, "rent a dog for a day" 5.42 -> 5.76,
  "dogs day out" 11.62 -> 7.14. The San Diego County page and the home page gained.
- Nothing on our side blocks the lost pages: no noindex on any of the 4,066 listing pages, canonical tags point to
  themselves, robots.txt blocks only /forms/ and /api/, they are in sitemap-listings.xml, and the daily rebuild
  touches only a few dozen pages (past events removed). No manual action (checked Dec 11).
- Reading: Google has stopped showing most of the bulk shelter pages and kept the pages that are unique to this site.
  Same family of automatic judgment as ShelterAdoption's, but partial. Decision for now: keep the freeze, change
  nothing, watch clicks and the day-out positions.
- Dec 14 Search Console check (Ward's Chrome): Manual actions "No issues detected". Page indexing: 3.7K indexed (same as
  Dec 11), "Discovered - currently not indexed" 2,274 (1,813 on Dec 11). URL Inspection of a page that lost all its
  impressions (/listings/tri-city-animal-shelter-fremont/): "URL is on Google", "Page is indexed". So the lost pages are
  still in the index and are simply no longer shown: a ranking judgment, not removal.

## Dec 14 2026: PetRescueNearMe demoted too (found Dec 15)
Google's numbers for petrescuenearme.com (launched Dec 9 with 5,404 pages in the sitemap):
Dec 10: 549 impressions, 4 clicks, position 17.13 | Dec 11: 3,229 / 33 / 19.62 | Dec 12: 4,259 / 28 / 19.39 |
Dec 13: 2,987 / 17 / 21.4 | Dec 14: 496 / 0 / 62.72 | Dec 15 (incomplete): 110 / 0 / 66.24.
Same shape as ShelterAdoption on Nov 30: position about 20 to about 60 overnight, clicks to zero, five days after
launch. Search Console on Dec 15: Manual actions "No issues detected"; 3.77K pages indexed, 1,513 discovered not indexed,
124 crawled not indexed. Nothing on our side changed that day (the weekly rebuild runs Tuesdays; Dec 13 changes were to
the visit counter only).
Pattern across the three sites: each was launched whole (thousands of similar directory pages at once), got about five
days of good placement, then an automatic site-wide demotion. ShelterDayOut kept its unique day-out pages.
Lesson for lowcostvetnearme.com (not launched): do NOT launch whole. Start with a small set of the strongest pages and
add slowly. See dbsites NOTES.md, Dec 15.
Rule for the rescue site now: same as the others. Freeze, change nothing, keep the weekly data rebuild (max 25 new
rescues a week), watch.
