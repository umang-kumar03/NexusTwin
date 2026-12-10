"""Governance store: tamper-evident audit log + decision workflow (SQLite).

Audit entries are hash-chained (each row stores sha256(prev_hash + payload)) so any
edit to history is detectable with `verify_chain()`.

Decision lifecycle (enforced state machine):
  proposed -> approved | rejected
  approved -> executed_sandbox
  executed_sandbox -> monitored -> closed
  executed_sandbox | monitored -> rolled_back
Only humans with APPROVE_DECISION may approve; only EXECUTE_SANDBOX may execute, and
execution always happens in the digital twin sandbox (never on external systems).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from omnitwin.common.config import PROJECT_ROOT
from omnitwin.governance.rbac import Permission, require

TRANSITIONS = {
    "proposed": {"approved", "rejected"},
    "approved": {"executed_sandbox", "rejected"},
    "executed_sandbox": {"monitored", "rolled_back"},
    "monitored": {"closed", "rolled_back"},
    "rejected": set(),
    "closed": set(),
    "rolled_back": set(),
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class GovernanceStore:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else PROJECT_ROOT / "artifacts" / "governance.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._con() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT,
                         actor TEXT, role TEXT, action TEXT, target TEXT, details TEXT, prev_hash TEXT, hash TEXT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS decisions (id TEXT PRIMARY KEY, created TEXT, updated TEXT,
                         title TEXT, proposed_by TEXT, levers TEXT, evidence TEXT, expected TEXT, status TEXT,
                         approver TEXT, outcome TEXT, notes TEXT)""")
            c.execute("""CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, created TEXT, name TEXT,
                         config TEXT, summary TEXT, actor TEXT)""")

    @contextmanager
    def _con(self, write: bool = False):
        with closing(sqlite3.connect(self.path, timeout=10)) as connection, connection:
            if write:
                connection.execute("BEGIN IMMEDIATE")
            yield connection

    # ------------------------------------------------------------- audit
    def log(self, actor: str, role: str, action: str, target: str = "", details: dict | None = None) -> str:
        with self._con(write=True) as c:
            return self._append_audit(c, actor, role, action, target, details)

    @staticmethod
    def _append_audit(c, actor, role, action, target, details) -> str:
        payload = json.dumps(details or {}, default=str, sort_keys=True)
        row = c.execute("SELECT hash FROM audit_log ORDER BY id DESC LIMIT 1").fetchone()
        prev = row[0] if row else "GENESIS"
        ts = _now()
        digest = hashlib.sha256(f"{prev}|{ts}|{actor}|{role}|{action}|{target}|{payload}".encode()).hexdigest()
        c.execute(
            "INSERT INTO audit_log (ts, actor, role, action, target, details, prev_hash, hash) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (ts, actor, role, action, target, payload, prev, digest),
        )
        return digest

    def audit_frame(self, limit: int = 500) -> pd.DataFrame:
        with self._con() as c:
            return pd.read_sql_query(f"SELECT * FROM audit_log ORDER BY id DESC LIMIT {int(limit)}", c)

    def verify_chain(self) -> tuple[bool, int]:
        with self._con() as c:
            rows = c.execute(
                "SELECT id, ts, actor, role, action, target, details, prev_hash, hash FROM audit_log ORDER BY id"
            ).fetchall()
        prev = "GENESIS"
        for r in rows:
            _id, ts, actor, role, action, target, details, prev_hash, h = r
            exp = hashlib.sha256(f"{prev}|{ts}|{actor}|{role}|{action}|{target}|{details}".encode()).hexdigest()
            if prev_hash != prev or h != exp:
                return False, _id
            prev = h
        return True, len(rows)

    # ------------------------------------------------------------- decisions
    def propose(self, title: str, proposed_by: str, role: str, levers: dict, evidence: dict, expected: dict) -> str:
        require(role, Permission.PROPOSE_DECISION)
        did = uuid.uuid4().hex[:12]
        with self._con(write=True) as c:
            c.execute(
                "INSERT INTO decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    did,
                    _now(),
                    _now(),
                    title,
                    proposed_by,
                    json.dumps(levers),
                    json.dumps(evidence, default=str),
                    json.dumps(expected, default=str),
                    "proposed",
                    None,
                    None,
                    None,
                ),
            )
            self._append_audit(c, proposed_by, role, "decision.proposed", did, {"title": title, "levers": levers})
        return did

    def get(self, did: str) -> dict:
        with self._con() as c:
            return self._get(c, did)

    @staticmethod
    def _get(c, did: str) -> dict:
        c.row_factory = sqlite3.Row
        r = c.execute("SELECT * FROM decisions WHERE id=?", (did,)).fetchone()
        if r is None:
            raise KeyError(did)
        d = dict(r)
        for k in ("levers", "evidence", "expected", "outcome"):
            d[k] = json.loads(d[k]) if d[k] else None
        return d

    def transition(
        self, did: str, new_status: str, actor: str, role: str, notes: str = "", outcome: dict | None = None
    ) -> dict:
        perm = {
            "approved": Permission.APPROVE_DECISION,
            "rejected": Permission.APPROVE_DECISION,
            "executed_sandbox": Permission.EXECUTE_SANDBOX,
            "monitored": Permission.EXECUTE_SANDBOX,
            "closed": Permission.APPROVE_DECISION,
            "rolled_back": Permission.EXECUTE_SANDBOX,
        }[new_status]
        require(role, perm)
        with self._con(write=True) as c:
            cur = self._get(c, did)
            if new_status not in TRANSITIONS[cur["status"]]:
                raise ValueError(f"illegal transition {cur['status']} -> {new_status}")
            if new_status == "approved" and actor == cur["proposed_by"]:
                raise ValueError("separation of duties: proposer cannot approve their own decision")
            c.execute(
                "UPDATE decisions SET status=?, updated=?, approver=COALESCE(?, approver), notes=?, "
                "outcome=COALESCE(?, outcome) WHERE id=?",
                (
                    new_status,
                    _now(),
                    actor if new_status in {"approved", "rejected"} else None,
                    notes,
                    json.dumps(outcome, default=str) if outcome else None,
                    did,
                ),
            )
            self._append_audit(c, actor, role, f"decision.{new_status}", did, {"notes": notes, "outcome": outcome})
            return self._get(c, did)

    def decisions_frame(self) -> pd.DataFrame:
        with self._con() as c:
            return pd.read_sql_query("SELECT * FROM decisions ORDER BY created DESC", c)

    # ------------------------------------------------------------- saved scenarios
    def save_scenario(self, name: str, config: dict, summary: dict, actor: str) -> str:
        sid = uuid.uuid4().hex[:10]
        with self._con(write=True) as c:
            c.execute(
                "INSERT INTO scenarios VALUES (?,?,?,?,?,?)",
                (sid, _now(), name, json.dumps(config), json.dumps(summary, default=str), actor),
            )
            self._append_audit(c, actor, "user", "scenario.saved", sid, {"name": name})
        return sid

    def scenarios_frame(self) -> pd.DataFrame:
        with self._con() as c:
            return pd.read_sql_query("SELECT * FROM scenarios ORDER BY created DESC", c)
