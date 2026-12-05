import logging

from file_io import read_contest_json, write_contest_json
from get_data import get_problem_names_and_indexes, get_problem_rating
from ratings import apply_rating

logger = logging.getLogger(__name__)


def update_contest(contest_id, contest_type, contest_name, ratings,
                   driver):
    contest_url = "https://codeforces.com/contest/" + str(contest_id)

    names, indexes = get_problem_names_and_indexes(contest_url, driver)

    if len(names) != len(indexes):
        logger.warning("contest_problem_list_mismatch contest=%s names=%s indexes=%s",
                       contest_id, len(names), len(indexes))
        return

    problems = [[] for _ in range(len(indexes))]
    for key, (index, name) in enumerate(zip(indexes, names)):
        problem_url = contest_url + "/problem/" + index
        rating = get_problem_rating(contest_id, index, problem_url,
                                    ratings, driver)

        if not rating:
            problems[key] = {"index": index, "name": name}
        else:
            problems[key] = {"index": index, "name": name, "rating": rating}

    contest_json = read_contest_json()
    idx = -1
    for key, contest in enumerate(contest_json):
        if contest["id"] == contest_id:
            idx = key

    add = {
        "id": contest_id,
        "type": contest_type,
        "name": contest_name,
        "problems": problems
    }

    if idx != -1:
        previous = contest_json[idx]
        # Match by index, never by list position or name. Keep old entries and
        # ratings when the page is partial or an individual rating lookup fails.
        existing = {p["index"]: p for p in previous["problems"] or [] if p is not None}
        merged = list(existing.values())
        for problem in problems:
            old = existing.get(problem["index"])
            if old is None:
                merged.append(problem)
            else:
                apply_rating(contest_id, old, problem.get("rating"), "crawl")
        add["problems"] = merged
        contest_json[idx] = add
    else:
        contest_json = [add] + contest_json

    write_contest_json(contest_json)
