import argparse
import logging
import time

from file_io import read_contest_json, write_contest_json
from get_data import get_contest_problems, get_contests, get_problems
from ratings import ProblemRatings, sync_ratings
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
    parser.add_argument("--sync-only", "--backfill-only", dest="sync_only",
                        action="store_true",
                        help="Synchronize all stored ratings using the API, without browser crawling")
    parser.add_argument("--include-standings", action="store_true",
                        help="Also check contest standings for ratings absent from problemset")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    contests = get_contests()
    load_standings = get_contest_problems if args.include_standings else None
    ratings = ProblemRatings(get_problems(), load_standings)
    stored_contests = read_contest_json()
    counts = sync_ratings(stored_contests, ratings)
    if counts["restored"] or counts["updated"]:
        write_contest_json(stored_contests)
    if args.sync_only:
        return

    driver = get_driver()
    try:
        for contest in contests:
            passed_time_seconds = time.time() - contest["startTimeSeconds"]
            # Only page crawling is limited to eight weeks; API synchronization above is not.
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
