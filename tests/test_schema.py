"""Part 1: the schema loads the CSV completely and correctly, and rejects bad data."""
import sqlite3

import pandas as pd
import pytest

from analysis.db import CSV_PATH
from load_data import POPULATIONS, load_database

META_SQL = """
SELECT sub.project_id AS project, s.subject_id AS subject, sub.condition, sub.age, sub.sex,
       sub.treatment, sub.response, s.sample_id AS sample, s.sample_type,
       s.time_from_treatment_start
FROM samples AS s
JOIN subjects AS sub ON sub.subject_id = s.subject_id
"""


def as_plain_values(df: pd.DataFrame) -> pd.DataFrame:
    """Same values, plain Python types, missing values as None: so two frames compare by value only."""
    df = df.sort_values("sample").reset_index(drop=True)
    return df.astype(object).where(df.notna(), None)


def test_round_trip_reproduces_the_csv(conn, raw):
    """Rebuilding the wide CSV from the database gives back every row and value exactly."""
    meta = pd.read_sql_query(META_SQL, conn)
    counts = pd.read_sql_query("SELECT sample_id AS sample, population, count FROM cell_counts", conn)
    wide_counts = counts.pivot(index="sample", columns="population", values="count").reset_index()
    rebuilt = meta.merge(wide_counts, on="sample")[list(raw.columns)]

    assert len(rebuilt) == len(raw)
    pd.testing.assert_frame_equal(as_plain_values(rebuilt), as_plain_values(raw))


def test_row_counts(conn, raw):
    def count(table):
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

    assert count("projects") == raw["project"].nunique() == 3
    assert count("subjects") == raw["subject"].nunique() == 3500
    assert count("samples") == len(raw) == 10500
    assert count("populations") == len(POPULATIONS) == 5
    assert count("cell_counts") == len(raw) * len(POPULATIONS) == 52500


def test_no_broken_links(conn):
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_foreign_keys_are_switched_on(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


@pytest.mark.parametrize(
    "bad_insert, rule",
    [
        # duplicate sample id
        ("INSERT INTO samples VALUES ('sample00000', 'sbj000', 'PBMC', 0)", "UNIQUE"),
        # sample for a subject that doesn't exist
        ("INSERT INTO samples VALUES ('sample_new', 'no_such_subject', 'PBMC', 0)", "FOREIGN KEY"),
        # count for a population that doesn't exist
        ("INSERT INTO cell_counts VALUES ('sample00000', 'no_such_cell', 5)", "FOREIGN KEY"),
        # invalid sex
        ("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', 50, 'X', 'miraclib', 'yes')", "CHECK"),
        # invalid response
        ("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', 50, 'M', 'miraclib', 'maybe')", "CHECK"),
    ],
)
def test_schema_rejects_bad_data(conn, bad_insert, rule):
    with pytest.raises(sqlite3.IntegrityError, match=rule):
        conn.execute(bad_insert)


def test_schema_rejects_negative_counts(conn):
    # A valid new sample first, so the only problem left is the negative count.
    conn.execute("INSERT INTO samples VALUES ('sample_new', 'sbj000', 'PBMC', 0)")
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        conn.execute("INSERT INTO cell_counts VALUES ('sample_new', 'b_cell', -1)")


def test_loading_twice_gives_the_same_database(tmp_path):
    path = tmp_path / "twice.db"
    first = load_database(CSV_PATH, path)
    second = load_database(CSV_PATH, path)
    assert first == second


def test_loader_refuses_conflicting_subject_metadata(tmp_path, raw):
    broken = raw.copy()
    broken.loc[1, "sex"] = "F" if broken.loc[0, "sex"] == "M" else "M"  # same subject as row 0
    csv = tmp_path / "broken.csv"
    broken.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="conflicting metadata"):
        load_database(csv, tmp_path / "broken.db")
