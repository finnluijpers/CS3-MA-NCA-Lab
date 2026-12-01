"""Contract between the application and Active Directory.

The API layer depends only on this module. `MockADProvisioner` implements it today;
a JEA/PowerShell implementation will satisfy the same contract in Stage 6.

Password handling: the temporary password is generated on the AD side of the
boundary (inside the mock now, inside the JEA script later). The application never
accepts a password from a user, never stores one, and only passes it through memory
once, as a `SecretStr` that masks itself in repr() and in logs.
"""
from dataclasses import dataclass, field
from typing import Protocol

from pydantic import SecretStr

from app.models.enums import ADOperationStatus, Department


@dataclass(frozen=True)
class CreateAccountRequest:
    username: str
    first_name: str
    last_name: str
    department: Department
    job_title: str


@dataclass(frozen=True)
class DisableAccountRequest:
    username: str


@dataclass(frozen=True)
class StepResult:
    step: str
    ok: bool
    message: str = ""


@dataclass(frozen=True)
class ProvisionResult:
    status: ADOperationStatus  # SUCCEEDED, FAILED or PARTIAL
    steps: tuple[StepResult, ...] = ()
    error_summary: str | None = None
    # In-memory only. Never persisted, never logged (repr=False + SecretStr).
    temporary_password: SecretStr | None = field(default=None, repr=False)

    @property
    def succeeded(self) -> bool:
        return self.status is ADOperationStatus.SUCCEEDED


class ADProvisioner(Protocol):
    def create_account(self, request: CreateAccountRequest) -> ProvisionResult: ...

    def disable_account(self, request: DisableAccountRequest) -> ProvisionResult: ...
