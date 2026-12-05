import copy
import unittest
from unittest.mock import patch

import requests
import main as crawler
from test_ratings import contest, problem


class SyncCommandTests(unittest.TestCase):
    def test_sync_only_and_legacy_alias_update_archived_ratings_without_chrome(self):
        for flag in ["--sync-only", "--backfill-only"]:
            with self.subTest(flag=flag):
                stored = [{"id": 1920, "problems": [{"index": "D", "name": "Task", "rating": 1800}]}]
                with patch("sys.argv", ["main.py", flag]), \
                        patch.object(crawler, "get_contests", return_value=[]), \
                        patch.object(crawler, "get_problems", return_value=[problem(1920, "D", rating=1900)]), \
                        patch.object(crawler, "read_contest_json", return_value=stored), \
                        patch.object(crawler, "write_contest_json") as write, \
                        patch.object(crawler, "get_driver") as driver:
                    crawler.main()
                self.assertEqual(stored[0]["problems"][0]["rating"], 1900)
                write.assert_called_once_with(stored)
                driver.assert_not_called()

    def test_daily_run_syncs_old_contests_before_recent_page_crawling(self):
        stored = [{"id": 2274, "problems": [{"index": "C", "name": "Shared", "rating": 1200}]}]
        contests = [{**contest(2274, 2), "phase": "FINISHED"}]
        with patch("sys.argv", ["main.py"]), \
                patch.object(crawler, "get_contests", return_value=contests), \
                patch.object(crawler, "get_problems", return_value=[problem()]), \
                patch.object(crawler, "get_contest_problems", return_value=[problem(2274, "C")]) as standings, \
                patch.object(crawler, "read_contest_json", return_value=copy.deepcopy(stored)), \
                patch.object(crawler, "write_contest_json") as write, \
                patch.object(crawler, "get_driver") as driver, \
                patch.object(crawler, "update_contest") as crawl:
            crawler.main()
        self.assertEqual(write.call_args.args[0][0]["problems"][0]["rating"], 1300)
        standings.assert_called_once_with(2274)
        crawl.assert_not_called()
        driver.return_value.quit.assert_called_once()

    def test_standings_failure_leaves_existing_data_unmodified(self):
        stored = [{"id": 634, "problems": [{"index": "F", "name": "Orchestra", "rating": 3000}]}]
        before = copy.deepcopy(stored)
        with patch("sys.argv", ["main.py", "--sync-only"]), \
                patch.object(crawler, "get_contests", return_value=[]), \
                patch.object(crawler, "get_problems", return_value=[problem(635, "A", "Orchestra", 1100)]), \
                patch.object(crawler, "get_contest_problems", return_value=None), \
                patch.object(crawler, "read_contest_json", return_value=stored), \
                patch.object(crawler, "write_contest_json") as write:
            crawler.main()
        self.assertEqual(stored, before)
        write.assert_not_called()

    def test_primary_api_failure_aborts_before_writing_any_data(self):
        with patch("sys.argv", ["main.py", "--sync-only"]), \
                patch.object(crawler, "get_contests", return_value=[]), \
                patch.object(crawler, "get_problems", side_effect=requests.Timeout("API unavailable")), \
                patch.object(crawler, "write_contest_json") as write:
            with self.assertRaises(requests.Timeout):
                crawler.main()
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
