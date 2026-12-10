"""Role-based access control for humans and AI agents."""

from __future__ import annotations

from enum import Enum


class Permission(str, Enum):
    READ_KPIS = "read_kpis"
    READ_DATA = "read_data"
    RUN_SQL_READONLY = "run_sql_readonly"
    RUN_FORECAST = "run_forecast"
    RUN_SIMULATION = "run_simulation"
    RUN_OPTIMIZATION = "run_optimization"
    PROPOSE_DECISION = "propose_decision"
    APPROVE_DECISION = "approve_decision"
    EXECUTE_SANDBOX = "execute_sandbox"
    MANAGE_MODELS = "manage_models"
    VIEW_AUDIT = "view_audit"


ROLE_PERMISSIONS: dict[str, set[Permission]] = {
    "viewer": {Permission.READ_KPIS},
    "analyst": {
        Permission.READ_KPIS,
        Permission.READ_DATA,
        Permission.RUN_SQL_READONLY,
        Permission.RUN_FORECAST,
        Permission.RUN_SIMULATION,
        Permission.RUN_OPTIMIZATION,
        Permission.PROPOSE_DECISION,
    },
    "manager": {
        Permission.READ_KPIS,
        Permission.READ_DATA,
        Permission.RUN_SQL_READONLY,
        Permission.RUN_FORECAST,
        Permission.RUN_SIMULATION,
        Permission.RUN_OPTIMIZATION,
        Permission.PROPOSE_DECISION,
        Permission.APPROVE_DECISION,
        Permission.EXECUTE_SANDBOX,
        Permission.VIEW_AUDIT,
    },
    "admin": set(Permission),
    # AI agents can analyse, simulate and PROPOSE; they can never approve or execute.
    "agent": {
        Permission.READ_KPIS,
        Permission.READ_DATA,
        Permission.RUN_SQL_READONLY,
        Permission.RUN_FORECAST,
        Permission.RUN_SIMULATION,
        Permission.RUN_OPTIMIZATION,
        Permission.PROPOSE_DECISION,
    },
}


class AccessDenied(PermissionError):
    pass


def has_permission(role: str, perm: Permission) -> bool:
    return perm in ROLE_PERMISSIONS.get(role, set())


def require(role: str, perm: Permission) -> None:
    if not has_permission(role, perm):
        raise AccessDenied(f"role '{role}' lacks permission '{perm.value}'")
