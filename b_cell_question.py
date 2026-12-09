"""Answer: "Considering melanoma males of all sample and treatment types, what is the
average number of B cells for responders at time=0?"

Usage:  python b_cell_question.py   (after `make pipeline`)

The average is computed twice: with SQL on cell_counts.db, and with pandas
directly on cell-count.csv as an independent check. Both must agree.
"""
import pandas as pd

from analysis.db import CSV_PATH, connect

# No sample_type or treatment filter: the question asks for all of them.
B_CELL_SQL = """
SELECT AVG(cc.count) AS average, COUNT(*) AS n_samples
FROM cell_counts AS cc
JOIN samples  AS s   ON s.sample_id    = cc.sample_id
JOIN subjects AS sub ON sub.subject_id = s.subject_id
WHERE cc.population = 'b_cell'
  AND sub.condition = 'melanoma'
  AND sub.sex = 'M'
  AND sub.response = 'yes'
  AND s.time_from_treatment_start = 0
"""


def b_cell_average_from_db(conn) -> tuple[float, int]:
    """Average B cell count and number of samples, from the database."""
    average, n_samples = conn.execute(B_CELL_SQL).fetchone()
    return average, n_samples


def b_cell_average_from_csv(raw: pd.DataFrame) -> tuple[float, int]:
    """The same answer computed straight from the CSV, without the database."""
    selected = raw[
        (raw["condition"] == "melanoma")
        & (raw["sex"] == "M")
        & (raw["response"] == "yes")
        & (raw["time_from_treatment_start"] == 0)
    ]
    return selected["b_cell"].mean(), len(selected)


def main() -> None:
    conn = connect(read_only=True)
    db_average, db_samples = b_cell_average_from_db(conn)
    conn.close()
    csv_average, csv_samples = b_cell_average_from_csv(pd.read_csv(CSV_PATH))

    print(f"Database: {db_average:.2f}  ({db_samples} samples)")
    print(f"CSV:      {csv_average:.2f}  ({csv_samples} samples)")
    if round(db_average, 2) != round(csv_average, 2) or db_samples != csv_samples:
        raise SystemExit("The database and the CSV disagree.")
    print(f"Answer:   {db_average:.2f}")


if __name__ == "__main__":
    main()
