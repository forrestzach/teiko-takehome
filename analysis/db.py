"""Shared paths and the database connection helper."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "cell-count.csv"
DB_PATH = ROOT / "cell_counts.db"
OUTPUT_DIR = ROOT / "outputs"
DASHBOARD_DIST_DIR = ROOT / "dashboard" / "dist"


def connect(db_path: Path = DB_PATH, read_only: bool = False) -> sqlite3.Connection:
    """Open the database created by load_data.py.

    read_only=True is used by the dashboard server: it can query the data but
    never change it. check_same_thread=False lets the web server use the
    connection from its worker threads (each request gets its own connection).
    """
    db_path = Path(db_path)
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path.name} not found. Run `python load_data.py` first.")
    if read_only:
        conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True, check_same_thread=False)
    else:
        conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_populations(conn: sqlite3.Connection) -> list[str]:
    """Cell populations in display order, read from the database."""
    rows = conn.execute("SELECT population FROM populations ORDER BY display_order")
    return [population for (population,) in rows]
