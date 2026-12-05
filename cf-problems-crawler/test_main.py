import copy
import unittest
from unittest.mock import patch

import main as crawler
from test_ratings import contest, problem


class BackfillCommandTests(unittest.TestCase):
    def test_backfill_only_updates_archived_contest_without_starting_browser(self):
        stored = [{"id": 2274, "problems": [{"index": "C", "name": "Shared problem"}]}]
        with patch("sys.argv", ["main.py", "--backfill-only"]), \
                patch.object(crawler, "get_contests", return_value=[contest(2273, 1), contest(2274, 2)]), \
                patch.object(crawler, "get_problems", return_value=[problem()]), \
                patch.object(crawler, "read_contest_json", return_value=stored), \
                patch.object(crawler, "write_contest_json") as write, \
                patch.object(crawler, "get_driver") as driver:
            crawler.main()
        self.assertEqual(stored[0]["problems"][0]["rating"], 1300)
        write.assert_called_once_with(stored)
        driver.assert_not_called()

    def test_daily_run_backfills_archive_before_recent_page_crawling(self):
        stored = [{"id": 2274, "problems": [{"index": "C", "name": "Shared problem"}]}]
        contests = [{**contest(2273, 1), "phase": "FINISHED"},
                    {**contest(2274, 2), "phase": "FINISHED"}]
        with patch("sys.argv", ["main.py"]), \
                patch.object(crawler, "get_contests", return_value=contests), \
                patch.object(crawler, "get_problems", return_value=[problem()]), \
                patch.object(crawler, "read_contest_json", return_value=copy.deepcopy(stored)), \
                patch.object(crawler, "write_contest_json") as write, \
                patch.object(crawler, "get_driver") as driver, \
                patch.object(crawler, "update_contest") as crawl:
            crawler.main()
        self.assertEqual(write.call_args.args[0][0]["problems"][0]["rating"], 1300)
        crawl.assert_not_called()
        driver.return_value.quit.assert_called_once()


if __name__ == "__main__":
    unittest.main()
