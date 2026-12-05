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

Every run first rechecks missing ratings in all saved contests against the
Codeforces API. HTML crawling remains limited to contests from the last eight
weeks. Existing ratings are preserved.

Shared problems are matched only between a unique Div.1/Div.2 pair with the same
start time, duration, and contest name apart from the division. A problem must
have a unique exact name match within the paired contest; unrelated same-name
problems are not used.

To backfill API ratings without starting Chrome, run from this directory:

```sh
python main.py --backfill-only
cp contests.json ../cf-problems-frontend/src/utils/contests.json
```

The `rating_backfill_summary` log reports restored exact/shared matches and
unresolved entries. Unresolved entries are not necessarily errors: Codeforces
does not publish ratings for every problem. HTML fallback logs distinguish
missing elements, empty text, malformed ratings, and WebDriver errors, with the
contest ID, problem index, and URL. Missing elements also include the page title
and current URL to help identify unexpected pages.

## Tests

From the repository root:

```sh
python -m unittest discover -s cf-problems-crawler -p 'test_*.py'
```

