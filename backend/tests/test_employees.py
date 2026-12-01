import pytest
from sqlalchemy import select

from app.models.audit import AuditLog
from app.models.employee import Employee
from tests.conftest import new_employee


def _create(client, headers, **overrides):
    return client.post("/api/employees", json=new_employee(**overrides), headers=headers)


# --- Onboarding -----------------------------------------------------------------

def test_onboard_success(client, hr):
    r = _create(client, hr)
    assert r.status_code == 201
    body = r.json()
    emp = body["employee"]
    assert emp["status"] == "active"
    assert emp["username"] == "anna.devries"
    assert emp["created_by"] == "hr.admin"
    assert body["operation"]["status"] == "succeeded"
    assert r.headers["cache-control"] == "no-store"
    assert len(body["temporary_password"]) >= 12


def test_temporary_password_shown_once_and_never_stored(app, client, hr):
    password = _create(client, hr).json()["temporary_password"]

    emp_id = client.get("/api/employees", headers=hr).json()["items"][0]["id"]
    assert password not in client.get(f"/api/employees/{emp_id}", headers=hr).text
    assert password not in client.get("/api/employees", headers=hr).text
    assert password not in client.get("/api/audit-logs", headers=hr).text

    assert not any("pass" in c.name for c in Employee.__table__.columns)
    with app.state.session_factory() as db:
        assert password not in str([r.detail for r in db.scalars(select(AuditLog))])


def test_temporary_password_can_be_disabled(settings):
    from fastapi.testclient import TestClient

    from app.db.base import Base
    from app.main import create_app
    from tests.conftest import HR, login

    app = create_app(settings.model_copy(update={"reveal_temp_password": False}))
    Base.metadata.create_all(app.state.engine)
    c = TestClient(app)
    r = _create(c, login(c, HR))
    assert r.status_code == 201
    assert r.json()["temporary_password"] is None


def test_unique_usernames_for_same_name(client, hr):
    names = [_create(client, hr).json()["employee"]["username"] for _ in range(3)]
    assert names == ["anna.devries", "anna.devries2", "anna.devries3"]


def test_onboarding_is_audited(client, hr):
    _create(client, hr)
    logs = client.get("/api/audit-logs", headers=hr).json()["items"]
    assert logs[0]["action"] == "employee.onboard"
    assert logs[0]["actor"] == "hr.admin"
    assert logs[0]["outcome"] == "success"
    assert logs[0]["timestamp"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"department": "Executive"},  # not an approved department
        {"first_name": "Anna; Remove-Item C:\\ -Recurse"},
        {"last_name": "O'Brien$(whoami)"},
        {"first_name": ""},
        {"first_name": "A1"},
        {"first_name": "李"},  # cannot form an ASCII account name
        {"job_title": "Analyst | calc.exe"},
        {"job_title": "x"},
        {"manager": "Boss `id`"},
        {"start_date": "2010-01-01"},
        {"start_date": "not-a-date"},
        {"unexpected_field": "x"},
    ],
)
def test_invalid_input_rejected(client, hr, overrides):
    assert _create(client, hr, **overrides).status_code == 422
    assert client.get("/api/employees", headers=hr).json()["total"] == 0


def test_valid_unicode_name_accepted(client, hr):
    r = _create(client, hr, first_name="José", last_name="Müller-Smith")
    assert r.status_code == 201
    assert r.json()["employee"]["username"] == "jose.mullersmith"


def test_manager_optional(client, hr):
    body = new_employee()
    del body["manager"]
    r = client.post("/api/employees", json=body, headers=hr)
    assert r.status_code == 201 and r.json()["employee"]["manager"] is None


# --- Failure visibility -----------------------------------------------------------

def test_failed_provisioning_is_stored_and_audited(client, hr):
    r = _create(client, hr, last_name="Failtest")
    assert r.status_code == 201
    body = r.json()
    assert body["employee"]["status"] == "provisioning_failed"
    assert body["operation"]["status"] == "failed"
    assert body["operation"]["error_summary"]
    assert body["temporary_password"] is None

    log = client.get("/api/audit-logs?outcome=failure", headers=hr).json()["items"][0]
    assert log["action"] == "employee.onboard"
    assert log["outcome"] == "failure"


def test_partial_provisioning_is_visible(client, hr):
    body = _create(client, hr, last_name="Partialtest").json()
    assert body["employee"]["status"] == "provisioning_failed"
    assert body["operation"]["status"] == "partial"
    assert "manual review" in body["operation"]["error_summary"]
    assert body["temporary_password"] is None
    assert client.get("/api/stats", headers=hr).json()["needs_attention"] == 1


def test_unexpected_provisioner_exception_does_not_crash_api(app, client, hr):
    class Exploding:
        def create_account(self, request):
            raise RuntimeError("kaboom with password=hunter2")

        def disable_account(self, request):
            raise RuntimeError("kaboom")

    app.state.provisioner = Exploding()
    r = _create(client, hr)
    assert r.status_code == 201
    assert r.json()["employee"]["status"] == "provisioning_failed"
    assert "hunter2" not in r.text  # raw exception text is not exposed


# --- Reading ------------------------------------------------------------------------

def test_list_search_filter_pagination(client, hr):
    _create(client, hr, first_name="Anna", last_name="Jansen", department="Finance")
    _create(client, hr, first_name="Bram", last_name="Bakker", department="IT")
    _create(client, hr, first_name="Carla", last_name="Jansen", department="Sales")

    def q(qs):
        return client.get(f"/api/employees?{qs}", headers=hr).json()

    assert q("")["total"] == 3
    assert q("q=jansen")["total"] == 2
    assert q("department=IT")["items"][0]["username"] == "bram.bakker"
    assert q("status=active")["total"] == 3
    assert q("status=offboarded")["total"] == 0
    assert q("q=%25")["total"] == 0  # LIKE wildcards are escaped, not interpreted
    page = q("page=2&page_size=2")
    assert page["total"] == 3 and len(page["items"]) == 1
    assert client.get("/api/employees?department=Bogus", headers=hr).status_code == 422
    assert client.get("/api/employees?page_size=1000", headers=hr).status_code == 422


def test_get_employee_and_404(client, hr):
    emp = _create(client, hr).json()["employee"]
    r = client.get(f"/api/employees/{emp['id']}", headers=hr)
    assert r.status_code == 200
    assert r.json()["ad_operations"][0]["operation"] == "create_account"
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.get(f"/api/employees/{missing}", headers=hr).status_code == 404
    assert client.get("/api/employees/not-a-uuid", headers=hr).status_code == 422


def test_step_details_only_for_it_admin(client, hr, it):
    emp = _create(client, hr).json()["employee"]
    hr_view = client.get(f"/api/employees/{emp['id']}", headers=hr).json()
    it_view = client.get(f"/api/employees/{emp['id']}", headers=it).json()
    assert hr_view["ad_operations"][0]["steps"] is None
    assert it_view["ad_operations"][0]["steps"][0]["step"] == "create_user"


def test_departments_and_stats(client, hr):
    _create(client, hr, department="IT")
    _create(client, hr, department="IT", first_name="Bram", last_name="Bakker")
    depts = {d["name"]: d for d in client.get("/api/departments", headers=hr).json()}
    assert set(depts) == {"IT", "HR", "Finance", "Sales"}
    assert depts["IT"]["employee_count"] == 2 and depts["IT"]["group"] == "GG_IT"
    assert depts["HR"]["employee_count"] == 0
    stats = client.get("/api/stats", headers=hr).json()
    assert stats["total_employees"] == 2 and stats["by_status"]["active"] == 2


# --- Offboarding --------------------------------------------------------------------

def test_offboard_keeps_record_and_audits(client, hr, it):
    emp = _create(client, hr).json()["employee"]
    r = client.post(f"/api/employees/{emp['id']}/offboard", headers=it)
    assert r.status_code == 200
    body = r.json()
    assert body["employee"]["status"] == "offboarded"
    assert body["employee"]["offboarded_by"] == "it.admin"
    assert body["employee"]["offboarded_at"]
    assert body["operation"]["operation"] == "disable_account"

    # Record is retained for history.
    assert client.get(f"/api/employees/{emp['id']}", headers=hr).json()["status"] == "offboarded"
    actions = [(l["action"], l["actor"]) for l in client.get("/api/audit-logs", headers=hr).json()["items"]]
    assert ("employee.offboard", "it.admin") in actions


def test_offboard_twice_conflicts_and_is_audited(client, hr):
    emp = _create(client, hr).json()["employee"]
    assert client.post(f"/api/employees/{emp['id']}/offboard", headers=hr).status_code == 200
    r = client.post(f"/api/employees/{emp['id']}/offboard", headers=hr)
    assert r.status_code == 409
    failures = client.get("/api/audit-logs?outcome=failure", headers=hr).json()["items"]
    assert failures[0]["action"] == "employee.offboard"


def test_cannot_offboard_failed_onboarding(client, hr):
    emp = _create(client, hr, last_name="Failtest").json()["employee"]
    assert client.post(f"/api/employees/{emp['id']}/offboard", headers=hr).status_code == 409


def test_offboard_unknown_employee(client, hr):
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.post(f"/api/employees/{missing}/offboard", headers=hr).status_code == 404


def test_failed_offboarding_is_visible_and_retryable(client, hr, app):
    # Names may not contain digits (validator is correct), so use a digit-free failure trigger.
    emp = _create(client, hr, last_name="Failtest").json()
    assert emp["employee"]["status"] == "provisioning_failed"

    # A normal employee whose username contains "partial" -> disable is partial.
    ok = _create(client, hr, first_name="Pat", last_name="Xpartial")  # create succeeds
    assert ok.json()["employee"]["status"] == "active"
    r = client.post(f"/api/employees/{ok.json()['employee']['id']}/offboard", headers=hr)
    body = r.json()
    assert r.status_code == 200
    assert body["employee"]["status"] == "offboarding_failed"
    assert body["operation"]["status"] == "partial"

    # Retry is allowed from offboarding_failed (still partial with this mock -> stays failed).
    again = client.post(f"/api/employees/{ok.json()['employee']['id']}/offboard", headers=hr)
    assert again.status_code == 200
    assert again.json()["employee"]["status"] == "offboarding_failed"
