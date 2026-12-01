import re

import pytest

from app.core.logging import redact
from app.integrations.ad.allowlist import DEPARTMENT_TARGETS, validate_username
from app.integrations.ad.base import CreateAccountRequest, DisableAccountRequest
from app.integrations.ad.mock import MockADProvisioner, generate_temporary_password
from app.models.enums import ADOperationStatus, Department
from app.services.audit_service import sanitize_detail
from app.services.usernames import base_username, with_suffix


def _req(**kw):
    base = dict(
        username="anna.devries",
        first_name="Anna",
        last_name="de Vries",
        department=Department.FINANCE,
        job_title="Analyst",
    )
    base.update(kw)
    return CreateAccountRequest(**base)


def test_allowlist_covers_exactly_the_approved_departments():
    assert set(DEPARTMENT_TARGETS) == set(Department)
    assert DEPARTMENT_TARGETS[Department.IT].ou_dn == (
        "OU=IT,OU=Employees,OU=Innovatech,DC=innovatech,DC=local"
    )
    assert DEPARTMENT_TARGETS[Department.FINANCE].group == "GG_Finance"


@pytest.mark.parametrize("bad", ["", "A.b", "anna devries", "anna;rm", "a" * 21, "anna'--", "1anna", "x"])
def test_username_validation_rejects_unsafe_values(bad):
    with pytest.raises(ValueError):
        validate_username(bad)


def test_mock_rejects_unapproved_department_even_if_called_directly():
    with pytest.raises(ValueError):
        MockADProvisioner().create_account(_req(department="Executive"))


def test_mock_create_and_duplicate():
    p = MockADProvisioner()
    first = p.create_account(_req())
    assert first.succeeded and [s.step for s in first.steps].count("add_to_group") == 2
    again = p.create_account(_req())
    assert again.status is ADOperationStatus.FAILED


def test_mock_disable_success():
    r = MockADProvisioner().disable_account(DisableAccountRequest("anna.devries"))
    assert r.succeeded and r.temporary_password is None


def test_password_is_complex_random_and_masked():
    pw = generate_temporary_password()
    assert len(pw) == 16
    assert re.search(r"[A-Z]", pw) and re.search(r"[a-z]", pw)
    assert re.search(r"\d", pw) and re.search(r"[^A-Za-z0-9]", pw)
    assert pw != generate_temporary_password()

    result = MockADProvisioner().create_account(_req())
    secret = result.temporary_password.get_secret_value()
    assert secret not in repr(result) and secret not in str(result)


def test_log_redaction_and_audit_sanitising():
    assert "hunter2" not in redact("calling with password=hunter2 now")
    assert "abc123" not in redact('{"token": "abc123"}')
    assert "xyz" not in redact("Authorization: Bearer xyz")
    clean = sanitize_detail({"username": "a.b", "temporary_password": "x", "api_key": "y"})
    assert clean == {"username": "a.b"}
    assert len(sanitize_detail({"error": "e" * 5000})["error"]) == 300


def test_username_generation():
    assert base_username("José", "Müller-Smith") == "jose.mullersmith"
    assert len(base_username("Bartholomew", "Featherstonehaugh-Cholmondeley")) <= 20
    assert with_suffix("anna.devries", 1) == "anna.devries"
    assert with_suffix("anna.devries", 2) == "anna.devries2"
    assert len(with_suffix("a" * 20, 12)) <= 20
    with pytest.raises(ValueError):
        base_username("李", "王")
