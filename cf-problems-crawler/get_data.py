#!/usr/bin/env python3

import logging
import time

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


def get_problem_rating(contest_id, index, name, problem_url, ratings, driver):
    match = ratings.find(contest_id, index, name)
    if match is not None:
        if match.contest_id != contest_id:
            logger.info(
                "rating_shared_match contest=%s index=%s rating=%s source_contest=%s source_index=%s",
                contest_id, index, match.rating, match.contest_id, match.index,
            )
        return match.rating

    logger.info("rating_html_fallback contest=%s index=%s url=%s reason=api_rating_unavailable",
                contest_id, index, problem_url)
    try:
        time.sleep(WAIT_TIME)
        driver.get(problem_url)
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
