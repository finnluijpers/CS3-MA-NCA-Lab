import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import InvalidToken, Principal, Role, extract_roles
from app.main import create_app
from tests.conftest import HR, login, new_employee


def test_health_is_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "ad_mode": "mock"}


def test_protected_endpoints_require_token(client):
    for path in ("/api/employees", "/api/departments", "/api/audit-logs", "/api/stats"):
        assert client.get(path).status_code == 401
    assert client.post("/api/employees", json=new_employee()).status_code == 401


def test_login_wrong_password_and_unknown_user(client):
    for creds in ({"username": "hr.admin", "password": "nope"}, {"username": "x", "password": "y"}):
        assert client.post("/api/auth/dev-login", json=creds).status_code == 401


def test_garbage_token_rejected(client):
    r = client.get("/api/employees", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401


def test_me_returns_roles(client, hr, it):
    assert client.get("/api/auth/me", headers=hr).json() == {
        "username": "hr.admin",
        "roles": ["hr_admin"],
    }
    assert client.get("/api/auth/me", headers=it).json()["roles"] == ["it_admin"]


def test_token_without_known_role_is_forbidden(app, client):
    token = app.state.verifier.issue("intruder", [], 5)
    r = client.get("/api/employees", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403


def test_extract_roles_supports_keycloak_claims():
    claims = {"realm_access": {"roles": ["hr_admin", "offline_access", "uma_authorization"]}}
    assert extract_roles(claims) == frozenset({Role.HR_ADMIN})
    assert extract_roles({"roles": ["it_admin", "bogus"]}) == frozenset({Role.IT_ADMIN})


def test_verifier_can_be_swapped_without_touching_business_logic(app):
    """Stand-in for Keycloak: any object with verify() -> Principal works."""

    class FakeKeycloak:
        def verify(self, token: str) -> Principal:
            if token != "kc-token":
                raise InvalidToken("bad")
            return Principal("keycloak.user", frozenset({Role.HR_ADMIN}))

    app.state.verifier = FakeKeycloak()
    c = TestClient(app)
    h = {"Authorization": "Bearer kc-token"}
    r = c.post("/api/employees", json=new_employee(), headers=h)
    assert r.status_code == 201
    assert r.json()["employee"]["created_by"] == "keycloak.user"


def test_dev_mode_refused_in_production(monkeypatch):
    with pytest.raises(ValueError, match="production"):
        Settings(environment="production")


def test_real_ad_mode_not_available_yet():
    with pytest.raises(RuntimeError, match="not implemented"):
        create_app(Settings(ad_mode="real"))


def test_oidc_mode_has_no_dev_login():
    s = Settings(
        auth_mode="oidc",
        oidc_issuer="https://kc.example/realms/innovatech",
        oidc_audience="portal",
        oidc_jwks_url="https://kc.example/realms/innovatech/protocol/openid-connect/certs",
    )
    c = TestClient(create_app(s))
    r = c.post("/api/auth/dev-login", json={"username": "hr.admin", "password": HR[1]})
    assert r.status_code in (404, 405)
