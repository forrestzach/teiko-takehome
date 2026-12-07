"""Part 2: relative frequency of each cell population in each sample."""
import sqlite3

import pandas as pd

from analysis.filters import build_where

# The percentage maths lives in the `cell_frequencies` view (see load_data.py).
# The joins add sample/subject details so the table can be filtered by them.
FREQUENCY_FROM = """
FROM cell_frequencies AS f
JOIN samples     AS s   ON s.sample_id    = f.sample
JOIN subjects    AS sub ON sub.subject_id = s.subject_id
JOIN populations AS p   ON p.population   = f.population
"""


def get_frequency_table(
    conn: sqlite3.Connection,
    filters: dict | None = None,
    limit: int | None = None,
    offset: int = 0,
) -> pd.DataFrame:
    """Columns: sample, total_count, population, count, percentage.

    One row per (sample, population), sorted by sample and then population.
    With no filters and no limit this is the full Part 2 summary table.
    """
    where_sql, params = build_where(filters or {})
    sql = f"""
        SELECT f.sample, f.total_count, f.population, f.count, f.percentage
        {FREQUENCY_FROM}
        {where_sql}
        ORDER BY f.sample, p.display_order
        LIMIT ? OFFSET ?
    """
    page_limit = -1 if limit is None else limit  # LIMIT -1 means "no limit" in SQLite
    return pd.read_sql_query(sql, conn, params=[*params, page_limit, offset])


def count_frequency_rows(conn: sqlite3.Connection, filters: dict | None = None) -> int:
    """How many rows of the summary table match the filters (used for paging)."""
    where_sql, params = build_where(filters or {})
    (total,) = conn.execute(f"SELECT COUNT(*) {FREQUENCY_FROM} {where_sql}", params).fetchone()
    return total
