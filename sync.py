"""Copy comments from the source API into the Comments tab of a Google Sheet."""

import argparse
import logging
import os
import sys
import time
from pathlib import Path

import gspread
import requests
from dotenv import load_dotenv

from classify import classify, tokens_used

BASE_DIR = Path(__file__).resolve().parent
ANTHROPIC_ENV = Path("~/.config/clickahead/anthropic.env").expanduser()
REQUIRED_SETTINGS = ("SOURCE_URL", "SOURCE_API_KEY", "GOOGLE_SA_KEY_PATH", "SHEET_ID")
TAB_NAME = "Comments"
HEADER = [
    "id",
    "body",
    "likes",
    "username",
    "sentiment",
    "topic",
    "needs_reply",
    "review",
]
DEFAULT_CLASSIFY = 20

TIMEOUT_SECONDS = 20
MAX_RATE_LIMIT_RETRIES = 3
DEFAULT_RETRY_AFTER = 5
SERVER_ERROR_DELAYS = (2, 4, 8)

log = logging.getLogger("sync")


class ConfigError(Exception):
    """A required setting is missing."""


class AuthError(Exception):
    """The source API rejected the key."""


class NotFound(Exception):
    """The source URL does not exist."""


class RateLimited(Exception):
    """The source API was still rate limiting after every retry."""


class ServerError(Exception):
    """The source API was still failing after every retry."""


class TabNotFound(Exception):
    """The spreadsheet has no tab with the expected name."""


def load_settings():
    """Load .env and return the required settings, naming any that are missing."""
    load_dotenv(BASE_DIR / ".env")
    # Stripping matters for the key: requests quotes a header value with stray
    # whitespace in its error message, which would put the key in the log.
    settings = {name: os.environ.get(name, "").strip() for name in REQUIRED_SETTINGS}
    missing = [name for name, value in settings.items() if not value]
    if missing:
        raise ConfigError(f"Missing settings in .env: {', '.join(missing)}")
    return settings


def retry_after_seconds(response):
    """Return Retry-After in seconds, or the default if absent or not a whole number."""
    value = response.headers.get("Retry-After", "").strip()
    if value.isascii() and value.isdigit():
        return int(value)
    return DEFAULT_RETRY_AFTER


def fetch(url, key):
    """GET url and return its JSON, retrying on 429 and 5xx."""
    rate_limit_retries = 0
    server_error_retries = 0

    while True:
        response = requests.get(
            url, headers={"X-API-Key": key}, timeout=TIMEOUT_SECONDS
        )
        status = response.status_code

        if status in (401, 403):
            raise AuthError(f"Source API returned {status}. Check SOURCE_API_KEY.")

        if status == 404:
            raise NotFound(f"Source API returned 404 for {url}")

        if status == 429:
            if rate_limit_retries == MAX_RATE_LIMIT_RETRIES:
                raise RateLimited(
                    f"Source API still returned 429 after {rate_limit_retries} retries"
                )
            delay = retry_after_seconds(response)
            rate_limit_retries += 1
            log.warning(
                "Got 429, retry %d of %d in %ds",
                rate_limit_retries,
                MAX_RATE_LIMIT_RETRIES,
                delay,
            )
            time.sleep(delay)
            continue

        if 500 <= status <= 599:
            if server_error_retries == len(SERVER_ERROR_DELAYS):
                raise ServerError(
                    f"Source API still returned {status} "
                    f"after {server_error_retries} retries"
                )
            delay = SERVER_ERROR_DELAYS[server_error_retries]
            server_error_retries += 1
            log.warning(
                "Got %d, retry %d of %d in %ds",
                status,
                server_error_retries,
                len(SERVER_ERROR_DELAYS),
                delay,
            )
            time.sleep(delay)
            continue

        response.raise_for_status()
        return response.json()


def map_record(c):
    """Pick the sheet's fields out of one API comment."""
    return {
        "id": c["id"],
        "body": c["body"],
        "likes": c["likes"],
        "username": c["user"]["username"],
    }


def classify_rows(rows, limit):
    """Add the classification columns to every row, classifying the first limit rows."""
    needs_review = 0
    try:
        for index, row in enumerate(rows):
            row.update(sentiment="", topic="", needs_reply="", review="")
            if index >= limit:
                continue
            result, reason = classify(row["body"])
            if result is None:
                needs_review += 1
                row["review"] = f"needs_review: {reason}"
                log.warning("Comment %s needs review: %s", row["id"], reason)
            else:
                row.update(result)
    finally:
        log.info(
            "Claude tokens used: %d (input %d, output %d)",
            sum(tokens_used.values()),
            tokens_used["input"],
            tokens_used["output"],
        )
    log.info(
        "Classified %d comments, %d need review",
        min(limit, len(rows)) - needs_review,
        needs_review,
    )


def push(rows):
    """Replace the Comments tab's contents with a header and the mapped rows.

    Needs GOOGLE_SA_KEY_PATH and SHEET_ID in the environment (see load_settings).
    """
    values = [HEADER] + [[row[column] for column in HEADER] for row in rows]

    key_path = Path(os.environ["GOOGLE_SA_KEY_PATH"].strip()).expanduser()
    client = gspread.service_account(filename=key_path)
    sheet = client.open_by_key(os.environ["SHEET_ID"].strip())
    try:
        worksheet = sheet.worksheet(TAB_NAME)
    except gspread.WorksheetNotFound as error:
        tabs = ", ".join(repr(tab.title) for tab in sheet.worksheets())
        raise TabNotFound(
            f"No tab named {TAB_NAME!r} in spreadsheet {sheet.title!r}. "
            f"Its tabs are: {tabs}. Check SHEET_ID and the tab name. "
            "A SHEET_ID already set in the terminal overrides the one in .env."
        ) from error

    old_row_count = worksheet.row_count
    if old_row_count < len(values) or worksheet.col_count < len(HEADER):
        worksheet.resize(
            rows=max(old_row_count, len(values)),
            cols=max(worksheet.col_count, len(HEADER)),
        )

    # Write before clearing, so a failed write does not leave the tab empty.
    # gspread writes raw values by default, so "=..." in a comment stays text.
    worksheet.update(values, "A1")
    if old_row_count > len(values):
        last_cell = gspread.utils.rowcol_to_a1(old_row_count, len(HEADER))
        worksheet.batch_clear([f"A{len(values) + 1}:{last_cell}"])


def count(value):
    """Parse a command-line number that must be zero or more."""
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return number


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--classify",
        type=count,
        default=DEFAULT_CLASSIFY,
        metavar="N",
        help="how many comments to classify with Claude (default: %(default)s)",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    load_dotenv(ANTHROPIC_ENV)
    logging.basicConfig(
        filename=BASE_DIR / "sync.log",
        encoding="utf-8",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    log.info("Sync started")
    try:
        settings = load_settings()
        data = fetch(settings["SOURCE_URL"], settings["SOURCE_API_KEY"])
        rows = [map_record(c) for c in data["comments"]]
        log.info("Fetched %d comments", len(rows))
        # Classify before touching the sheet, so a bad key leaves it unchanged.
        classify_rows(rows, args.classify)
        push(rows)
    except Exception as error:
        log.exception("Sync failed")
        print(f"Sync failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    log.info("Wrote %d rows to %s", len(rows), TAB_NAME)
    print(f"Wrote {len(rows)} rows to {TAB_NAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
