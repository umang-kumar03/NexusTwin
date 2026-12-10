import hashlib
import json

from fastapi.testclient import TestClient

from api.main import app
from omnitwin.governance.identity import oidc_identity


def test_protected_api_rejects_spoofed_identity(monkeypatch, tmp_path):
    from api import main

    monkeypatch.setenv("NEXUSTWIN_AUTH_MODE", "protected")
    monkeypatch.setenv("NEXUSTWIN_API_TOKEN_SHA256", hashlib.sha256(b"integration-fixture").hexdigest())
    monkeypatch.setenv("NEXUSTWIN_API_ROLE", "viewer")
    monkeypatch.setattr(main, "_platform", lambda workspace: main.OmniTwinPlatform(artifacts_dir=tmp_path / workspace))
    client = TestClient(app)
    headers = {"X-Role": "admin", "X-User": "another-user"}
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs", headers=headers).status_code == 401
    assert client.get("/kpis", headers=headers).status_code == 401
    headers["Authorization"] = "Bearer integration-fixture"
    assert client.get("/audit", headers=headers).status_code == 403
    assert client.get("/kpis", headers=headers).status_code == 200
    assert (tmp_path / "api-service" / "governance.db").is_file()


def test_oidc_issuer_subject_isolation(monkeypatch):
    monkeypatch.setenv("NEXUSTWIN_OIDC_ROLES", json.dumps({"https://example.test": {"a": "admin", "b": "viewer"}}))
    a = oidc_identity({"iss": "https://example.test", "sub": "a", "role": "viewer"})
    b = oidc_identity({"iss": "https://example.test", "sub": "b", "role": "admin"})
    assert a.role == "admin" and b.role == "viewer"
    assert a.workspace != b.workspace and a.name != b.name
    assert oidc_identity({"iss": "https://other.test", "sub": "a"}) is None
    assert oidc_identity({"iss": "https://example.test", "sub": "unknown"}) is None
