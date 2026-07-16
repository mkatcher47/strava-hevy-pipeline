"""API sync processor."""

import logging

from coach.config import LOG_LEVEL
from coach.connections.strava import DailyLimitError, get_strava_activities
from coach.database import initialize_database

logger = logging.getLogger(__name__)


def main():
    """Load activities from the Strava API and saves them to the local database."""
    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    conn = initialize_database()
    try:
        new_activities = get_strava_activities(conn)

        if new_activities == 0:
            logger.info("No new activities found.")
        else:
            logger.info("Synced %d new activities", new_activities)
    except DailyLimitError:
        logger.warning("Hit daily limit of requests. Exiting...")
    finally:
        conn.close()
        logger.info("Update completed and SQL connection closed.")


if __name__ == "__main__":
    main()
