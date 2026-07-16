"""Ad hoc script drops the processed tables and reprocesses them from the raw saved data."""

import logging

from coach.database import initialize_database, migrate_activity

logger = logging.getLogger(__name__)


def migrate_activities(cursor):
    """Load raw activity data for processing."""
    cursor.execute("""
    SELECT id, data
    FROM activities
    """)

    activities = cursor.fetchall()

    for activity in activities:
        migrate_activity(cursor, activity["data"])


def main():
    """Migrate raw data into processed table.

    This function resets the processed data by dropping the existing tables and reprocessing them
    into the specific tables.
    """
    logger.info("Migrating activities...")

    try:
        conn = initialize_database(drop_tables=True)
        cursor = conn.cursor()

        migrate_activities(cursor)

        # Show results
        cursor.execute("SELECT COUNT(*) FROM activities_focused")
        activities_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM laps")
        laps_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM splits_metric")
        metric_splits_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM splits_standard")
        standard_splits_count = cursor.fetchone()[0]

        logger.info("Migration complete!")
        logger.info("Activities: %d", activities_count)
        logger.info("Laps: %d", laps_count)
        logger.info("Metric splits: %d", metric_splits_count)
        logger.info("Standard splits: %d", standard_splits_count)

        conn.commit()

    except Exception:
        logger.exception("Migration failed")
        logger.warning("Rolling back changes...")
        conn.rollback()

    finally:
        conn.close()


if __name__ == "__main__":
    main()
