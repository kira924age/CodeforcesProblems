#!/usr/bin/env python3

import logging
import time
from urllib.parse import urlsplit

import requests
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from ratings import parse_difficulty

logger = logging.getLogger(__name__)

# unit: sec
WAIT_TIME = 1


def get_problem_names_and_indexes(contest_url, driver):
    time.sleep(WAIT_TIME)
    driver.get(contest_url)

    name_web_elements = driver.find_elements(
        By.CSS_SELECTOR,
        "table > tbody > tr:not(:first-child) > td:nth-child(2) a")

    names = [name_web_element.text for name_web_element in name_web_elements]

    index_web_elements = driver.find_elements(By.CSS_SELECTOR,
                                              "table > tbody td.id > a")
    indexes = [
        index_web_element.text for index_web_element in index_web_elements
    ]

    print("indexes:", indexes)
    print("names:", names)
    return names, indexes


def get_problem_rating(contest_id, index, problem_url, ratings, driver):
    match = ratings.find(contest_id, index)
    if match is not None:
        logger.info("rating_api_match contest=%s index=%s rating=%s source=%s",
                    contest_id, index, match.rating, match.source)
        return match.rating

    logger.info("rating_html_fallback contest=%s index=%s url=%s reason=api_rating_unavailable",
                contest_id, index, problem_url)
    try:
        time.sleep(WAIT_TIME)
        driver.get(problem_url)
        current = urlsplit(driver.current_url)
        expected_paths = {f"/contest/{contest_id}/problem/{index}",
                          f"/problemset/problem/{contest_id}/{index}"}
        if (current.hostname != "codeforces.com"
                or current.path.rstrip("/") not in expected_paths):
            logger.warning("rating_html_unexpected_url contest=%s index=%s url=%s current_url=%s",
                           contest_id, index, problem_url, driver.current_url)
            return None
        element = driver.find_element(By.CSS_SELECTOR, "span[title='Difficulty']")
        # Selenium .text can be empty for a hidden tag even when its DOM text exists.
        try:
            text = WebDriverWait(driver, 10).until(
                lambda _: (element.get_attribute("textContent") or "").strip()
            )
        except TimeoutException:
            logger.warning("rating_html_empty contest=%s index=%s url=%s",
                           contest_id, index, problem_url)
            return None
        rating = parse_difficulty(text)
    except NoSuchElementException:
        logger.warning("rating_html_missing contest=%s index=%s url=%s page_title=%r current_url=%s",
                       contest_id, index, problem_url, driver.title, driver.current_url)
        return None
    except ValueError as error:
        logger.warning("rating_html_invalid contest=%s index=%s url=%s error=%s",
                       contest_id, index, problem_url, error)
        return None
    except WebDriverException as error:
        logger.warning("rating_html_error contest=%s index=%s url=%s error=%s: %s",
                       contest_id, index, problem_url, type(error).__name__, error.msg)
        return None

    logger.info("rating_html_success contest=%s index=%s rating=%s", contest_id, index, rating)
    return rating


def get_contests():
    time.sleep(WAIT_TIME)
    response = requests.get("https://codeforces.com/api/contest.list")

    assert response.status_code == 200

    json = response.json()

    assert json["status"] == "OK"

    return json["result"][::-1]


def get_problems():
    time.sleep(WAIT_TIME)
    response = requests.get("https://codeforces.com/api/problemset.problems")
    assert response.status_code == 200

    json = response.json()

    assert json["status"] == "OK"

    return json["result"]["problems"]


def get_contest_problems(contest_id):
    """Fetch exact problem identities, including tasks absent from problemset."""
    time.sleep(2.1)
    url = f"https://codeforces.com/api/contest.standings?contestId={contest_id}"
    try:
        # Codeforces currently only accepts contestId for anonymous standings;
        # pagination parameters cause HTTP 400 responses.
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("status") != "OK":
            raise ValueError(f"API rejected request: {payload!r}")
        result = payload.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("problems"), list):
            raise ValueError("Missing problems array")
        problems = result["problems"]
        if not all(isinstance(p, dict) and p.get("contestId") == contest_id
                   and isinstance(p.get("index"), str) for p in problems):
            raise ValueError("Invalid problem identities in standings response")
        return problems
    except (requests.RequestException, ValueError) as error:
        logger.warning("rating_standings_error contest=%s url=%s error=%s: %s",
                       contest_id, url, type(error).__name__, error)
        return None
