import unittest
import requests
from unittest.mock import Mock, patch

from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException

from get_data import get_contest_problems, get_problem_rating
from ratings import ProblemRatings
from test_ratings import problem


class HtmlRatingTests(unittest.TestCase):
    def setUp(self):
        self.ratings = ProblemRatings([])
        self.driver = Mock(title="Problem - C", current_url="https://codeforces.com/contest/2274/problem/C")
        self.sleep = patch("get_data.time.sleep").start()
        self.addCleanup(patch.stopall)

    def read(self):
        return get_problem_rating(2274, "C", self.driver.current_url, self.ratings, self.driver)

    def test_verified_standings_rating_avoids_html_request(self):
        self.ratings = ProblemRatings([problem()], Mock(return_value=[problem(2274, "C")]))
        self.assertEqual(self.read(), 1300)
        self.driver.get.assert_not_called()

    def test_reads_dom_text_when_selenium_visible_text_is_empty(self):
        element = self.driver.find_element.return_value
        element.text = ""
        element.get_attribute.return_value = "\n *1300\n"
        with self.assertLogs("get_data", level="INFO") as logs:
            self.assertEqual(self.read(), 1300)
        element.get_attribute.assert_called_with("textContent")
        self.assertIn("rating_html_success", logs.output[-1])

    def test_redirect_to_another_problem_or_login_is_not_accepted(self):
        requested_url = "https://codeforces.com/contest/2274/problem/C"
        for url in ["https://codeforces.com/contest/2273/problem/A",
                    "https://codeforces.com/enter", "https://example.com/contest/2274/problem/C"]:
            with self.subTest(url=url):
                self.driver.current_url = url
                with self.assertLogs("get_data", level="WARNING") as logs:
                    self.assertIsNone(get_problem_rating(2274, "C", requested_url,
                                                         self.ratings, self.driver))
                self.assertIn("rating_html_unexpected_url", logs.output[0])
        self.driver.find_element.assert_not_called()

    def test_missing_element_is_not_silently_swallowed(self):
        self.driver.find_element.side_effect = NoSuchElementException("not found")
        with self.assertLogs("get_data", level="WARNING") as logs:
            self.assertIsNone(self.read())
        self.assertIn("rating_html_missing", logs.output[0])
        self.assertIn("contest=2274 index=C", logs.output[0])
        self.assertIn("page_title=", logs.output[0])

    def test_empty_element_has_distinct_log(self):
        with patch("get_data.WebDriverWait") as wait:
            wait.return_value.until.side_effect = TimeoutException()
            with self.assertLogs("get_data", level="WARNING") as logs:
                self.assertIsNone(self.read())
        self.assertIn("rating_html_empty", logs.output[0])

    def test_malformed_rating_has_distinct_log(self):
        self.driver.find_element.return_value.get_attribute.return_value = "not a difficulty"
        with self.assertLogs("get_data", level="WARNING") as logs:
            self.assertIsNone(self.read())
        self.assertIn("rating_html_invalid", logs.output[0])
        self.assertIn("not a difficulty", logs.output[0])

    def test_navigation_errors_and_timeouts_are_not_reported_as_empty_ratings(self):
        for error in [WebDriverException("connection failed"), TimeoutException("navigation timed out")]:
            with self.subTest(error=error):
                self.driver.get.side_effect = error
                with self.assertLogs("get_data", level="WARNING") as logs:
                    self.assertIsNone(self.read())
                self.assertIn("rating_html_error", logs.output[0])


class StandingsRequestTests(unittest.TestCase):
    def setUp(self):
        patch("get_data.time.sleep").start()
        self.get = patch("get_data.requests.get").start()
        self.addCleanup(patch.stopall)

    def test_fetches_and_validates_the_requested_contest_without_pagination(self):
        response = self.get.return_value
        response.json.return_value = {"status": "OK", "result": {"problems": [problem(634, "F", "Orchestra", 3000)]}}
        self.assertEqual(get_contest_problems(634)[0]["rating"], 3000)
        self.get.assert_called_once_with("https://codeforces.com/api/contest.standings?contestId=634", timeout=30)

    def test_http_timeout_json_and_api_errors_return_unavailable(self):
        errors = [requests.HTTPError("HTTP 500"), requests.Timeout("timed out"), ValueError("bad JSON")]
        for error in errors:
            with self.subTest(error=error):
                self.get.side_effect = None
                self.get.return_value.raise_for_status.side_effect = None
                self.get.return_value.json.side_effect = None
                if isinstance(error, requests.Timeout):
                    self.get.side_effect = error
                elif isinstance(error, requests.RequestException):
                    self.get.return_value.raise_for_status.side_effect = error
                else:
                    self.get.return_value.json.side_effect = error
                with self.assertLogs("get_data", level="WARNING") as logs:
                    self.assertIsNone(get_contest_problems(634))
                self.assertIn("rating_standings_error contest=634", logs.output[0])

    def test_invalid_payload_and_foreign_contest_ids_are_rejected(self):
        for payload in [None, {"status": "FAILED", "comment": "not found"},
                        {"status": "OK", "result": {}},
                        {"status": "OK", "result": {"problems": [problem(635)]}}]:
            with self.subTest(payload=payload):
                self.get.return_value.json.return_value = payload
                with self.assertLogs("get_data", level="WARNING"):
                    self.assertIsNone(get_contest_problems(634))


if __name__ == "__main__":
    unittest.main()
