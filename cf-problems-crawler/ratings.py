"""Resolve API ratings without matching unrelated same-name problems."""

from collections import defaultdict
from dataclasses import dataclass
import logging
import re

logger = logging.getLogger(__name__)


def valid_rating(value):
    return type(value) is int and value > 0


@dataclass(frozen=True)
class RatingMatch:
    rating: int
    contest_id: int
    index: str


class ProblemRatings:
    def __init__(self, contests, problems):
        self.exact = {}
        self.by_name = defaultdict(list)
        for problem in problems:
            self.exact[(problem.get("contestId"), problem["index"])] = problem
            self.by_name[(problem.get("contestId"), problem["name"])].append(problem)

        groups = defaultdict(list)
        for contest in contests:
            divisions = list(re.finditer(r"\bDiv\.\s*([12])\b", contest["name"]))
            if (len(divisions) != 1 or contest.get("type") != "CF"
                    or not contest.get("startTimeSeconds")
                    or not contest.get("durationSeconds")):
                continue
            division = divisions[0]
            name = (contest["name"][:division.start()] + "Div. #"
                    + contest["name"][division.end():])
            key = (name, contest["startTimeSeconds"], contest["durationSeconds"])
            groups[key].append((contest["id"], division.group(1)))

        self.peers = {}
        for group in groups.values():
            if len(group) == 2 and {division for _, division in group} == {"1", "2"}:
                first, second = group
                self.peers[first[0]] = second[0]
                self.peers[second[0]] = first[0]

    def find(self, contest_id, index, name):
        problem = self.exact.get((contest_id, index))
        if problem and valid_rating(problem.get("rating")):
            return RatingMatch(problem["rating"], contest_id, index)

        peer_id = self.peers.get(contest_id)
        if peer_id is None:
            return None
        candidates = self.by_name.get((peer_id, name), [])
        if len(candidates) > 1:
            logger.warning(
                "rating_ambiguous contest=%s index=%s name=%r peer=%s candidates=%s",
                contest_id, index, name, peer_id, len(candidates),
            )
        if len(candidates) != 1 or not valid_rating(candidates[0].get("rating")):
            return None
        problem = candidates[0]
        return RatingMatch(problem["rating"], peer_id, problem["index"])


def backfill_missing_ratings(contests, ratings):
    counts = {"missing": 0, "restored_exact": 0, "restored_shared": 0, "unresolved": 0}
    for contest in contests:
        for problem in contest.get("problems") or []:
            if problem is None or problem.get("rating"):
                continue
            counts["missing"] += 1
            match = ratings.find(contest["id"], problem["index"], problem["name"])
            if match is None:
                counts["unresolved"] += 1
                continue
            problem["rating"] = match.rating
            source = "exact" if match.contest_id == contest["id"] else "shared"
            counts[f"restored_{source}"] += 1
            logger.info(
                "rating_restored contest=%s index=%s rating=%s source=%s source_contest=%s source_index=%s",
                contest["id"], problem["index"], match.rating, source,
                match.contest_id, match.index,
            )
    logger.info("rating_backfill_summary %s", " ".join(f"{k}={v}" for k, v in counts.items()))
    return counts


def parse_difficulty(text):
    match = re.fullmatch(r"\s*\*\s*(\d+)\s*", text or "")
    if match is None or int(match.group(1)) <= 0:
        raise ValueError(f"Invalid difficulty: {text!r}")
    return int(match.group(1))
