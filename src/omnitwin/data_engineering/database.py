"""Relational storage (SQLite by default, PostgreSQL via SQLAlchemy URL)."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from time import monotonic

import pandas as pd
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine

from omnitwin.common.config import database_url
from omnitwin.governance.sql_guard import SENSITIVE_TABLES


def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or database_url(), future=True)


def write_tables(tables: dict[str, pd.DataFrame], engine: Engine, prefix: str = "") -> dict[str, int]:
    """Write (replace) tables; returns row counts written."""
    counts = {}
    for name, df in tables.items():
        df.to_sql(f"{prefix}{name}", engine, if_exists="replace", index=False, chunksize=5000)
        counts[f"{prefix}{name}"] = len(df)
    return counts


def list_tables(engine: Engine) -> list[str]:
    return sorted(inspect(engine).get_table_names())


def _authorize_read(action, name, column, database, source):
    if action == sqlite3.SQLITE_READ:
        allowed = database in {"main", None} and name.casefold() not in SENSITIVE_TABLES
    elif action == sqlite3.SQLITE_FUNCTION:
        allowed = column.casefold() not in {"load_extension", "readfile", "writefile"}
    else:
        allowed = action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}
    return sqlite3.SQLITE_OK if allowed else sqlite3.SQLITE_DENY


def read_only_query(sql: str, url: str | None = None, row_limit: int = 500) -> pd.DataFrame:
    """Run a validated query in a time- and row-bounded SQLite connection."""
    url = url or database_url()
    if not url.startswith("sqlite:///"):
        raise ValueError("The interactive SQL tool requires a local SQLite database.")
    path = Path(url.removeprefix("sqlite:///")).resolve()
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as con:
            con.set_authorizer(_authorize_read)
            deadline = monotonic() + 2
            con.set_progress_handler(lambda: monotonic() >= deadline, 1000)
            con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
            result = con.execute(sql)
            return pd.DataFrame.from_records(result.fetchmany(row_limit), columns=[c[0] for c in result.description])
    except sqlite3.DatabaseError as exc:
        raise ValueError("SQL could not be completed within the read-only query policy.") from exc
