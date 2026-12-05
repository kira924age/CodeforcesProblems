import copy
import unittest

from ratings import ProblemRatings, backfill_missing_ratings, parse_difficulty


def contest(contest_id, division, **changes):
    return {
        "id": contest_id, "name": f"Round 1127 (Div. {division}, Based on OMI)",
        "type": "CF", "startTimeSeconds": 1000, "durationSeconds": 7200,
        **changes,
    }


def problem(contest_id=2273, index="A", name="Shared problem", rating=1300):
    return {"contestId": contest_id, "index": index, "name": name, "rating": rating}


class ProblemRatingsTests(unittest.TestCase):
    def setUp(self):
        self.contests = [contest(2273, 1), contest(2274, 2)]

    def test_shared_problem_uses_paired_contest_despite_different_index(self):
        ratings = ProblemRatings(self.contests, [problem()])
        match = ratings.find(2274, "C", "Shared problem")
        self.assertEqual((match.rating, match.contest_id, match.index), (1300, 2273, "A"))

    def test_exact_rating_wins_and_shared_resolution_works_in_both_directions(self):
        ratings = ProblemRatings(self.contests, [problem(), problem(2274, "C", rating=1400)])
        self.assertEqual(ratings.find(2274, "C", "Shared problem").rating, 1400)
        ratings = ProblemRatings(self.contests, [problem(2274, "C")])
        self.assertEqual(ratings.find(2273, "A", "Shared problem").contest_id, 2274)

    def test_unrelated_same_name_is_not_used(self):
        cases = [
            [contest(2273, 1, startTimeSeconds=2000), contest(2274, 2)],
            [contest(2273, 1, durationSeconds=3600), contest(2274, 2)],
            [contest(2273, 1, name="Another round (Div. 1)"), contest(2274, 2)],
            [contest(2273, 1, type="ICPC"), contest(2274, 2)],
            [contest(2273, 1, startTimeSeconds=None), contest(2274, 2)],
            [contest(2273, 1), contest(2274, 1)],
            [contest(2273, 1), contest(2274, 2), contest(2275, 1)],
        ]
        for contests in cases:
            with self.subTest(contests=contests):
                self.assertIsNone(ProblemRatings(contests, [problem()]).find(2274, "C", "Shared problem"))
        self.assertIsNone(ProblemRatings(self.contests, [problem(9999)]).find(2274, "C", "Shared problem"))

    def test_combined_division_contest_is_not_a_pair(self):
        contests = [contest(2273, 1), contest(2274, 2, name="Round 1127 (Div. 1 + Div. 2)")]
        self.assertIsNone(ProblemRatings(contests, [problem()]).find(2274, "C", "Shared problem"))

    def test_ambiguous_peer_problem_is_rejected_and_logged(self):
        ratings = ProblemRatings(self.contests, [problem(), problem(index="B")])
        with self.assertLogs("ratings", level="WARNING") as logs:
            self.assertIsNone(ratings.find(2274, "C", "Shared problem"))
        self.assertIn("rating_ambiguous", logs.output[0])

    def test_missing_invalid_rating_or_wrong_name_is_not_used(self):
        for value in [None, "1300", 0, -100, True]:
            with self.subTest(value=value):
                self.assertIsNone(ProblemRatings(self.contests, [problem(rating=value)]).find(2274, "C", "Shared problem"))
        self.assertIsNone(ProblemRatings(self.contests, [problem()]).find(2274, "C", "Other problem"))

    def test_backfill_rechecks_old_contests_preserves_existing_data_and_is_idempotent(self):
        stored = [{"id": 2274, "name": "Archived round", "problems": [
            {"index": "C", "name": "Shared problem"},
            {"index": "A", "name": "Own problem"},
            {"index": "B", "name": "Already rated", "rating": "900"},
            {"index": "D", "name": "No published rating"},
        ]}, {"id": 1, "problems": None}]
        ratings = ProblemRatings(self.contests, [problem(), problem(2274, "A", "Own problem", 800)])
        counts = backfill_missing_ratings(stored, ratings)
        self.assertEqual(counts, {"missing": 3, "restored_exact": 1, "restored_shared": 1, "unresolved": 1})
        self.assertEqual([p.get("rating") for p in stored[0]["problems"]], [1300, 800, "900", None])
        before = copy.deepcopy(stored)
        self.assertEqual(backfill_missing_ratings(stored, ratings)["missing"], 1)
        self.assertEqual(stored, before)

    def test_html_difficulty_parser_returns_positive_integer(self):
        self.assertEqual(parse_difficulty("\n    *1300\n"), 1300)
        for text in [None, "", "*", "*0", "*bad", "1300", "*1300 extra"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_difficulty(text)


if __name__ == "__main__":
    unittest.main()
