import argparse
import logging
import time

from file_io import read_contest_json, write_contest_json
from get_data import get_contests, get_problems
from ratings import ProblemRatings, backfill_missing_ratings
from update_data import update_contest
from utils import classify_contest_type


def get_driver():
    import undetected_chromedriver as uc
    from webdriver_manager.core.os_manager import ChromeType, OperationSystemManager

    options = uc.ChromeOptions()
    options.headless = True
    options.add_argument(
        "--user-agent=Mozilla/5.0 (iPhone; CPU iPhone OS 10_2 like Mac OS X) AppleWebKit/602.3.12 (KHTML, like Gecko) Version/10.0 Mobile/14C92 Safari/602.1"
    )

    chrome_version = OperationSystemManager().get_browser_version_from_os(
        ChromeType.GOOGLE
    )
    version_main = int(chrome_version.split(".")[0])

    # initialize the undetected Chrome driver with specified options
    driver = uc.Chrome(use_subprocess=True, options=options, version_main=version_main)
    driver.implicitly_wait(10)

    return driver


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backfill-only", action="store_true",
                        help="Recheck all stored missing ratings using the API, without browser crawling")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    contests = get_contests()
    ratings = ProblemRatings(contests, get_problems())
    stored_contests = read_contest_json()
    counts = backfill_missing_ratings(stored_contests, ratings)
    if counts["restored_exact"] or counts["restored_shared"]:
        write_contest_json(stored_contests)
    if args.backfill_only:
        return

    driver = get_driver()
    try:
        for contest in contests:
            passed_time_seconds = time.time() - contest["startTimeSeconds"]
            # Only page crawling is limited to eight weeks; API backfill above is not.
            if passed_time_seconds > 60 * 60 * 24 * 7 * 8:
                continue
            if contest["phase"] != "FINISHED":
                continue
            contest_type = classify_contest_type(contest["name"])
            update_contest(contest["id"], contest_type, contest["name"], ratings, driver)
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
