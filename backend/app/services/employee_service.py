"""Employee lifecycle orchestration.

Order of operations (onboarding):
  1. Persist the employee as PENDING plus a PENDING ad_operation, and commit.
     -> the request is never lost, even if the process dies during the AD call.
  2. Call the AD provisioner with validated, allowlisted arguments only.
  3. Record the result (ACTIVE / PROVISIONING_FAILED), the operation outcome and an
     audit entry in ONE commit. Failures and partial failures are stored, not hidden.
Offboarding follows the same pattern. Passwords never reach this layer's storage.
"""
import logging
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.security import Principal
from app.integrations.ad.base import (
    ADProvisioner,
    CreateAccountRequest,
    DisableAccountRequest,
    ProvisionResult,
    StepResult,
)
from app.models.ad_operation import ADOperation
from app.models.employee import Employee
from app.models.enums import (
    ADOperationStatus,
    ADOperationType,
    Department,
    EmployeeStatus,
    Outcome,
)
from app.schemas.employee import EmployeeCreate
from app.services import audit_service
from app.services.errors import ConflictError, NotFoundError
from app.services.usernames import base_username, with_suffix

log = logging.getLogger(__name__)

_MAX_USERNAME_ATTEMPTS = 50
_OFFBOARDABLE = {EmployeeStatus.ACTIVE, EmployeeStatus.OFFBOARDING_FAILED}


def _steps_to_json(steps: tuple[StepResult, ...]) -> list[dict]:
    return [{"step": s.step, "ok": s.ok, "message": s.message[:200]} for s in steps]


def _safe_call(fn, request) -> ProvisionResult:
    """The provisioner must never take the API down; unexpected errors become a FAILED result."""
    try:
        return fn(request)
    except Exception:  # noqa: BLE001 - deliberately broad; details go to the server log only
        log.exception("AD provisioner raised an unexpected error")
        return ProvisionResult(
            status=ADOperationStatus.FAILED,
            error_summary="Unexpected error in the AD integration; see server logs",
        )


# --- Queries --------------------------------------------------------------------

def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_employees(
    db: Session,
    *,
    q: str | None,
    department: Department | None,
    status: EmployeeStatus | None,
    page: int,
    page_size: int,
) -> tuple[list[Employee], int]:
    stmt = select(Employee)
    if q:
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(
            or_(
                Employee.first_name.ilike(pattern, escape="\\"),
                Employee.last_name.ilike(pattern, escape="\\"),
                Employee.username.ilike(pattern, escape="\\"),
                Employee.job_title.ilike(pattern, escape="\\"),
            )
        )
    if department:
        stmt = stmt.where(Employee.department == department)
    if status:
        stmt = stmt.where(Employee.status == status)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Employee.created_at.desc(), Employee.username)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return list(rows), total


def get_employee(db: Session, employee_id) -> Employee:
    employee = db.scalar(
        select(Employee)
        .where(Employee.id == employee_id)
        .options(selectinload(Employee.ad_operations))
    )
    if employee is None:
        raise NotFoundError("Employee not found")
    return employee


# --- Onboarding -----------------------------------------------------------------

def _insert_pending_employee(db: Session, data: EmployeeCreate, actor: str) -> Employee:
    base = base_username(data.first_name, data.last_name)
    for n in range(1, _MAX_USERNAME_ATTEMPTS + 1):
        employee = Employee(
            username=with_suffix(base, n),
            first_name=data.first_name,
            last_name=data.last_name,
            department=data.department,
            job_title=data.job_title,
            start_date=data.start_date,
            manager=data.manager,
            status=EmployeeStatus.PENDING,
            created_by=actor,
        )
        db.add(employee)
        try:
            db.flush()  # the UNIQUE constraint is the real guard against races
            return employee
        except IntegrityError:
            db.rollback()
    raise ConflictError("Could not allocate a unique username")


def onboard(
    db: Session,
    provisioner: ADProvisioner,
    principal: Principal,
    data: EmployeeCreate,
) -> tuple[Employee, ADOperation, ProvisionResult]:
    actor = principal.username
    employee = _insert_pending_employee(db, data, actor)
    operation = ADOperation(
        employee_id=employee.id,
        operation=ADOperationType.CREATE_ACCOUNT,
        status=ADOperationStatus.PENDING,
        requested_by=actor,
    )
    db.add(operation)
    db.commit()

    result = _safe_call(
        provisioner.create_account,
        CreateAccountRequest(
            username=employee.username,
            first_name=employee.first_name,
            last_name=employee.last_name,
            department=employee.department,
            job_title=employee.job_title,
        ),
    )

    operation.status = result.status
    operation.error_summary = result.error_summary
    operation.steps = _steps_to_json(result.steps)
    operation.finished_at = datetime.now(UTC)
    employee.status = (
        EmployeeStatus.ACTIVE if result.succeeded else EmployeeStatus.PROVISIONING_FAILED
    )
    audit_service.record(
        db,
        actor=actor,
        action="employee.onboard",
        target_type="employee",
        target_id=str(employee.id),
        outcome=Outcome.SUCCESS if result.succeeded else Outcome.FAILURE,
        detail={
            "username": employee.username,
            "department": employee.department.value,
            "ad_status": result.status.value,
            "error": result.error_summary,
        },
    )
    db.commit()
    log.info("onboard username=%s ad_status=%s actor=%s", employee.username, result.status, actor)
    return employee, operation, result


# --- Offboarding ----------------------------------------------------------------

def offboard(
    db: Session,
    provisioner: ADProvisioner,
    principal: Principal,
    employee_id,
) -> tuple[Employee, ADOperation]:
    actor = principal.username
    employee = db.scalar(
        select(Employee).where(Employee.id == employee_id).with_for_update()
    )
    if employee is None:
        raise NotFoundError("Employee not found")
    if employee.status not in _OFFBOARDABLE:
        audit_service.record(
            db,
            actor=actor,
            action="employee.offboard",
            target_type="employee",
            target_id=str(employee.id),
            outcome=Outcome.FAILURE,
            detail={"error": f"rejected: employee status is '{employee.status.value}'"},
        )
        db.commit()
        raise ConflictError(
            f"Employee cannot be offboarded while status is '{employee.status.value}'"
        )

    # Mark in-progress first so a double click cannot start a second offboarding.
    employee.status = EmployeeStatus.OFFBOARDING
    operation = ADOperation(
        employee_id=employee.id,
        operation=ADOperationType.DISABLE_ACCOUNT,
        status=ADOperationStatus.PENDING,
        requested_by=actor,
    )
    db.add(operation)
    db.commit()

    result = _safe_call(
        provisioner.disable_account, DisableAccountRequest(username=employee.username)
    )

    operation.status = result.status
    operation.error_summary = result.error_summary
    operation.steps = _steps_to_json(result.steps)
    operation.finished_at = datetime.now(UTC)
    if result.succeeded:
        employee.status = EmployeeStatus.OFFBOARDED
        employee.offboarded_at = datetime.now(UTC)
        employee.offboarded_by = actor
    else:
        employee.status = EmployeeStatus.OFFBOARDING_FAILED
    audit_service.record(
        db,
        actor=actor,
        action="employee.offboard",
        target_type="employee",
        target_id=str(employee.id),
        outcome=Outcome.SUCCESS if result.succeeded else Outcome.FAILURE,
        detail={
            "username": employee.username,
            "ad_status": result.status.value,
            "error": result.error_summary,
        },
    )
    db.commit()
    log.info("offboard username=%s ad_status=%s actor=%s", employee.username, result.status, actor)
    return employee, operation
