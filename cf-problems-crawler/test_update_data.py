import copy
import unittest
from unittest.mock import patch

from update_data import update_contest


class ContestUpdateTests(unittest.TestCase):
    def update(self, previous, incoming):
        stored = [{"id": 1, "name": "Round", "type": "Div2", "problems": copy.deepcopy(previous)}]
        with patch("update_data.get_problem_names_and_indexes", return_value=(
                [p["name"] for p in incoming], [p["index"] for p in incoming])), \
                patch("update_data.get_problem_rating", side_effect=[p.get("rating") for p in incoming]), \
                patch("update_data.read_contest_json", return_value=stored), \
                patch("update_data.write_contest_json") as write:
            update_contest(1, "Div2", "Round", None, None)
        return write.call_args.args[0][0]["problems"]

    def test_existing_ratings_update_both_upward_and_downward(self):
        previous = [{"index": "A", "name": "A", "rating": 1800},
                    {"index": "B", "name": "B", "rating": 2600}]
        incoming = [{"index": "A", "name": "A", "rating": 1900},
                    {"index": "B", "name": "B", "rating": 2200}]
        self.assertEqual(self.update(previous, incoming), incoming)

    def test_reordered_results_update_by_index_instead_of_position(self):
        previous = [{"index": "A", "name": "Same name", "rating": 800},
                    {"index": "B", "name": "Same name", "rating": 1500}]
        incoming = [{"index": "B", "name": "Same name", "rating": 1600},
                    {"index": "A", "name": "Same name", "rating": 900}]
        self.assertEqual([p["rating"] for p in self.update(previous, incoming)], [900, 1600])

    def test_failed_lookup_keeps_rating_even_when_the_problem_list_grows(self):
        previous = [{"index": "A", "name": "Old problem", "rating": "1300"}]
        incoming = [{"index": "A", "name": "Old problem"},
                    {"index": "B", "name": "New problem", "rating": 1700}]
        self.assertEqual(self.update(previous, incoming), previous + [incoming[1]])

    def test_partial_and_empty_pages_do_not_drop_old_problems_or_ratings(self):
        previous = [{"index": "A", "name": "A", "rating": 1300},
                    {"index": "B", "name": "B", "rating": 1700}]
        self.assertEqual(self.update(previous, []), previous)
        self.assertEqual(self.update(previous, [{"index": "A", "name": "A"}]), previous)

    def test_mismatched_names_and_indexes_skip_update(self):
        with patch("update_data.get_problem_names_and_indexes", return_value=(["A"], ["A", "B"])), \
                patch("update_data.write_contest_json") as write, \
                self.assertLogs("update_data", level="WARNING") as logs:
            update_contest(1, "Div2", "Round", None, None)
        write.assert_not_called()
        self.assertIn("contest_problem_list_mismatch", logs.output[0])


if __name__ == "__main__":
    unittest.main()
