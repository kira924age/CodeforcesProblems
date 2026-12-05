import unittest
from unittest.mock import Mock, patch

from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException

from get_data import get_problem_rating
from ratings import ProblemRatings
from test_ratings import contest, problem


class HtmlRatingTests(unittest.TestCase):
    def setUp(self):
        self.ratings = ProblemRatings([], [])
        self.driver = Mock(title="Problem - C", current_url="https://codeforces.com/contest/2274/problem/C")
        self.sleep = patch("get_data.time.sleep").start()
        self.addCleanup(patch.stopall)

    def read(self):
        return get_problem_rating(2274, "C", "Shared problem", self.driver.current_url, self.ratings, self.driver)

    def test_shared_api_rating_avoids_html_request(self):
        self.ratings = ProblemRatings([contest(2273, 1), contest(2274, 2)], [problem()])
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


if __name__ == "__main__":
    unittest.main()
