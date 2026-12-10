"""Relational storage (SQLite by default, PostgreSQL via SQLAlchemy URL)."""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, inspect, text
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


def read_only_query(sql: str, url: str | None = None, row_limit: int = 500) -> pd.DataFrame:
    """Execute an already-validated SELECT against a read-only connection.

    For SQLite the database file is opened with `mode=ro`, so even a statement that
    slipped past validation cannot write. PostgreSQL enforces a read-only transaction and a statement timeout.
    """
    url = url or database_url()
    if url.startswith("sqlite:///"):
        path = Path(url.replace("sqlite:///", "", 1))
        con = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)

        def authorize(action, name, detail, database, source):
            if action == sqlite3.SQLITE_READ and name.casefold() not in SENSITIVE_TABLES:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and detail.casefold() != "load_extension":
                return sqlite3.SQLITE_OK
            if action in {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE}:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        con.set_authorizer(authorize)
        deadline = time.monotonic() + 5
        con.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
        try:
            with_query = con.execute(sql)
            return pd.DataFrame.from_records(
                with_query.fetchmany(row_limit), columns=[c[0] for c in with_query.description]
            )
        finally:
            con.close()
    engine = get_engine(url)
    with engine.connect() as conn:
        trans = conn.begin()
        try:
            if engine.dialect.name != "postgresql":
                raise ValueError("read-only queries support SQLite and PostgreSQL")
            conn.exec_driver_sql("SET TRANSACTION READ ONLY")
            conn.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
            result = conn.execution_options(stream_results=True).execute(text(sql))
            with result:
                return pd.DataFrame.from_records(result.fetchmany(row_limit), columns=list(result.keys()))
        finally:
            trans.rollback()
