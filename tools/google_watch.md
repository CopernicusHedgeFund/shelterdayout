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
   Commit ("Google watch: <state>") with the attribution lines this session supplies, pull --rebase, push.
5. Email Ward ONLY in these cases, and only once per case (check earlier lines' `emailed` field first):
   - first day the state is `recovered`: he needs to decide whether to start the slow release (about 25 rescue pages
     first, a week of watching, then the next batch; county pages the same way).
   - `dayout_drop` is true: ShelterDayOut has dropped too.
   - 21 days after Dec 1 2026 with the state still `down`: say so plainly and that the next options need his decision
     (keep waiting, or review the thinnest page types).
   One short plain email to mckinley@copernicushedgefund.com with the exact numbers (never rounded), what changed and
   the one decision needed. Sign it "ShelterAdoption Google watch" (an automatic notice: not his name). In every other
   case send nothing.
6. Finish with one line: "google watch: <state>, adopt <impr_3d>/day at position <pos_3d>".
