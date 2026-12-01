import os

# Must be set before `app.main` is imported (it builds a default app at import time).
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": "sqlite+pysqlite:///:memory:",
        "AUTH_MODE": "dev",
        "JWT_SECRET": "test-secret-test-secret-test-secret-1234",
        "DEV_HR_PASSWORD": "hr-test-password-1",
        "DEV_IT_PASSWORD": "it-test-password-1",
        "AD_MODE": "mock",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.main import create_app  # noqa: E402

HR = ("hr.admin", "hr-test-password-1")
IT = ("it.admin", "it-test-password-1")


@pytest.fixture
def settings() -> Settings:
    return Settings()


@pytest.fixture
def app(settings):
    application = create_app(settings)
    Base.metadata.create_all(application.state.engine)
    return application


@pytest.fixture
def client(app):
    return TestClient(app)


def login(client: TestClient, creds: tuple[str, str]) -> dict[str, str]:
    r = client.post("/api/auth/dev-login", json={"username": creds[0], "password": creds[1]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def hr(client):
    return login(client, HR)


@pytest.fixture
def it(client):
    return login(client, IT)


def new_employee(**overrides) -> dict:
    body = {
        "first_name": "Anna",
        "last_name": "de Vries",
        "department": "Finance",
        "job_title": "Financial Analyst",
        "start_date": "2026-12-01",
        "manager": "Peter Jansen",
    }
    body.update(overrides)
    return body
