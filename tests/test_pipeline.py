import csv
from datetime import datetime

import duckdb
import pytest

from pipeline import database, ingest

COLUMNS = ["id", "time", "updated", "latitude", "longitude", "depth", "mag", "place", "type"]


def quake(**changes):
    row = {
        "id": "a1",
        "time": "2020-01-01T03:00:00.000Z",
        "updated": "2020-01-02T00:00:00.000Z",
        "latitude": "-12",
        "longitude": "-77",
        "depth": "30",
        "mag": "5.1",
        "place": "10 km W of Lima, Peru",
        "type": "earthquake",
    }
    return row | changes


def load(tmp_path, *rows):
    path = tmp_path / "raw.csv"
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    con = duckdb.connect()
    database.transform(con, path)
    return con


def test_transform_dedupes_filters_and_converts_time(tmp_path):
    con = load(
        tmp_path,
        quake(mag="5.0"),
        quake(mag="5.2", updated="2021-01-01T00:00:00.000Z"),
        quake(id="b2", type="quarry blast"),
    )
    rows = con.execute("SELECT id, magnitude, time_utc, time_lima FROM earthquakes").fetchall()
    assert rows == [("a1", 5.2, datetime(2020, 1, 1, 3), datetime(2019, 12, 31, 22))]
    database.check_quality(con)


@pytest.mark.parametrize(
    "depth, expected",
    [("69.9", "shallow"), ("70", "intermediate"), ("300", "intermediate"), ("300.1", "deep")],
)
def test_depth_class(tmp_path, depth, expected):
    con = load(tmp_path, quake(depth=depth))
    assert con.execute("SELECT depth_class FROM earthquakes").fetchone()[0] == expected


@pytest.mark.parametrize(
    "place, expected",
    [
        ("10 km W of Lima, Peru", "Peru"),
        ("near the coast of Ecuador", "Ecuador"),
        ("Peru-Ecuador border region", "Border region"),
        ("southeast central Pacific Ocean", "Other"),
        ("", "Other"),
    ],
)
def test_reference_country(tmp_path, place, expected):
    con = load(tmp_path, quake(place=place))
    assert con.execute("SELECT reference_country FROM earthquakes").fetchone()[0] == expected


@pytest.mark.parametrize(
    "changes", [{"mag": "12"}, {"mag": ""}, {"latitude": "40"}, {"depth": "9000"}, {"type": "x"}]
)
def test_quality_checks_fail_loudly(tmp_path, changes):
    with pytest.raises(ValueError, match="Quality check failed"):
        database.check_quality(load(tmp_path, quake(**changes)))


def test_failed_download_keeps_previous_snapshot(tmp_path):
    path = tmp_path / "earthquakes.csv"
    path.write_text("previous")
    with pytest.raises(ValueError):
        ingest.save([quake()], path)
    assert path.read_text() == "previous"


def test_failed_build_keeps_previous_database(tmp_path):
    path = tmp_path / "earthquakes.duckdb"
    path.write_text("previous")
    load(tmp_path, quake(mag="12"))
    with pytest.raises(ValueError):
        database.build(tmp_path / "raw.csv", path)
    assert path.read_text() == "previous"
