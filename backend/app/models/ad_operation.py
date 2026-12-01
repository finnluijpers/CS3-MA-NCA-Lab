import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.employee import Employee, enum_column, utcnow
from app.models.enums import ADOperationStatus, ADOperationType


class ADOperation(Base):
    """One attempt to change Active Directory. Makes partial failures visible."""

    __tablename__ = "ad_operations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("employees.id", ondelete="RESTRICT"), index=True
    )
    operation: Mapped[ADOperationType] = mapped_column(enum_column(ADOperationType, 32))
    status: Mapped[ADOperationStatus] = mapped_column(
        enum_column(ADOperationStatus, 16), default=ADOperationStatus.PENDING
    )
    requested_by: Mapped[str] = mapped_column(String(128))
    error_summary: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Sanitised per-step results: [{"step": "...", "ok": true, "message": "..."}]
    steps: Mapped[list | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    employee: Mapped[Employee] = relationship(back_populates="ad_operations")
