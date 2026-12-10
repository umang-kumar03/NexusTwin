"""Read-only SQL validation. Defence in depth: this check + a read-only connection."""

from __future__ import annotations

import re
from dataclasses import dataclass

FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|detach|pragma|vacuum|reindex|"
    r"grant|revoke|commit|rollback|savepoint|copy|merge|call|exec|execute|load_extension)\b",
    re.IGNORECASE,
)
SENSITIVE_TABLES = {"audit_log", "decisions", "users"}


@dataclass
class SqlCheck:
    ok: bool
    sql: str
    reason: str = ""


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"--[^\n]*", " ", sql)


def validate_readonly_sql(sql: str, row_limit: int = 500) -> SqlCheck:
    if not sql or not sql.strip():
        return SqlCheck(False, sql, "empty query")
    clean = _strip_comments(sql).strip().rstrip(";").strip()
    if ";" in clean:
        return SqlCheck(False, sql, "multiple statements are not allowed")
    if not re.match(r"^(select|with)\b", clean, re.IGNORECASE):
        return SqlCheck(False, sql, "only SELECT / WITH queries are allowed")
    no_strings = re.sub(r"'(?:[^']|'')*'", "''", clean)
    m = FORBIDDEN.search(no_strings)
    if m:
        return SqlCheck(False, sql, f"forbidden keyword: {m.group(0).upper()}")
    for t in SENSITIVE_TABLES:
        if re.search(rf"\b{t}\b", no_strings, re.IGNORECASE):
            return SqlCheck(False, sql, f"table '{t}' is not accessible through the SQL tool")
    if not re.search(r"\blimit\s+\d+\s*$", clean, re.IGNORECASE):
        clean = f"{clean} LIMIT {int(row_limit)}"
    return SqlCheck(True, clean)
