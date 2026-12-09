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
        # missing sex
        ("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', 50, NULL, 'miraclib', 'yes')", "NOT NULL"),
        # missing age
        ("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', NULL, 'M', 'miraclib', 'yes')", "NOT NULL"),
        # negative age
        ("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', -1, 'M', 'miraclib', 'yes')", "CHECK"),
        # missing time point
        ("INSERT INTO samples VALUES ('sample_new', 'sbj000', 'PBMC', NULL)", "NOT NULL"),
        # negative time point
        ("INSERT INTO samples VALUES ('sample_new', 'sbj000', 'PBMC', -7)", "CHECK"),
    ],
)
def test_schema_rejects_bad_data(conn, bad_insert, rule):
    with pytest.raises(sqlite3.IntegrityError, match=rule):
        conn.execute(bad_insert)


def test_untreated_subjects_may_have_no_response(conn):
    # response is the one optional column, on purpose.
    conn.execute("INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'healthy', 50, 'F', 'none', NULL)")


def test_schema_rejects_negative_counts(conn):
    # A valid new sample first, so the only problem left is the negative count.
    conn.execute("INSERT INTO samples VALUES ('sample_new', 'sbj000', 'PBMC', 0)")
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        conn.execute("INSERT INTO cell_counts VALUES ('sample_new', 'b_cell', -1)")


@pytest.mark.parametrize(
    "bad_insert",
    [
        "INSERT INTO cell_counts VALUES ('sample_new', 'b_cell', 'abc')",
        "INSERT INTO cell_counts VALUES ('sample_new', 'b_cell', 12.5)",
        "INSERT INTO subjects VALUES ('sbj_new', 'prj1', 'melanoma', 'old', 'M', 'miraclib', 'yes')",
    ],
)
def test_strict_tables_reject_wrong_types(conn, bad_insert):
    # Without STRICT, SQLite would store 'abc' as text and later sum it as 0.
    conn.execute("INSERT INTO samples VALUES ('sample_new', 'sbj000', 'PBMC', 0)")
    with pytest.raises(sqlite3.IntegrityError, match="cannot store"):
        conn.execute(bad_insert)


@pytest.mark.parametrize(
    "column, bad_value",
    [
        ("b_cell", "abc"),
        ("cd4_t_cell", "12.5"),
        ("age", "unknown"),
        ("time_from_treatment_start", "day 7"),
    ],
)
def test_loader_refuses_values_that_are_not_whole_numbers(tmp_path, raw, column, bad_value):
    db = tmp_path / "keep.db"
    good_counts = load_database(CSV_PATH, db)

    broken = raw.copy()
    broken[column] = broken[column].astype(object)
    broken.loc[broken["subject"] == "sbj000", column] = bad_value
    csv = tmp_path / "broken.csv"
    broken.to_csv(csv, index=False)

    with pytest.raises(ValueError, match=f"Column '{column}' must contain whole numbers"):
        load_database(csv, db)

    # The existing database is untouched.
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM cell_counts").fetchone()[0] == good_counts["cell_counts"]
    conn.close()


def test_loading_twice_gives_the_same_database(tmp_path):
    path = tmp_path / "twice.db"
    first = load_database(CSV_PATH, path)
    second = load_database(CSV_PATH, path)
    assert first == second


@pytest.mark.parametrize(
    "column, bad_value, error",
    [
        ("b_cell", -5, "CHECK"),  # breaks a rule while rows are being inserted
        ("sex", None, "NOT NULL"),  # a blank cell in the CSV
    ],
)
def test_failed_reload_keeps_the_existing_database(tmp_path, raw, column, bad_value, error):
    db = tmp_path / "keep.db"
    good_counts = load_database(CSV_PATH, db)

    broken = raw.copy()
    broken[column] = broken[column].astype(object)
    broken.loc[broken["subject"] == "sbj000", column] = bad_value  # every row of one subject
    csv = tmp_path / "broken.csv"
    broken.to_csv(csv, index=False)

    with pytest.raises(sqlite3.IntegrityError, match=error):
        load_database(csv, db)

    # The old database is still there and complete, and no temporary file is left behind.
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM cell_counts").fetchone()[0] == good_counts["cell_counts"]
    conn.close()
    assert not (tmp_path / "keep.db.tmp").exists()


def test_loader_refuses_conflicting_subject_metadata(tmp_path, raw):
    broken = raw.copy()
    broken.loc[1, "sex"] = "F" if broken.loc[0, "sex"] == "M" else "M"  # same subject as row 0
    csv = tmp_path / "broken.csv"
    broken.to_csv(csv, index=False)
    with pytest.raises(ValueError, match="conflicting metadata"):
        load_database(csv, tmp_path / "broken.db")
