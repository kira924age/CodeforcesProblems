import copy
import unittest
from unittest.mock import Mock

from ratings import ProblemRatings, parse_difficulty, sync_ratings


def contest(contest_id, division, **changes):
    return {
        "id": contest_id, "name": f"Round 1127 (Div. {division})", "type": "CF",
        "startTimeSeconds": 1000, "durationSeconds": 7200, **changes,
    }


def problem(contest_id=2273, index="A", name="Shared problem", rating=1300):
    return {"contestId": contest_id, "index": index, "name": name, "rating": rating}


class ProblemRatingsTests(unittest.TestCase):
    def test_exact_problemset_rating_does_not_request_standings(self):
        load = Mock()
        match = ProblemRatings([problem()], load).find(2273, "A")
        self.assertEqual((match.rating, match.source), (1300, "problemset"))
        load.assert_not_called()

    def test_shared_problem_is_verified_under_its_own_contest_id_and_index(self):
        load = Mock(return_value=[problem(2274, "C")])
        match = ProblemRatings([problem()], load).find(2274, "C")
        self.assertEqual((match.rating, match.source), (1300, "standings"))
        load.assert_called_once_with(2274)

    def test_same_name_different_problem_does_not_override_own_rating(self):
        # Real collision: 634/F and 635/A are both called Orchestra.
        load = Mock(return_value=[problem(634, "F", "Orchestra", 3000)])
        ratings = ProblemRatings([problem(635, "A", "Orchestra", 1100)], load)
        self.assertEqual(ratings.find(634, "F").rating, 3000)
        stored = [{"id": 634, "problems": [{"index": "F", "name": "Orchestra", "rating": 3000}]}]
        self.assertEqual(sync_ratings(stored, ratings)["updated"], 0)
        self.assertEqual(stored[0]["problems"][0]["rating"], 3000)

    def test_same_name_is_never_used_when_own_identity_is_unavailable(self):
        for response in [None, [], [problem(635, "A", "Orchestra", 1100)],
                         [problem(634, "A", "Orchestra", 1100)]]:
            with self.subTest(response=response):
                ratings = ProblemRatings([problem(635, "A", "Orchestra", 1100)],
                                         Mock(return_value=response))
                self.assertIsNone(ratings.find(634, "F"))

    def test_standings_success_and_failure_are_cached_per_contest(self):
        for response in [None, [problem(2274, "C"), problem(2274, "D", rating=1900)]]:
            with self.subTest(response=response):
                load = Mock(return_value=response)
                ratings = ProblemRatings([], load)
                ratings.find(2274, "C")
                ratings.find(2274, "D")
                ratings.find(2274, "C")
                load.assert_called_once_with(2274)

    def test_invalid_official_ratings_are_not_adopted(self):
        for value in [None, "1300", 0, -100, True]:
            with self.subTest(value=value):
                self.assertIsNone(ProblemRatings([problem(rating=value)]).find(2273, "A"))
                self.assertIsNone(ProblemRatings([], Mock(return_value=[problem(rating=value)])).find(2273, "A"))

    def test_duplicate_identity_is_rejected_instead_of_taking_last_value(self):
        for ratings in [ProblemRatings([problem(), problem(rating=1400)]),
                        ProblemRatings([], Mock(return_value=[problem(), problem(rating=1400)]))]:
            with self.subTest(ratings=ratings), self.assertLogs("ratings", level="WARNING") as logs:
                self.assertIsNone(ratings.find(2273, "A"))
            self.assertIn("rating_ambiguous", logs.output[0])

    def test_sync_updates_increases_decreases_and_missing_ratings_by_identity(self):
        stored = [{"id": 1920, "problems": [
            {"index": "D", "name": "Array Repetition", "rating": 1800},
            {"index": "E", "name": "Other task", "rating": "2200"},
            {"index": "F", "name": "Same name"},
        ]}]
        ratings = ProblemRatings([problem(1920, "D", rating=1900),
                                  problem(1920, "E", rating=2100),
                                  problem(1920, "F", rating=2600)])
        with self.assertLogs("ratings", level="INFO") as logs:
            counts = sync_ratings(stored, ratings)
        self.assertEqual([p["rating"] for p in stored[0]["problems"]], [1900, 2100, 2600])
        self.assertEqual(counts, {"checked": 3, "restored": 1, "updated": 2,
                                  "unchanged": 0, "unresolved": 0})
        self.assertTrue(any("old=1800 new=1900 source=problemset" in line for line in logs.output))
        self.assertTrue(any("rating_sync_summary" in line for line in logs.output))

    def test_standings_can_refresh_existing_shared_rating_without_name_matching(self):
        stored = [{"id": 2274, "problems": [{"index": "C", "name": "Shared", "rating": 1200}]}]
        ratings = ProblemRatings([problem()], Mock(return_value=[problem(2274, "C", rating=1300)]))
        self.assertEqual(sync_ratings(stored, ratings)["updated"], 1)
        self.assertEqual(stored[0]["problems"][0]["rating"], 1300)

    def test_unavailable_unrated_and_invalid_official_values_preserve_existing_ratings(self):
        for response in [None, [], [problem(634, "F", rating=None)],
                         [problem(634, "F", rating=0)], [problem(634, "F", rating="1100")]]:
            with self.subTest(response=response):
                stored = [{"id": 634, "problems": [{"index": "F", "name": "Orchestra", "rating": 3000}]}]
                before = copy.deepcopy(stored)
                ratings = ProblemRatings([problem(635, "A", "Orchestra", 1100)], Mock(return_value=response))
                self.assertEqual(sync_ratings(stored, ratings)["unresolved"], 1)
                self.assertEqual(stored, before)

    def test_unchanged_numeric_strings_are_preserved_and_sync_is_idempotent(self):
        stored = [{"id": 2273, "problems": [{"index": "A", "name": "Task", "rating": "1300"}]},
                  {"id": 1, "problems": None}]
        before = copy.deepcopy(stored)
        ratings = ProblemRatings([problem()])
        for _ in range(2):
            self.assertEqual(sync_ratings(stored, ratings)["unchanged"], 1)
            self.assertEqual(stored, before)

    def test_html_difficulty_parser_returns_positive_integer(self):
        self.assertEqual(parse_difficulty("\n    *1300\n"), 1300)
        for text in [None, "", "*", "*0", "*bad", "1300", "*1300 extra"]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_difficulty(text)


if __name__ == "__main__":
    unittest.main()
