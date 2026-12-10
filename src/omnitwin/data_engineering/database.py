"""Relational storage (SQLite by default, PostgreSQL via SQLAlchemy URL)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

from omnitwin.common.config import database_url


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


def read_only_query(sql: str, url: str | None = None, row_limit: int = 500) -> pd.DataFrame:
    """Execute an already-validated SELECT against a read-only connection.

    For SQLite the database file is opened with `mode=ro`, so even a statement that
    slipped past validation cannot write. For other backends the query runs inside a
    transaction that is always rolled back.
    """
    url = url or database_url()
    if url.startswith("sqlite:///"):
        path = Path(url.replace("sqlite:///", "", 1))
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            return pd.read_sql_query(sql, con).head(row_limit)
        finally:
            con.close()
    engine = get_engine(url)
    with engine.connect() as conn:
        trans = conn.begin()
        try:
            return pd.read_sql_query(text(sql), conn).head(row_limit)
        finally:
            trans.rollback()
