"""Part 1: create the SQLite database and load cell-count.csv into it.

Usage:  python load_data.py

Creates cell_counts.db in the repository root. The database is rebuilt from
scratch on every run, so running the script twice gives the same result.

Every table is STRICT: SQLite then refuses a value of the wrong type (such as
the text "abc" in an INTEGER column) instead of storing it anyway.
"""
import sqlite3
from pathlib import Path

import pandas as pd

from analysis.db import CSV_PATH, DB_PATH

# The cell population columns in cell-count.csv, in the order they appear.
POPULATIONS = ["b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte"]

SCHEMA = """
-- One row per project.
CREATE TABLE projects (
    project_id  TEXT PRIMARY KEY
) STRICT;

-- One row per patient. Everything here is fixed for a patient
-- (it does not change between their samples).
CREATE TABLE subjects (
    subject_id  TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL REFERENCES projects (project_id),
    condition   TEXT NOT NULL,
    age         INTEGER NOT NULL CHECK (age >= 0),
    sex         TEXT NOT NULL CHECK (sex IN ('M', 'F')),
    treatment   TEXT NOT NULL,
    response    TEXT CHECK (response IN ('yes', 'no'))  -- the only optional column: NULL for untreated subjects
) STRICT;

-- One row per biological sample taken from a subject.
CREATE TABLE samples (
    sample_id                  TEXT PRIMARY KEY,
    subject_id                 TEXT NOT NULL REFERENCES subjects (subject_id),
    sample_type                TEXT NOT NULL,
    time_from_treatment_start  INTEGER NOT NULL CHECK (time_from_treatment_start >= 0)
) STRICT;

-- The immune cell populations that are measured. Adding a new population
-- is one new row here; no other table changes.
CREATE TABLE populations (
    population     TEXT PRIMARY KEY,
    display_order  INTEGER NOT NULL
) STRICT;

-- One row per (sample, cell population).
CREATE TABLE cell_counts (
    sample_id   TEXT NOT NULL REFERENCES samples (sample_id),
    population  TEXT NOT NULL REFERENCES populations (population),
    count       INTEGER NOT NULL CHECK (count >= 0),
    PRIMARY KEY (sample_id, population)
) STRICT;

-- Indexes for the columns the analyses filter and join on.
CREATE INDEX idx_subjects_project ON subjects (project_id);
CREATE INDEX idx_subjects_cohort  ON subjects (condition, treatment);
CREATE INDEX idx_samples_subject  ON samples (subject_id);
CREATE INDEX idx_samples_type_time ON samples (sample_type, time_from_treatment_start);

-- Part 2 relative frequencies, defined once and reused by every analysis.
CREATE VIEW cell_frequencies AS
SELECT
    sample_id                                                     AS sample,
    SUM(count) OVER (PARTITION BY sample_id)                      AS total_count,
    population,
    count,
    100.0 * count / SUM(count) OVER (PARTITION BY sample_id)      AS percentage
FROM cell_counts;
"""

SUBJECT_COLUMNS = ["subject", "project", "condition", "age", "sex", "treatment", "response"]
SAMPLE_COLUMNS = ["sample", "subject", "sample_type", "time_from_treatment_start"]
TABLES = ["projects", "subjects", "samples", "populations", "cell_counts"]

# Columns that must hold whole numbers.
INTEGER_COLUMNS = ["age", "time_from_treatment_start", *POPULATIONS]


def to_rows(df: pd.DataFrame) -> list[list]:
    """Convert a DataFrame to plain Python rows, with missing values as None (SQL NULL)."""
    return df.astype(object).where(df.notna(), None).values.tolist()


def check_integers(raw: pd.DataFrame) -> pd.DataFrame:
    """Make sure every INTEGER_COLUMNS value is a whole number, and store it as one.

    pandas reads a column containing "abc" or "12.5" as text or decimals. Stop
    with an error that names the column and samples instead of loading it.
    Blank cells are left for the database's NOT NULL rules to reject.
    """
    raw = raw.copy()
    for column in INTEGER_COLUMNS:
        numbers = pd.to_numeric(raw[column], errors="coerce")
        not_a_number = raw[column].notna() & numbers.isna()  # e.g. "abc"
        not_whole = numbers.notna() & (numbers % 1 != 0)  # e.g. 12.5
        bad = not_a_number | not_whole
        if bad.any():
            examples = raw.loc[bad, ["sample", column]].head(5).values.tolist()
            raise ValueError(
                f"Column '{column}' must contain whole numbers. "
                f"{int(bad.sum())} bad value(s), e.g. (sample, value): {examples}"
            )
        raw[column] = numbers.astype("Int64")  # whole numbers; blanks stay missing
    return raw


def build_tables(raw: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Split the wide CSV into one DataFrame per database table."""
    raw = check_integers(raw)

    # Each subject must have the same metadata on every one of their rows.
    per_subject = raw.groupby("subject")[SUBJECT_COLUMNS[1:]].nunique(dropna=False)
    inconsistent = per_subject[(per_subject > 1).any(axis=1)]
    if not inconsistent.empty:
        raise ValueError(f"Subjects with conflicting metadata: {list(inconsistent.index)}")

    if raw["sample"].duplicated().any():
        raise ValueError("Duplicate sample ids found in the CSV.")

    return {
        "projects": raw[["project"]].drop_duplicates(),
        "subjects": raw[SUBJECT_COLUMNS].drop_duplicates("subject"),
        "samples": raw[SAMPLE_COLUMNS],
        "populations": pd.DataFrame({"population": POPULATIONS, "display_order": range(len(POPULATIONS))}),
        # Wide (one column per population) -> long (one row per sample + population).
        "cell_counts": raw.melt(
            id_vars="sample", value_vars=POPULATIONS, var_name="population", value_name="count"
        ),
    }


def load_database(csv_path: Path = CSV_PATH, db_path: Path = DB_PATH) -> dict[str, int]:
    """Build the database at db_path from csv_path. Returns the row count of each table.

    The new database is built in a temporary file first and only replaces the
    existing one once it has loaded completely. If anything fails, the existing
    database is left untouched.
    """
    tables = build_tables(pd.read_csv(csv_path))

    db_path = Path(db_path)
    temp_path = db_path.with_name(db_path.name + ".tmp")
    temp_path.unlink(missing_ok=True)  # leftover from an earlier failed run

    conn = sqlite3.connect(temp_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        with conn:  # one transaction: either everything loads or nothing does
            for name in TABLES:
                rows = to_rows(tables[name])
                placeholders = ", ".join("?" * len(tables[name].columns))
                conn.executemany(f"INSERT INTO {name} VALUES ({placeholders})", rows)
        counts = {name: conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0] for name in TABLES}
        conn.close()
    except Exception:
        conn.close()
        temp_path.unlink(missing_ok=True)
        raise

    temp_path.replace(db_path)  # swap the finished database into place in one step
    return counts


def main() -> None:
    counts = load_database()
    print(f"Created {DB_PATH.name}")
    for table, n in counts.items():
        print(f"  {table:<12} {n:>7,} rows")


if __name__ == "__main__":
    main()
