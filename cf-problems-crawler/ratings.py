"""Synchronize ratings only from the official contest ID and problem index."""

from collections import defaultdict
from dataclasses import dataclass
import logging
import re

logger = logging.getLogger(__name__)


def valid_rating(value):
    return type(value) is int and value > 0


def stored_rating(value):
    # Historical HTML ratings were saved as strings. Compare them numerically
    # without rewriting unchanged values just to normalize their representation.
    if isinstance(value, str) and value.isdigit():
        value = int(value)
    return value if valid_rating(value) else None


@dataclass(frozen=True)
class RatingMatch:
    rating: int
    source: str


class ProblemRatings:
    def __init__(self, problems, load_contest_problems=None):
        self.exact = self._index(problems)
        self.load_contest_problems = load_contest_problems
        self.contest_cache = {}

    @staticmethod
    def _index(problems):
        indexed = defaultdict(list)
        for problem in problems:
            indexed[(problem.get("contestId"), problem["index"])].append(problem)
        return indexed

    @staticmethod
    def _match(indexed, contest_id, index, source):
        candidates = indexed.get((contest_id, index), [])
        if len(candidates) > 1:
            logger.warning("rating_ambiguous contest=%s index=%s source=%s",
                           contest_id, index, source)
        if len(candidates) == 1 and valid_rating(candidates[0].get("rating")):
            return RatingMatch(candidates[0]["rating"], source)
        return None

    def find(self, contest_id, index):
        match = self._match(self.exact, contest_id, index, "problemset")
        if match is not None:
            return match
        if self.load_contest_problems is None:
            return None
        # Cache unsuccessful requests too: do not retry a failed contest for
        # each of its problems during this run. The next daily run retries it.
        if contest_id not in self.contest_cache:
            problems = self.load_contest_problems(contest_id)
            self.contest_cache[contest_id] = self._index(problems or [])
        return self._match(self.contest_cache[contest_id], contest_id, index,
                           "standings")


def apply_rating(contest_id, problem, rating, source):
    if not valid_rating(rating):
        return None
    previous = problem.get("rating")
    previous_number = stored_rating(previous)
    if previous_number == rating:
        return None
    problem["rating"] = rating
    action = "restored" if previous_number is None else "updated"
    logger.info("rating_%s contest=%s index=%s old=%r new=%s source=%s",
                action, contest_id, problem["index"], previous, rating, source)
    return action


def sync_ratings(contests, ratings):
    counts = {"checked": 0, "restored": 0, "updated": 0,
              "unchanged": 0, "unresolved": 0}
    for contest in contests:
        for problem in contest.get("problems") or []:
            if problem is None:
                continue
            counts["checked"] += 1
            match = ratings.find(contest["id"], problem["index"])
            if match is None:
                counts["unresolved"] += 1
                continue
            action = apply_rating(contest["id"], problem, match.rating, match.source)
            counts[action or "unchanged"] += 1
    logger.info("rating_sync_summary %s", " ".join(f"{k}={v}" for k, v in counts.items()))
    return counts


def parse_difficulty(text):
    match = re.fullmatch(r"\s*\*\s*(\d+)\s*", text or "")
    if match is None or int(match.group(1)) <= 0:
        raise ValueError(f"Invalid difficulty: {text!r}")
    return int(match.group(1))
