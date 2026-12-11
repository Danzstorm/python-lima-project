"""Turn the raw CSV into a clean, typed DuckDB table."""

import os
from pathlib import Path

import duckdb

from pipeline.ingest import RAW_CSV

DB_PATH = Path(__file__).parent.parent / "data" / "earthquakes.duckdb"

CREATE_RAW = """
CREATE OR REPLACE TEMP TABLE raw AS
SELECT * FROM read_csv(?, header = true, all_varchar = true)
"""

# "reference_country" is the country named in the USGS place text. It tells us
# the nearest reference town, NOT on which side of a border the earthquake was.
CREATE_CLEAN = """
CREATE OR REPLACE TABLE earthquakes AS
SELECT
    id,
    CAST(time AS TIMESTAMPTZ) AT TIME ZONE 'UTC'          AS time_utc,
    CAST(time AS TIMESTAMPTZ) AT TIME ZONE 'America/Lima' AS time_lima,
    year(time_lima)           AS year,
    year(time_lima) // 10 * 10 AS decade,
    CAST(latitude AS DOUBLE)  AS latitude,
    CAST(longitude AS DOUBLE) AS longitude,
    CAST(depth AS DOUBLE)     AS depth_km,
    CAST(mag AS DOUBLE)       AS magnitude,
    CASE
        WHEN CAST(depth AS DOUBLE) < 70   THEN 'shallow'
        WHEN CAST(depth AS DOUBLE) <= 300 THEN 'intermediate'
        ELSE 'deep'
    END AS depth_class,
    place,
    CASE
        WHEN place ILIKE '%border region%' THEN 'Border region'
        ELSE coalesce(
            nullif(regexp_extract(place, 'Peru|Ecuador|Chile|Bolivia|Brazil|Colombia'), ''),
            'Other'
        )
    END AS reference_country
FROM raw
WHERE type = 'earthquake'
QUALIFY row_number() OVER (PARTITION BY id ORDER BY updated DESC) = 1
"""

# Each query counts the rows that break a rule. Zero means the rule holds.
QUALITY_CHECKS = {
    "missing values": """
        SELECT count(*) FROM earthquakes
        WHERE id IS NULL OR time_utc IS NULL OR latitude IS NULL
           OR longitude IS NULL OR depth_km IS NULL OR magnitude IS NULL""",
    "duplicated ids": "SELECT count(*) - count(DISTINCT id) FROM earthquakes",
    "magnitude out of range": """
        SELECT count(*) FROM earthquakes WHERE magnitude NOT BETWEEN 4 AND 10""",
    "location out of the search area": """
        SELECT count(*) FROM earthquakes
        WHERE latitude NOT BETWEEN -20 AND 1 OR longitude NOT BETWEEN -84 AND -68""",
    "depth out of range": """
        SELECT count(*) FROM earthquakes WHERE depth_km NOT BETWEEN -10 AND 800""",
    "empty table": "SELECT CASE WHEN count(*) = 0 THEN 1 ELSE 0 END FROM earthquakes",
}


def transform(con, csv_path):
    con.execute(CREATE_RAW, [str(csv_path)])
    con.execute(CREATE_CLEAN)


def check_quality(con):
    for name, sql in QUALITY_CHECKS.items():
        bad_rows = con.execute(sql).fetchone()[0]
        if bad_rows:
            raise ValueError(f"Quality check failed: {name} ({bad_rows} rows)")


def build(csv_path=RAW_CSV, db_path=DB_PATH):
    temp = db_path.with_suffix(".tmp")
    temp.unlink(missing_ok=True)
    with duckdb.connect(str(temp)) as con:
        transform(con, csv_path)
        check_quality(con)
        total = con.execute("SELECT count(*) FROM earthquakes").fetchone()[0]
    os.replace(temp, db_path)
    return total


def refresh():
    """Rebuild when the data or this file is newer, such as after a git pull."""
    newest = max(RAW_CSV.stat().st_mtime, Path(__file__).stat().st_mtime)
    if not DB_PATH.exists() or DB_PATH.stat().st_mtime < newest:
        build()


if __name__ == "__main__":
    print(f"{build():,} earthquakes saved to {DB_PATH}")
