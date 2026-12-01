import re
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import ADOperationStatus, ADOperationType, Department, EmployeeStatus
from app.services.usernames import base_username

# Unicode letters, plus space, apostrophe and hyphen inside the name. No digits or symbols.
_NAME_RE = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ '\-]){0,63}$")
# Free text shown in the UI; no shell/LDAP metacharacters such as ; | & $ ` < > " \ { } * =
_TEXT_RE = re.compile(r"^[\w][\w ./(),'+\-]{0,99}$")

T = TypeVar("T")


class EmployeeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    first_name: str = Field(min_length=1, max_length=64)
    last_name: str = Field(min_length=1, max_length=64)
    department: Department
    job_title: str = Field(min_length=2, max_length=100)
    start_date: date
    manager: str | None = Field(default=None, max_length=100)

    @field_validator("first_name", "last_name")
    @classmethod
    def _valid_name(cls, v: str) -> str:
        if not _NAME_RE.fullmatch(v):
            raise ValueError("may only contain letters, spaces, apostrophes and hyphens")
        return v

    @field_validator("job_title")
    @classmethod
    def _valid_title(cls, v: str) -> str:
        if not _TEXT_RE.fullmatch(v):
            raise ValueError("contains characters that are not allowed")
        return v

    @field_validator("manager")
    @classmethod
    def _valid_manager(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        if not _TEXT_RE.fullmatch(v):
            raise ValueError("contains characters that are not allowed")
        return v

    @field_validator("start_date")
    @classmethod
    def _sane_start_date(cls, v: date) -> date:
        today = datetime.now(UTC).date()
        if v < today - timedelta(days=365) or v > today + timedelta(days=730):
            raise ValueError("must be within one year in the past and two years in the future")
        return v

    @model_validator(mode="after")
    def _name_yields_account_name(self) -> "EmployeeCreate":
        # Reject names that cannot produce an ASCII account name (e.g. only non-Latin letters).
        base_username(self.first_name, self.last_name)  # ValueError -> 422
        return self


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    first_name: str
    last_name: str
    department: Department
    job_title: str
    start_date: date
    manager: str | None
    status: EmployeeStatus
    created_by: str
    created_at: datetime
    updated_at: datetime
    offboarded_at: datetime | None
    offboarded_by: str | None


class ADOperationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    operation: ADOperationType
    status: ADOperationStatus
    requested_by: str
    error_summary: str | None
    started_at: datetime
    finished_at: datetime | None
    # Per-step technical detail. Only populated for IT administrators.
    steps: list[dict] | None = None


class EmployeeDetail(EmployeeOut):
    ad_operations: list[ADOperationOut]


class LifecycleResult(BaseModel):
    """Returned by onboard/offboard. `employee.status` and `operation.status` carry the outcome."""

    employee: EmployeeOut
    operation: ADOperationOut
    # Present only on fully successful onboarding, once, and only if REVEAL_TEMP_PASSWORD=true.
    temporary_password: str | None = None


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
