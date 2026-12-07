"""Shared test fixtures.

Tests build their own database from cell-count.csv in a temporary folder, so
they never touch (or depend on) the cell_counts.db made by `make pipeline`.
Expected answers are computed straight from the CSV with pandas, as an
independent check of the SQL.
"""
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from analysis.db import CSV_PATH, connect
from load_data import POPULATIONS, load_database


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    load_database(CSV_PATH, path)
    return path


@pytest.fixture
def conn(db_path):
    connection = connect(db_path)
    yield connection
    connection.rollback()  # undo anything a test tried to change
    connection.close()


@pytest.fixture(scope="session")
def raw():
    """The original CSV, one row per sample."""
    return pd.read_csv(CSV_PATH)


@pytest.fixture(scope="session")
def raw_percentages(raw):
    """The CSV with each population converted to a percentage of its sample's total."""
    df = raw.copy()
    df["total_count"] = df[POPULATIONS].sum(axis=1)
    df[POPULATIONS] = df[POPULATIONS].div(df["total_count"], axis=0) * 100
    return df


@pytest.fixture
def client(db_path):
    """A test client for the dashboard API, pointed at the test database."""
    from api.main import app, get_db

    def test_db():
        connection = connect(db_path, read_only=True)
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()
