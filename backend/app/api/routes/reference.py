"""Read-only reference data: departments, statistics, audit log."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import require_any_admin
from app.core.security import Principal
from app.db.session import get_db
from app.integrations.ad.allowlist import DEPARTMENT_TARGETS
from app.models.audit import AuditLog
from app.models.employee import Employee
from app.models.enums import Department, EmployeeStatus, Outcome
from app.schemas.employee import Page
from app.schemas.misc import AuditLogOut, DepartmentOut, StatsOut

router = APIRouter(prefix="/api", tags=["reference"])

_ATTENTION = (EmployeeStatus.PROVISIONING_FAILED, EmployeeStatus.OFFBOARDING_FAILED)


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    db: Session = Depends(get_db), _: Principal = Depends(require_any_admin)
) -> list[DepartmentOut]:
    totals = {
        dept: n
        for dept, n in db.execute(
            select(Employee.department, func.count()).group_by(Employee.department)
        ).all()
    }
    active = {
        dept: n
        for dept, n in db.execute(
            select(Employee.department, func.count())
            .where(Employee.status == EmployeeStatus.ACTIVE)
            .group_by(Employee.department)
        ).all()
    }
    return [
        DepartmentOut(
            name=dept,
            group=DEPARTMENT_TARGETS[dept].group,
            employee_count=totals.get(dept, 0),
            active_count=active.get(dept, 0),
        )
        for dept in Department
    ]


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db), _: Principal = Depends(require_any_admin)) -> StatsOut:
    by_status = {s.value: 0 for s in EmployeeStatus}
    for st, n in db.execute(select(Employee.status, func.count()).group_by(Employee.status)):
        by_status[st.value] = n
    by_dept = {d.value: 0 for d in Department}
    for dept, n in db.execute(select(Employee.department, func.count()).group_by(Employee.department)):
        by_dept[dept.value] = n
    return StatsOut(
        total_employees=sum(by_status.values()),
        by_status=by_status,
        by_department=by_dept,
        needs_attention=sum(by_status[s.value] for s in _ATTENTION),
    )


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def list_audit_logs(
    actor: str | None = Query(default=None, max_length=128),
    action: str | None = Query(default=None, max_length=64),
    outcome: Outcome | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: Principal = Depends(require_any_admin),
) -> Page[AuditLogOut]:
    stmt = select(AuditLog)
    if actor:
        stmt = stmt.where(AuditLog.actor == actor)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if outcome:
        stmt = stmt.where(AuditLog.outcome == outcome)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(AuditLog.timestamp.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page[AuditLogOut](
        items=[AuditLogOut.model_validate(r) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )
