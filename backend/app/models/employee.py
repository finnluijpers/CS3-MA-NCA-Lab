import uuid
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import Department, EmployeeStatus

if TYPE_CHECKING:
    from app.models.ad_operation import ADOperation


def utcnow() -> datetime:
    return datetime.now(UTC)


def enum_column(enum_cls: type, length: int) -> Enum:
    """Store enum *values* as plain VARCHAR (portable, no PostgreSQL ENUM type to migrate)."""
    return Enum(
        enum_cls,
        native_enum=False,
        length=length,
        values_callable=lambda e: [m.value for m in e],
    )


class Employee(Base):
    """Employee record. Deliberately has no password field of any kind."""

    __tablename__ = "employees"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    first_name: Mapped[str] = mapped_column(String(64))
    last_name: Mapped[str] = mapped_column(String(64))
    department: Mapped[Department] = mapped_column(enum_column(Department, 16), index=True)
    job_title: Mapped[str] = mapped_column(String(100))
    start_date: Mapped[date] = mapped_column(Date)
    manager: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[EmployeeStatus] = mapped_column(
        enum_column(EmployeeStatus, 32), index=True, default=EmployeeStatus.PENDING
    )
    created_by: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    offboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    offboarded_by: Mapped[str | None] = mapped_column(String(128), nullable=True)

    ad_operations: Mapped[list["ADOperation"]] = relationship(
        back_populates="employee",
        order_by="ADOperation.started_at.desc()",
    )
