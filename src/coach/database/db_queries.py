"""Database processing utilites."""


def activity_exists(conn, activity_id):
    """Check if an activity with the given ID already exists in the database."""
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM activities WHERE id = ?", (activity_id,))
    return cursor.fetchone() is not None


def query_database(conn, sql_query):
    """Query the SQLite database for user data."""
    cursor = conn.cursor()
    cursor.execute(sql_query)
    return cursor.fetchall()


def describe_database(conn):
    """Output schema of database for use by AI tool."""
    try:
        cursor = conn.cursor()

        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()

        schema = {}
        for table in tables:
            table_name = table[0]
            cursor.execute(f"PRAGMA table_info({table_name});")
            columns = cursor.fetchall()
            schema[table_name] = [{"name": col[1], "type": col[2]} for col in columns]

        return schema
    except Exception as e:
        return f"Error describing database: {e}"
