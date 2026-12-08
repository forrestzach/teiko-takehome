"""Dashboard server: a small API that queries cell_counts.db live, plus the built React app.

Start it with:  make dashboard
(or: python -m uvicorn api.main:app --port 8000)

Every request runs SQL against the database the pipeline created, so changing a
filter in the dashboard re-runs the query and the statistics on the real data.
Interactive API docs are served at /docs.
"""
import json
import sqlite3
from typing import Annotated

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles

from analysis import statistics, subsets
from analysis.db import DASHBOARD_DIST_DIR, connect
from analysis.filters import get_filter_options
from analysis.frequencies import count_frequency_rows, get_frequency_table

app = FastAPI(title="Loblaw Bio dashboard API")


# ---- Shared helpers ---------------------------------------------------------

def get_db():
    """Give each request its own read-only database connection, closed afterwards."""
    conn = connect(read_only=True)
    try:
        yield conn
    finally:
        conn.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]


def records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> list of plain dicts that are safe to send as JSON."""
    return json.loads(df.to_json(orient="records"))


def check_filters(conn: sqlite3.Connection, filters: dict) -> dict:
    """Reject values that don't exist in the database, with a helpful message."""
    options = get_filter_options(conn)
    for name, value in filters.items():
        if value is not None and value != "" and value not in options[name]:
            choices = ", ".join(str(o) for o in options[name])
            raise HTTPException(status_code=400, detail=f"Unknown {name} '{value}'. Choose from: {choices}.")
    return filters


# Query parameters shared by several endpoints. Leaving one out means "All".
Condition = Annotated[str | None, Query(description="e.g. melanoma")]
Treatment = Annotated[str | None, Query(description="e.g. miraclib")]
SampleType = Annotated[str | None, Query(description="PBMC or WB")]
Time = Annotated[int | None, Query(description="days from treatment start, e.g. 0")]
Sex = Annotated[str | None, Query(description="M or F")]
Project = Annotated[str | None, Query(description="e.g. prj1")]


# ---- Endpoints ----------------------------------------------------------------

@app.get("/api/options")
def options(conn: Db):
    """Every value each filter can take (fills the dashboard's dropdowns)."""
    return get_filter_options(conn)


@app.get("/api/summary")
def summary(conn: Db):
    """Headline counts for the whole database."""
    (projects,) = conn.execute("SELECT COUNT(*) FROM projects").fetchone()
    (subjects,) = conn.execute("SELECT COUNT(*) FROM subjects").fetchone()
    (samples,) = conn.execute("SELECT COUNT(*) FROM samples").fetchone()
    (cells,) = conn.execute("SELECT SUM(count) FROM cell_counts").fetchone()
    return {"projects": projects, "subjects": subjects, "samples": samples, "cells": cells}


@app.get("/api/frequencies")
def frequencies(
    conn: Db,
    search: str = "",
    population: str | None = None,
    project: Project = None,
    condition: Condition = None,
    treatment: Treatment = None,
    sample_type: SampleType = None,
    time: Time = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500)] = 25,
):
    """Part 2: one page of the relative frequency table, filtered."""
    filters = check_filters(conn, {
        "population": population, "project": project, "condition": condition,
        "treatment": treatment, "sample_type": sample_type, "time": time,
    })
    filters["search"] = search.strip()
    rows = get_frequency_table(conn, filters, limit=page_size, offset=(page - 1) * page_size)
    return {
        "total": count_frequency_rows(conn, filters),
        "page": page,
        "page_size": page_size,
        "rows": records(rows),
    }


@app.get("/api/response-comparison")
def response_comparison(
    conn: Db,
    condition: Condition = None,
    treatment: Treatment = None,
    sample_type: SampleType = None,
    time: Time = None,
    sex: Sex = None,
):
    """Part 3: responders vs non-responders for the chosen filters (stats run on request)."""
    filters = check_filters(conn, {
        "condition": condition, "treatment": treatment, "sample_type": sample_type,
        "time": time, "sex": sex,
    })
    result = statistics.run_response_analysis(conn, filters)
    result["sample_level"] = records(result["sample_level"])
    result["subject_level"] = records(result["subject_level"])
    result["by_time"] = records(result["by_time"])
    return result


@app.get("/api/subsets")
def subset_summary(
    conn: Db,
    condition: Condition = None,
    treatment: Treatment = None,
    sample_type: SampleType = None,
    time: Time = None,
):
    """Part 4: the matching samples and their breakdown by project, response and sex."""
    filters = check_filters(conn, {
        "condition": condition, "treatment": treatment, "sample_type": sample_type, "time": time,
    })
    tables = subsets.run_subset_analysis(conn, filters)
    return {"n_samples": len(tables["samples"]), **{name: records(df) for name, df in tables.items()}}


# ---- The React app --------------------------------------------------------------
# Serve the built dashboard (dashboard/dist) at "/". This comes last so the
# /api routes above take priority.
if DASHBOARD_DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=DASHBOARD_DIST_DIR, html=True), name="dashboard")
