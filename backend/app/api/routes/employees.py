import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_provisioner, require_any_admin, require_writer
from app.core.config import Settings
from app.core.security import Principal, Role
from app.db.session import get_db
from app.integrations.ad.base import ADProvisioner
from app.models.ad_operation import ADOperation
from app.models.enums import Department, EmployeeStatus
from app.schemas.employee import (
    ADOperationOut,
    EmployeeCreate,
    EmployeeDetail,
    EmployeeOut,
    LifecycleResult,
    Page,
)
from app.services import employee_service

router = APIRouter(prefix="/api/employees", tags=["employees"])


def _operation_out(op: ADOperation, principal: Principal) -> ADOperationOut:
    out = ADOperationOut.model_validate(op)
    # Step-level technical detail is for IT administrators only.
    out.steps = op.steps if Role.IT_ADMIN in principal.roles else None
    return out


@router.get("", response_model=Page[EmployeeOut])
def list_employees(
    q: str | None = Query(default=None, max_length=100),
    department: Department | None = None,
    status_filter: EmployeeStatus | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Principal = Depends(require_any_admin),
) -> Page[EmployeeOut]:
    rows, total = employee_service.list_employees(
        db, q=q, department=department, status=status_filter, page=page, page_size=page_size
    )
    return Page[EmployeeOut](
        items=[EmployeeOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{employee_id}", response_model=EmployeeDetail)
def get_employee(
    employee_id: uuid.UUID,
    db: Session = Depends(get_db),
    principal: Principal = Depends(require_any_admin),
) -> EmployeeDetail:
    employee = employee_service.get_employee(db, employee_id)
    base = EmployeeOut.model_validate(employee).model_dump()
    return EmployeeDetail(
        **base,
        ad_operations=[_operation_out(op, principal) for op in employee.ad_operations],
    )


@router.post("", response_model=LifecycleResult, status_code=status.HTTP_201_CREATED)
def create_employee(
    body: EmployeeCreate,
    request_response: Response,
    db: Session = Depends(get_db),
    provisioner: ADProvisioner = Depends(get_provisioner),
    settings: Settings = Depends(get_app_settings),
    principal: Principal = Depends(require_writer),
) -> LifecycleResult:
    """Always 201 once the record exists. Check `employee.status` / `operation.status`:
    a failed or partial AD step is stored and reported, not hidden behind an HTTP error."""
    employee, operation, result = employee_service.onboard(db, provisioner, principal, body)
    # The temporary password must never be cached by browsers or proxies.
    request_response.headers["Cache-Control"] = "no-store"
    password = None
    if result.succeeded and result.temporary_password and settings.reveal_temp_password:
        password = result.temporary_password.get_secret_value()
    return LifecycleResult(
        employee=EmployeeOut.model_validate(employee),
        operation=_operation_out(operation, principal),
        temporary_password=password,
    )


@router.post("/{employee_id}/offboard", response_model=LifecycleResult)
def offboard_employee(
    employee_id: uuid.UUID,
    db: Session = Depends(get_db),
    provisioner: ADProvisioner = Depends(get_provisioner),
    principal: Principal = Depends(require_writer),
) -> LifecycleResult:
    employee, operation = employee_service.offboard(db, provisioner, principal, employee_id)
    return LifecycleResult(
        employee=EmployeeOut.model_validate(employee),
        operation=_operation_out(operation, principal),
    )
