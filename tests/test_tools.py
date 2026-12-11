from urllib.error import URLError

import duckdb
import pytest

from agent import tools
from agent.tools import CITIES, DISTANCE_KM, earthquakes_near, make_chart, query_catalog, recent_earthquakes


def chart(**changes):
    args = {"sql": "SELECT 1 AS a, 2 AS b", "kind": "bar", "x": "a", "y": "b", "title": "T"}
    message = {"name": "make_chart", "args": args | changes, "id": "1", "type": "tool_call"}
    result = make_chart.invoke(message)
    return result.content, result.artifact


def test_query_catalog():
    assert query_catalog.invoke({"sql": "SELECT 1 AS a"}) == "a\n1"
    assert query_catalog.invoke({"sql": "DROP TABLE earthquakes"}).startswith("ERROR")


def test_query_catalog_cuts_long_results():
    text = query_catalog.invoke({"sql": "SELECT * FROM earthquakes"})
    assert "RESULT CUT" in text
    assert len(text) < tools.MAX_RESULT_CHARS + 100


def test_recent_earthquakes(monkeypatch):
    quake = {"time": "2026-01-01T03:00:00.000Z", "mag": "5", "depth": "10", "place": "Lima, Peru"}
    urls = []
    monkeypatch.setattr(tools, "download", lambda url, timeout: urls.append(url) or [quake])
    text = recent_earthquakes.invoke({"days": 7, "min_magnitude": 4.5})
    assert "2025-12-31 22:00 | 5 | 10 | Lima, Peru" in text  # converted to Lima time
    assert "minmagnitude=4.5" in urls[0] and "minlatitude=-20" in urls[0]


@pytest.mark.parametrize("error", [URLError("offline"), TimeoutError()])
def test_recent_earthquakes_offline(monkeypatch, error):
    def fail(url, timeout):
        raise error

    monkeypatch.setattr(tools, "download", fail)
    assert "not available" in recent_earthquakes.invoke({"days": 7, "min_magnitude": 4})


@pytest.mark.parametrize("days, magnitude", [(0, 4), (31, 4), (7, 1), (7, 10)])
def test_recent_earthquakes_limits(monkeypatch, days, magnitude):
    monkeypatch.setattr(tools, "download", lambda *args, **kwargs: pytest.fail("must not download"))
    text = recent_earthquakes.invoke({"days": days, "min_magnitude": magnitude})
    assert text.startswith("ERROR")


def distance(origin, target):
    sql = f"SELECT {DISTANCE_KM} FROM (SELECT $lat2 AS latitude, $lon2 AS longitude)"
    params = dict(zip(["lat", "lon", "lat2", "lon2"], [*origin, *target]))
    return duckdb.connect().execute(sql, params).fetchone()[0]


def test_haversine():
    assert distance((0, 0), (0, 0)) == 0
    assert distance((0, 0), (1, 0)) == pytest.approx(111.19, abs=0.01)  # one degree
    assert distance(CITIES["lima"], CITIES["arequipa"]) == pytest.approx(766, abs=5)


def test_earthquakes_near():
    text = earthquakes_near.invoke({"city": " LIMA ", "radius_km": 150, "min_magnitude": 6})
    rows = [line.split(" | ") for line in text.splitlines()[1:]]
    assert rows
    assert all(float(row[2]) >= 6 and float(row[4]) <= 150 for row in rows)


def test_earthquakes_near_errors():
    unknown = earthquakes_near.invoke({"city": "Gotham", "radius_km": 100, "min_magnitude": 5})
    assert "unknown city" in unknown and "lima" in unknown
    too_far = earthquakes_near.invoke({"city": "Lima", "radius_km": 5000, "min_magnitude": 5})
    assert too_far.startswith("ERROR")


def test_make_chart():
    text, artifact = chart()
    assert "1 points" in text
    assert artifact == {"kind": "bar", "title": "T", "x": "a", "y": "b", "xs": [1], "ys": [2.0]}


@pytest.mark.parametrize(
    "changes",
    [
        {"sql": "DROP TABLE earthquakes"},
        {"sql": "SELECT * FROM read_text('README.md')"},
        {"x": "nope"},
        {"sql": "SELECT 1 AS a, 'text' AS b"},
        {"sql": "SELECT 1 AS a, NULL AS b"},
        {"sql": "SELECT 1 AS a, 2 AS b WHERE false"},
        {"sql": "SELECT range AS a, range AS b FROM range(1000)"},
    ],
)
def test_make_chart_errors(changes):
    text, artifact = chart(**changes)
    assert text.startswith("ERROR")
    assert artifact is None
