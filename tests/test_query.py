import duckdb
import pytest

from pipeline.query import MAX_ROWS, run_query


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("CREATE TABLE earthquakes AS SELECT range AS id FROM range(500)")
    return path


@pytest.mark.parametrize(
    "sql",
    ["SELECT count(*) FROM earthquakes", "WITH t AS (SELECT * FROM earthquakes) SELECT count(*) FROM t"],
)
def test_valid_queries(db, sql):
    _, rows, truncated = run_query(sql, db_path=db)
    assert rows == [(500,)]
    assert not truncated


def test_long_results_are_cut(db):
    columns, rows, truncated = run_query("SELECT id FROM earthquakes", db_path=db)
    assert columns == ["id"]
    assert len(rows) == MAX_ROWS
    assert truncated


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "DROP TABLE earthquakes",
        "DELETE FROM earthquakes",
        "WITH t AS (SELECT 1) INSERT INTO earthquakes SELECT * FROM t",
        "SELECT 1; DROP TABLE earthquakes",
        "SELECT 1; SELECT 2",
        "COPY earthquakes TO '{file}'",
        "ATTACH '{file}'",
        "PRAGMA database_list",
        "SET enable_external_access = true",
        "RESET ALL",
        "INSTALL httpfs",
        "SELECT * FROM read_csv('{file}')",
        "SELECT * FROM read_text('{file}')",
        "SELECT * FROM glob('{file}')",
        "SELECT * FROM '{file}'",
        "SELECT * FROM read_text('https://example.com')",
    ],
)
def test_attacks_are_rejected(db, tmp_path, sql):
    secret = tmp_path / "secret.csv"
    secret.write_text("a\n1\n")
    with pytest.raises((ValueError, duckdb.Error)):
        run_query(sql.format(file=secret.as_posix()), db_path=db)
    assert secret.read_text() == "a\n1\n"
    assert run_query("SELECT count(*) FROM earthquakes", db_path=db)[1] == [(500,)]


def test_runaway_query_is_stopped(db):
    sql = "SELECT count(*) FROM range(100000000) a, range(100000000) b WHERE a.range * b.range % 7 = 3"
    with pytest.raises(duckdb.InterruptException):
        run_query(sql, db_path=db, timeout=0.5)
