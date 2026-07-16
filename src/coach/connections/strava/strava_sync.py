"""Strava API call process.

Makes rate limited calls to Strava's API and hands off collected list of the activities
as a list of dictionaries each compiled from a json.
"""

import logging
from datetime import datetime, timedelta
from time import sleep

import requests

from coach.connections.strava.auth import get_access_token
from coach.database import activity_exists, insert_activity

logger = logging.getLogger(__name__)

# Strava API settings
BASE_URL = "https://www.strava.com/api/v3"
PER_PAGE_DEFAULT = 60  # Activities per page
WEEKS_BACK_DEFAULT = 6  # How far back to sync


class DailyLimitError(Exception):
    """Error when daily rate limit is hit."""


def fetch_strava_activities(headers, activities_after_date, activities_per_page=PER_PAGE_DEFAULT):
    """Fetch list of activities from Strava API.

    List starts from oldest if there is no time limit.
    """
    page = 1
    all_activities = []

    while True:
        logger.info("Fetching page %d...", page)

        response = requests.get(
            f"{BASE_URL}/athlete/activities",
            headers=headers,
            params={
                "page": page,
                "per_page": activities_per_page,
                "after": activities_after_date,
            },
        )
        response.raise_for_status()
        page_data = response.json()

        if not page_data:
            check_rate_limit(response)
            break

        all_activities.extend(page_data)
        page += 1

        check_rate_limit(response)

    return all_activities


def get_strava_activities(conn, weeks_back=WEEKS_BACK_DEFAULT):
    """Fetch activities from Strava API with pagination and rate limiting."""
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}

    if weeks_back is None:
        activities_after_date = None
        logger.info("Fetching all activities")
    else:
        cutoff_date = datetime.now() - timedelta(weeks=weeks_back)
        activities_after_date = int(cutoff_date.timestamp())
        logger.info("Fetching activities after %s", cutoff_date)

    activities = fetch_strava_activities(headers, activities_after_date)
    logger.info("Found %d activities", len(activities))

    added_activities = 0

    for activity in activities:
        activity_id = activity["id"]

        if activity_exists(conn, activity_id):
            logger.debug("Activity ID %s already exists in the database. Skipping...", activity_id)
            continue

        logger.info("Fetching details for activity ID %s...", activity_id)
        detail_response = fetch_activity_details(activity_id, headers)
        insert_activity(conn, detail_response)
        conn.commit()

        added_activities += 1

    return added_activities


def fetch_activity_details(activity_id, headers):
    """Fetch detailed activity data for one activity."""
    response = requests.get(f"{BASE_URL}/activities/{activity_id}", headers=headers)
    response.raise_for_status()
    check_rate_limit(response)

    return response.json()


def check_rate_limit(response):
    """Check if rate limit has been reached in the API call and pause if needed."""
    headers = response.headers

    usage_header = headers.get("x-readratelimit-usage")
    limit_header = headers.get("x-readratelimit-limit")

    if not usage_header or not limit_header:
        logger.warning("Rate limit headers missing; skipping check")
        return

    usage = usage_header.split(",")
    limit = limit_header.split(",")

    short_usage = int(usage[0])
    long_usage = int(usage[1])
    short_limit = int(limit[0])
    long_limit = int(limit[1])

    logger.debug("Short term limit: %d/%d", short_usage, short_limit)
    logger.debug("Long term limit: %d/%d", long_usage, long_limit)

    if long_usage >= long_limit:
        logger.warning("Strava daily rate limit reached... Raising error")
        raise DailyLimitError("Strava daily rate limit reached")

    if short_usage >= short_limit:
        now = datetime.now()
        time_needed = 60 * (15 - (now.minute % 15))
        logger.info("Strava 15 minute rate limit reached... Pausing %d minutes", time_needed / 60)
        sleep(time_needed)
