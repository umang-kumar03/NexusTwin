"""Server-side identities used by protected deployments."""

import hashlib
import hmac
import json
import os
from dataclasses import dataclass

HUMAN_ROLES = {"viewer", "analyst", "manager", "admin"}


@dataclass(frozen=True)
class Identity:
    name: str
    role: str
    workspace: str


def protected_mode() -> bool:
    mode = os.environ.get("NEXUSTWIN_AUTH_MODE", "demo")
    if mode not in {"demo", "protected"}:
        raise ValueError("NEXUSTWIN_AUTH_MODE must be demo or protected")
    return mode == "protected"


def oidc_identity(claims) -> Identity | None:
    """Resolve only explicitly configured issuer and subject pairs."""
    issuer, subject = claims.get("iss"), claims.get("sub")
    if not isinstance(issuer, str) or not isinstance(subject, str) or not issuer or not subject:
        return None
    roles = json.loads(os.environ.get("NEXUSTWIN_OIDC_ROLES", "{}"))
    role = roles.get(issuer, {}).get(subject)
    if role not in HUMAN_ROLES:
        return None
    scope = hashlib.sha256(json.dumps([issuer, subject]).encode()).hexdigest()
    return Identity(f"oidc:{scope}", role, scope)


def api_identity(authorization: str) -> Identity | None:
    """Resolve a single server-configured service principal from a high-entropy bearer token."""
    digest = os.environ.get("NEXUSTWIN_API_TOKEN_SHA256", "")
    role = os.environ.get("NEXUSTWIN_API_ROLE", "viewer")
    scheme, _, token = authorization.partition(" ")
    if len(digest) != 64 or role not in HUMAN_ROLES or scheme.lower() != "bearer" or not token:
        return None
    supplied = hashlib.sha256(token.encode()).hexdigest()
    if not hmac.compare_digest(supplied, digest.lower()):
        return None
    return Identity("api-service", role, "api-service")
