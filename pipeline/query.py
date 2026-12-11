"""Safe door to the database: one read-only SELECT at a time."""

from threading import Timer

import duckdb

from pipeline.database import DB_PATH

MAX_ROWS = 30
TIMEOUT_SECONDS = 10

SAFE_CONFIG = {
    "enable_external_access": "false",  # no files, no internet
    "python_enable_replacements": "false",  # no access to Python variables
    "autoinstall_known_extensions": "false",
    "autoload_known_extensions": "false",
    "memory_limit": "512MB",
    "lock_configuration": "true",  # nobody can undo the lines above
}


def connect(db_path=DB_PATH):
    return duckdb.connect(str(db_path), read_only=True, config=SAFE_CONFIG)


def check_sql(con, sql):
    statements = con.extract_statements(sql)
    if len(statements) != 1:
        raise ValueError("Write exactly one SQL statement.")
    if statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Only SELECT queries are allowed.")


def run_query(sql, params=None, max_rows=MAX_ROWS, db_path=DB_PATH, timeout=TIMEOUT_SECONDS):
    """Return columns, rows and whether the result was cut at max_rows."""
    with connect(db_path) as con:
        check_sql(con, sql)
        timer = Timer(timeout, con.interrupt)
        timer.start()
        try:
            result = con.execute(sql, params)
            rows = result.fetchmany(max_rows + 1)
            columns = [column[0] for column in result.description]
        finally:
            timer.cancel()
            timer.join()
    return columns, rows[:max_rows], len(rows) > max_rows
