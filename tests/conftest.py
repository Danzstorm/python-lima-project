import pytest

from pipeline import database


@pytest.fixture(scope="session", autouse=True)
def built_database():
    if not database.DB_PATH.exists():
        database.build()
