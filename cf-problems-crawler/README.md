# README

## Prerequisites

* Python
* Google Chrome

## Install Dependency

```
$ python -m venv venv
$ source venv/bin/activate
(venv) $ pip install -r requirements.txt
```

## Run script

```
(venv) $ python main.py
```

Every run first synchronizes ratings in all saved contests against the
Codeforces API, including increases and decreases to existing values. Only
HTML crawling remains limited to contests from the last eight weeks.

Ratings are resolved by exact `(contestId, index)` from `problemset.problems`.
With `--include-standings`, if the problem or its rating is absent, the crawler
reads the target contest's `contest.standings` response and checks the same identity there. This also
covers shared Div.1/Div.2 tasks without guessing based on problem names.
Same-name tasks in a paired contest may have different ratings (for example,
634/F and 635/A), so names are never used to transfer a rating.

Standings responses, including failures, are cached per contest for each run.
Standings requests are separated by at least 2.1 seconds and have a 30-second timeout.
A full archive sync therefore makes additional API calls for contests missing
from the problemset response. Failed lookups are retried on the next full sync.
If an official rating is unavailable, invalid, or cannot be fetched, any saved
rating is preserved. A failure fetching the primary APIs aborts before writing.
HTML fallback also rejects redirects to another problem or a login page.

To synchronize API ratings without starting Chrome, run from this directory:

```sh
python main.py --sync-only
cp contests.json ../cf-problems-frontend/src/utils/contests.json
```

To include standings in a manual API-only synchronization:

```sh
python main.py --sync-only --include-standings
```

GitHub Actions runs the normal problemset synchronization and recent HTML crawl
every day. Only the Sunday run (00:00 UTC / 09:00 JST) enables standings for the
whole archive. Standings-only rating changes may therefore take up to a week to
be reflected; recent problems can also be updated by the daily HTML fallback.
A manual workflow run can opt in with the `include_standings` checkbox.

The previous `--backfill-only` flag remains an alias for this API-only mode;
it now synchronizes existing ratings too.

Changed ratings log their contest, problem index, old/new values, and source.
The `rating_sync_summary` log counts restored, updated, unchanged, and unresolved
entries. Unresolved entries are not necessarily errors: Codeforces does not
publish ratings for every problem. Standings request failures have a separate
`rating_standings_error` warning. HTML fallback logs distinguish missing
elements, empty text, malformed ratings, unexpected URLs, and WebDriver errors.
Missing elements also include the page title and current URL.

## Tests

From the repository root:

```sh
python -m unittest discover -s cf-problems-crawler -p 'test_*.py'
```

