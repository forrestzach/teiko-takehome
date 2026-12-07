"""Turn filter choices (from the dashboard or the pipeline) into a safe SQL WHERE clause.

Queries that use these filters join the tables with these short names:
    s   = samples
    sub = subjects
    f   = cell_frequencies   (only in queries about cell populations)
"""
import sqlite3

# Every filter that can be applied, and the SQL condition it adds.
# Only these names are accepted, and values are always passed as `?`
# parameters, so a request can never change the SQL itself.
FILTERS = {
    "project": "sub.project_id = ?",
    "condition": "sub.condition = ?",
    "treatment": "sub.treatment = ?",
    "sex": "sub.sex = ?",
    "response": "sub.response = ?",
    "sample_type": "s.sample_type = ?",
    "time": "s.time_from_treatment_start = ?",
    "population": "f.population = ?",
    "search": "f.sample LIKE '%' || ? || '%'",  # partial match on the sample id
}


def build_where(filters: dict, fixed_conditions: tuple[str, ...] = ()) -> tuple[str, list]:
    """Return (where_sql, params) for the filters that have a value.

    A filter that is missing, None or "" means "All": it adds no condition.
    fixed_conditions are extra conditions written in our own code,
    e.g. "sub.response IS NOT NULL".
    """
    conditions = list(fixed_conditions)
    params = []
    for name, value in filters.items():
        if value is None or value == "":
            continue
        if name not in FILTERS:
            raise ValueError(f"Unknown filter: {name}")
        conditions.append(FILTERS[name])
        params.append(value)
    where_sql = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    return where_sql, params


def get_filter_options(conn: sqlite3.Connection) -> dict[str, list]:
    """Every value each filter can take, read from the database (fills the dashboard dropdowns)."""

    def distinct(column: str, table: str) -> list:
        rows = conn.execute(f"SELECT DISTINCT {column} FROM {table} WHERE {column} IS NOT NULL ORDER BY {column}")
        return [value for (value,) in rows]

    return {
        "project": distinct("project_id", "projects"),
        "condition": distinct("condition", "subjects"),
        "treatment": distinct("treatment", "subjects"),
        "sex": distinct("sex", "subjects"),
        "response": distinct("response", "subjects"),
        "sample_type": distinct("sample_type", "samples"),
        "time": distinct("time_from_treatment_start", "samples"),
        "population": [p for (p,) in conn.execute("SELECT population FROM populations ORDER BY display_order")],
    }
