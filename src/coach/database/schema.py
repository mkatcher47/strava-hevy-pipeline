"""Creates raw and processed tables from json or sqlite inputs."""

import json
import logging
import sqlite3

from coach.config import STRAVA_DATA_DIR

logger = logging.getLogger(__name__)

STRAVA_DB = STRAVA_DATA_DIR / "activities.db"


def safe_convert(value, target_type, default=None):
    """Convert inputs with error handling."""
    if value is None or value == "":
        return default
    try:
        if target_type is float:
            return float(value)
        elif target_type is int:
            return int(float(value))  # Handle case where int comes as "123.0"
        elif target_type is bool:
            return bool(int(value)) if value != "" else False
        else:
            return value
    except ValueError, TypeError:
        return default


def safe_coords(coord_str, index):
    """Convert coordinate strings with error handling."""
    try:
        coords = json.loads(coord_str)
        return coords[index] if len(coords) > index else None
    except json.JSONDecodeError, TypeError, IndexError:
        return None


def safe_get(data, key, default=None):
    """Get input from dictionary with error handling."""
    if isinstance(data, dict):
        return data.get(key, default)
    elif isinstance(data, str):
        try:
            data_dict = json.loads(data)
            return data_dict.get(key, default)
        except json.JSONDecodeError:
            return default


def initialize_database(drop_tables=False):
    """Initialize database and create it if it does not exist."""
    STRAVA_DATA_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(STRAVA_DB)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    if drop_tables:
        # Drop tables if requested
        cursor.execute("DROP TABLE IF EXISTS activities_focused")
        cursor.execute("DROP TABLE IF EXISTS laps")
        cursor.execute("DROP TABLE IF EXISTS splits_standard")
        cursor.execute("DROP TABLE IF EXISTS splits_metric")
        conn.commit()

    # Create the activities table if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY,
            data TEXT
        )
    """)

    # Create the activities_focused table if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS activities_focused (
            id INTEGER PRIMARY KEY,
            athlete INTEGER,
            name TEXT,
            distance REAL,
            moving_time INTEGER,
            elapsed_time INTEGER,
            total_elevation_gain REAL,
            type TEXT,
            sport_type TEXT,
            start_date TIMESTAMP,
            commute BOOLEAN,
            start_lat REAL,
            start_lng REAL,
            end_lat REAL,
            end_lng REAL,
            average_speed REAL,
            max_speed REAL,
            has_heartrate BOOLEAN,
            average_heartrate REAL,
            max_heartrate REAL,
            elev_high REAL,
            elev_low REAL,
            calories REAL,
            average_watts REAL,
            device_watts BOOLEAN,
            kilojoules REAL,
            average_cadence REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Create the laps table if it doesn't exist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS laps (
            id INTEGER PRIMARY KEY,
            activity_id INTEGER,
            lap_index INTEGER,
            name TEXT,
            distance REAL,
            moving_time INTEGER,
            elapsed_time INTEGER,
            start_date TIMESTAMP,
            start_date_local TIMESTAMP,
            total_elevation_gain REAL,
            average_speed REAL,
            max_speed REAL,
            average_heartrate REAL,
            max_heartrate REAL,
            average_cadence REAL,
            average_watts REAL,
            device_watts BOOLEAN,
            FOREIGN KEY (activity_id) REFERENCES activities_focused(id)
        )
    """)

    # Create the splits_standard table if it doesn't exist
    for unit_type in ("standard", "metric"):
        cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS splits_{unit_type} (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                activity_id INTEGER,
                split_index INTEGER,
                distance REAL,
                elapsed_time INTEGER,
                moving_time INTEGER,
                elevation_difference REAL,
                average_speed REAL,
                average_grade_adjusted_speed REAL,
                pace_zone INTEGER,
                FOREIGN KEY (activity_id) REFERENCES activities_focused(id)
            )
        """)

    # Create indexes
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_laps_activity_id ON laps(activity_id)")
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_splits_metric_activity_id ON splits_metric(activity_id)"
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_splits_standard_activity_id ON splits_standard(activity_id)"
    )

    conn.commit()
    cursor.close()
    return conn


def insert_activity(conn, activity_json):
    """Insert activity into raw database and then process using SQL queries."""
    cursor = conn.cursor()

    activity_id = activity_json["id"]
    activity_json_flat = json.dumps(activity_json)

    cursor.execute(
        """
                INSERT OR REPLACE INTO activities (id, data)
                VALUES (?, ?)
                """,
        (
            activity_id,
            activity_json_flat,
        ),
    )

    # Migrate the activity to the focused table
    migrate_activity(cursor, activity_json)

    conn.commit()


class ActivityWrapper:
    """Wrapper class to provide uniform dictionary-like access to activities data."""

    def __init__(self, data):
        """Read dict or interperet sqlite input."""
        if hasattr(data, "keys"):  # sqlite3.Row has keys() method
            self.data = {key: data[key] for key in data.keys()}
        elif isinstance(data, dict):
            self.data = data
        else:
            raise ValueError(f"Unsupported data type: {type(data)}")

    def get(self, key, default=None):
        """Mimic dict.get() behavior."""
        value = self.data.get(key, default)
        if isinstance(value, dict):
            return ActivityWrapper(value)
        return value


def insert_splits(cursor, activity, activity_id, unit_type):
    """Write to the specified splits SQLite database."""
    try:
        if isinstance(activity.get(f"splits_{unit_type}"), str):
            splits_data = json.loads(activity.get(f"splits_{unit_type}"))
        else:
            splits_data = activity.get(f"splits_{unit_type}")

        if not splits_data:
            logger.warning("Warning: No splits_%s data for activity %d", unit_type, activity_id)
        else:
            for split in splits_data:
                cursor.execute(
                    f"""
                INSERT OR REPLACE INTO splits_{unit_type} (
                               activity_id, split_index, distance, elapsed_time,
                               moving_time, elevation_difference, average_speed,
                               average_grade_adjusted_speed, pace_zone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                    (
                        activity_id,
                        split.get("split"),
                        safe_convert(split.get("distance"), float),
                        safe_convert(split.get("elapsed_time"), int),
                        safe_convert(split.get("moving_time"), int),
                        safe_convert(split.get("elevation_difference"), float),
                        safe_convert(split.get("average_speed"), float),
                        safe_convert(split.get("average_grade_adjusted_speed"), float),
                        safe_convert(split.get("pace_zone"), int),
                    ),
                )
    except json.JSONDecodeError:
        logger.exception("Error parsing %s splits for activity %d", unit_type, activity_id)


def migrate_activity(cursor, activity_json):
    """Create normalized and processed tables from raw inputs."""
    if isinstance(activity_json, str):
        try:
            activity_data = json.loads(activity_json)
            activity = ActivityWrapper(activity_data)
        except json.JSONDecodeError:
            logger.error("Could not parse activity data as JSON: %s...", activity_json[:100])
            return
    else:
        activity = ActivityWrapper(activity_json)

    activity_id = activity.get("id")

    # Write to the focused SQLite database
    cursor.execute(
        """
        INSERT OR REPLACE INTO activities_focused
        (id, athlete, name, distance, moving_time, elapsed_time, total_elevation_gain,
        type, sport_type, start_date, commute, start_lat, start_lng, end_lat, end_lng,
        average_speed, max_speed, has_heartrate, average_heartrate, max_heartrate,
        elev_high, elev_low, calories, average_watts, kilojoules, average_cadence)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
        ?, ?)
        """,
        (
            activity.get("id"),
            safe_convert(safe_get(activity.get("athlete"), "id"), int),
            activity.get("name"),
            safe_convert(activity.get("distance"), float),
            safe_convert(activity.get("moving_time"), int),
            safe_convert(activity.get("elapsed_time"), int),
            safe_convert(activity.get("total_elevation_gain"), float),
            activity.get("type"),
            activity.get("sport_type"),
            activity.get("start_date"),
            safe_convert(activity.get("commute"), bool, False),
            safe_convert(safe_coords(activity.get("start_latlng"), 0), float),
            safe_convert(safe_coords(activity.get("start_latlng"), 1), float),
            safe_convert(safe_coords(activity.get("end_latlng"), 0), float),
            safe_convert(safe_coords(activity.get("end_latlng"), 1), float),
            safe_convert(activity.get("average_speed"), float),
            safe_convert(activity.get("max_speed"), float),
            safe_convert(activity.get("has_heartrate"), bool, False),
            safe_convert(activity.get("average_heartrate"), float),
            safe_convert(activity.get("max_heartrate"), float),
            safe_convert(activity.get("elev_high"), int),
            safe_convert(activity.get("elev_low"), int),
            safe_convert(activity.get("calories"), int),
            safe_convert(activity.get("average_watts"), float),
            safe_convert(activity.get("kilojoules"), float),
            safe_convert(activity.get("average_cadence"), float),
        ),
    )

    # Write to the laps SQLite database
    try:
        if isinstance(activity.get("laps"), str):
            laps_data = json.loads(activity.get("laps"))
        else:
            laps_data = activity.get("laps")

        if not laps_data:
            logger.warning("No laps data for activity %d", activity_id)
        else:
            for idx, lap in enumerate(laps_data):
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO laps
                    (id, activity_id, lap_index, name, distance, moving_time, elapsed_time,
                    start_date, start_date_local, total_elevation_gain, average_speed,
                    max_speed, average_heartrate, max_heartrate, average_cadence,
                    average_watts, device_watts)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        safe_convert(lap.get("id"), int),
                        activity_id,
                        idx + 1,
                        lap.get("name"),
                        safe_convert(lap.get("distance"), float),
                        safe_convert(lap.get("moving_time"), int),
                        safe_convert(lap.get("elapsed_time"), int),
                        lap.get("start_date"),
                        lap.get("start_date_local"),
                        safe_convert(lap.get("total_elevation_gain"), float),
                        safe_convert(lap.get("average_speed"), float),
                        safe_convert(lap.get("max_speed"), float),
                        safe_convert(lap.get("average_heartrate"), float),
                        safe_convert(lap.get("max_heartrate"), float),
                        safe_convert(lap.get("average_cadence"), float),
                        safe_convert(lap.get("average_watts"), float),
                        safe_convert(lap.get("device_watts"), bool, False),
                    ),
                )
    except json.JSONDecodeError:
        logger.exception("Error parsing laps for activity %d: %s", activity_id)

    # Write to the splits_standard SQLite database
    insert_splits(cursor, activity, activity_id, "standard")

    # Write to the splits_metric SQLite database
    insert_splits(cursor, activity, activity_id, "metric")
