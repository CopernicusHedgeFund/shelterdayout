**If `data/SITE_HOLD` exists: stop now.** Read it, change nothing, and finish with "search tune-up: on hold".

# Monthly search tune-up (ShelterDayOut + ShelterAdoption)

Ward asked for this on Nov 30, 2026: a monthly job that reads which Google searches the sites rank 5 to 20
for and adjusts titles and page text toward them, "so the site keeps improving on its own". He is hands-off:
no questions, no email unless he personally must act. Do NOT schedule follow-up tasks.

## Read first
1. `git fetch -q origin gsc-data && git show origin/gsc-data:data/gsc_daily.json > /tmp/gsc.json`.
   For each site use `opportunities_28d` (query, page, impressions, clicks, position; positions 4 to 25),
   `top_queries_28d`, `top_pages_28d` and the `daily` totals. If `opportunities_28d` is missing, run the
   "Search Console daily" workflow (`gsc_daily.yml`) once and fetch again.
2. The last 10 entries of `data/seo_tuneup_log.json` (what earlier runs changed and why). Never undo a change
   that is less than 60 days old unless its page clearly lost position; Google needs time.

## What to look for
Group the opportunity rows by PAGE TYPE (shelter/listing page, city, county, state, events, guide, home),
not page by page: the sites are generated from templates in `build.py`, `build_adopt.py` and `seo.py`, so a
template change fixes thousands of pages at once.
- Words that keep appearing in searches but are missing from that page type's title, H1, first paragraph
  or meta description ("hours", "adoptable dogs", "near me", "this weekend", "free", a county name...).
- Page types with many impressions and a click rate under 1 percent at positions 4 to 10: the title and
  description are not earning the click. Rewrite them to answer the search plainly.
- Searches with steady impressions that no page answers: add a section to an existing page type, or a new
  guide or keyword page (follow the existing `build_keyword_pages` / `GUIDES` patterns).
- Missing facts people search for (hours, address, fees): improve the data readers in `tools/`, not the wording.

## Rules
- Make at most 3 template changes per run, the ones with the most impressions behind them. Small and specific.
- Titles stay under 65 characters before the brand, honest, no keyword stuffing, no ALL CAPS, no claims we
  can't back (never "best", never invented numbers). Keep the "confirm with the shelter" notices.
- Never change URLs, canonicals, robots.txt, noindex rules or the sitemap structure.
- Never remove a phrase that is currently earning clicks (check `top_queries_28d`).
- Only shelters' own sites and government pages as data sources, as everywhere else in this project.
- After editing: `python3 -m py_compile build.py build_adopt.py seo.py`, then `python3 build.py`, open two or
  three changed pages in `dist/` or `dist_adopt/` and read the title, description and first paragraph.
- Commit code and built folders together with a clear message, `git pull -q --rebase -X theirs origin main`, push.

## Record
Append to `data/seo_tuneup_log.json` (a list): date, each change (page type, before, after), the searches
and impression counts that justified it, and the site totals for the last 28 days (clicks, impressions,
average position). Next month, compare those totals and note whether earlier changes helped.

Finish with one line: "tune-up: N changes (page types), 28-day clicks A -> B" or "tune-up: nothing worth changing".
