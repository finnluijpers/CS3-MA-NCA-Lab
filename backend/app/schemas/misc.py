import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import Department, Outcome


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    timestamp: datetime
    actor: str
    action: str
    target_type: str
    target_id: str | None
    outcome: Outcome
    detail: dict | None


class DepartmentOut(BaseModel):
    name: Department
    group: str
    employee_count: int
    active_count: int


class StatsOut(BaseModel):
    total_employees: int
    by_status: dict[str, int]
    by_department: dict[str, int]
    needs_attention: int  # provisioning_failed + offboarding_failed


class HealthOut(BaseModel):
    status: str
    database: str
    ad_mode: str
