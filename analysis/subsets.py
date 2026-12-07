"""Part 4: explore a subset of samples (by default, melanoma PBMC baseline samples on miraclib)."""
import sqlite3

import pandas as pd

from analysis.filters import build_where

# The assignment's Part 4 subset. The dashboard starts here but can change any of them.
DEFAULT_FILTERS = {"condition": "melanoma", "treatment": "miraclib", "sample_type": "PBMC", "time": 0}

# Every Part 4 query starts from the filtered subset defined in this CTE.
SUBSET_CTE = """
WITH subset AS (
    SELECT s.sample_id, s.subject_id, sub.project_id, sub.response, sub.sex,
           s.sample_type, s.time_from_treatment_start
    FROM samples  AS s
    JOIN subjects AS sub ON sub.subject_id = s.subject_id
    {where}
)
"""

SAMPLES_SQL = """
SELECT sample_id AS sample, subject_id AS subject, project_id AS project,
       response, sex, sample_type, time_from_treatment_start AS time
FROM subset
ORDER BY sample_id
"""

# Project counts are samples; response and sex count each subject once.
SAMPLES_PER_PROJECT_SQL = """
SELECT project_id AS project, COUNT(*) AS n_samples
FROM subset
GROUP BY project_id
ORDER BY project_id
"""

SUBJECTS_PER_RESPONSE_SQL = """
SELECT CASE response WHEN 'yes' THEN 'responder' WHEN 'no' THEN 'non-responder'
                     ELSE 'no response data' END AS response,
       COUNT(DISTINCT subject_id) AS n_subjects
FROM subset
GROUP BY 1
ORDER BY 1 DESC
"""

SUBJECTS_PER_SEX_SQL = """
SELECT CASE sex WHEN 'M' THEN 'male' WHEN 'F' THEN 'female' ELSE 'unknown' END AS sex,
       COUNT(DISTINCT subject_id) AS n_subjects
FROM subset
GROUP BY 1
ORDER BY 1 DESC
"""


def run_subset_analysis(conn: sqlite3.Connection, filters: dict) -> dict[str, pd.DataFrame]:
    """The matching samples plus the three breakdowns Bob asked for."""
    where_sql, params = build_where(filters)
    cte = SUBSET_CTE.format(where=where_sql)

    def query(sql: str) -> pd.DataFrame:
        return pd.read_sql_query(cte + sql, conn, params=params)

    return {
        "samples": query(SAMPLES_SQL),
        "samples_per_project": query(SAMPLES_PER_PROJECT_SQL),
        "subjects_per_response": query(SUBJECTS_PER_RESPONSE_SQL),
        "subjects_per_sex": query(SUBJECTS_PER_SEX_SQL),
    }
