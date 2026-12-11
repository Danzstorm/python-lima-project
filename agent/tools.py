"""The four tools of the agent. The model asks for them; Python runs them."""

import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from http.client import HTTPException
from typing import Literal
from urllib.parse import urlencode

import duckdb
from langchain.tools import tool

from pipeline.ingest import API_URL, SEARCH, download
from pipeline.query import run_query

MAX_RESULT_CHARS = 2000
MAX_CHART_ROWS = 200
MAX_LIVE_ROWS = 20
LIMA_TIME = timezone(timedelta(hours=-5))

CITIES = {
    "arequipa": (-16.40, -71.54),
    "ayacucho": (-13.16, -74.22),
    "cajamarca": (-7.16, -78.51),
    "chiclayo": (-6.77, -79.84),
    "chimbote": (-9.07, -78.59),
    "cusco": (-13.53, -71.97),
    "huancayo": (-12.07, -75.21),
    "huaraz": (-9.53, -77.53),
    "ica": (-14.07, -75.73),
    "iquitos": (-3.75, -73.25),
    "lima": (-12.05, -77.04),
    "moquegua": (-17.19, -70.93),
    "piura": (-5.19, -80.63),
    "pucallpa": (-8.38, -74.55),
    "puno": (-15.84, -70.02),
    "tacna": (-18.01, -70.25),
    "trujillo": (-8.11, -79.03),
    "tumbes": (-3.57, -80.45),
}

# Haversine formula: distance in km over a sphere with the radius of the Earth.
DISTANCE_KM = """
2 * 6371 * asin(sqrt(
    pow(sin(radians(latitude - $lat) / 2), 2)
    + cos(radians($lat)) * cos(radians(latitude))
    * pow(sin(radians(longitude - $lon) / 2), 2)
))"""


def to_text(columns, rows, truncated=False):
    lines = [" | ".join(str(value) for value in row) for row in [columns, *rows]]
    text = "\n".join(lines)
    if truncated or len(text) > MAX_RESULT_CHARS:
        return text[:MAX_RESULT_CHARS] + "\n(RESULT CUT: use GROUP BY or LIMIT)"
    return text


@tool
def query_catalog(sql: str) -> str:
    """Run one DuckDB SELECT on the historical earthquakes table."""
    try:
        return to_text(*run_query(sql))
    except (ValueError, duckdb.Error) as error:
        return f"ERROR: {error}"[:MAX_RESULT_CHARS]


@tool
def recent_earthquakes(days: int, min_magnitude: float) -> str:
    """Live earthquakes of the last 1 to 30 days. min_magnitude from 2.5 to 9."""
    if not 1 <= days <= 30 or not 2.5 <= min_magnitude <= 9:
        return "ERROR: days must be 1-30 and min_magnitude 2.5-9."

    start = datetime.now(timezone.utc) - timedelta(days=days)
    live = {
        "starttime": start.strftime("%Y-%m-%dT%H:%M:%S"),
        "minmagnitude": min_magnitude,
        "orderby": "time",
        "limit": MAX_LIVE_ROWS,
    }
    try:
        quakes = download(f"{API_URL}?{urlencode(SEARCH | live)}", timeout=10)
    except (OSError, HTTPException):
        return "ERROR: the live USGS service is not available. Say so; do not use older data instead."

    rows = []
    for quake in quakes:
        when = datetime.fromisoformat(quake["time"]).astimezone(LIMA_TIME)
        rows.append((f"{when:%Y-%m-%d %H:%M}", quake["mag"], quake["depth"], quake["place"]))
    if not rows:
        return "No earthquakes found."
    return to_text(["lima_time", "magnitude", "depth_km", "place"], rows, len(rows) == MAX_LIVE_ROWS)


@tool
def earthquakes_near(city: str, radius_km: float, min_magnitude: float) -> str:
    """Historical earthquakes near a Peruvian city: total and the 10 strongest. Radius 1-1000 km."""
    plain = unicodedata.normalize("NFD", city.strip().lower())
    name = "".join(letter for letter in plain if not unicodedata.combining(letter))
    if name not in CITIES:
        return f"ERROR: unknown city. Valid cities: {', '.join(CITIES)}."
    if not 1 <= radius_km <= 1000 or not 4 <= min_magnitude <= 9:
        return "ERROR: radius_km must be 1-1000 and min_magnitude 4-9."

    sql = f"""
        SELECT count(*) OVER () AS total, time_lima, magnitude, depth_km,
               round({DISTANCE_KM}) AS distance_km, place
        FROM earthquakes
        WHERE {DISTANCE_KM} <= $radius AND magnitude >= $magnitude
        ORDER BY magnitude DESC
        LIMIT 10"""
    lat, lon = CITIES[name]
    params = {"lat": lat, "lon": lon, "radius": radius_km, "magnitude": min_magnitude}
    try:
        columns, rows, _ = run_query(sql, params)
    except duckdb.Error as error:
        return f"ERROR: {error}"
    return to_text(columns, rows) if rows else "No earthquakes found."


@tool(response_format="content_and_artifact")
def make_chart(sql: str, kind: Literal["bar", "line", "scatter"], x: str, y: str, title: str):
    """Draw a chart from a SELECT. x and y are column names of the result; y must be numeric."""
    try:
        columns, rows, truncated = run_query(sql, max_rows=MAX_CHART_ROWS)
    except (ValueError, duckdb.Error) as error:
        return f"ERROR: {error}"[:MAX_RESULT_CHARS], None

    if x not in columns or y not in columns:
        return f"ERROR: x and y must be one of: {', '.join(columns)}.", None
    if not rows or truncated:
        return f"ERROR: the query must return 1 to {MAX_CHART_ROWS} rows.", None

    xs = [row[columns.index(x)] for row in rows]
    ys = [row[columns.index(y)] for row in rows]
    if not all(isinstance(value, (int, float, Decimal)) for value in ys):
        return "ERROR: y must be a numeric column without empty values.", None
    chart = {"kind": kind, "title": title, "x": x, "y": y, "xs": xs, "ys": [float(v) for v in ys]}
    return f"Chart shown to the user with {len(rows)} points.", chart


TOOLS = [query_catalog, recent_earthquakes, earthquakes_near, make_chart]
