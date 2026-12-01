"""Mock AD provisioner: simulates the real script's steps without touching AD.

Failure simulation (so error handling can be demonstrated and tested):
  * create: last name starting with "Fail"    -> FAILED at the account-creation step
  * create: last name starting with "Partial" -> account created, group assignment fails (PARTIAL)
  * disable: username containing "fail"       -> FAILED
  * disable: username containing "partial"    -> account disabled, group removal fails (PARTIAL)
"""
import secrets
import string
import threading

from pydantic import SecretStr

from app.integrations.ad.allowlist import BASE_GROUP, target_for, validate_username
from app.integrations.ad.base import (
    CreateAccountRequest,
    DisableAccountRequest,
    ProvisionResult,
    StepResult,
)
from app.models.enums import ADOperationStatus

_SYMBOLS = "!@#$%^&*-_=+"


def generate_temporary_password(length: int = 16) -> str:
    """Cryptographically random; always satisfies a typical AD complexity policy."""
    pools = [string.ascii_uppercase, string.ascii_lowercase, string.digits, _SYMBOLS]
    chars = [secrets.choice(p) for p in pools]
    alphabet = "".join(pools)
    chars += [secrets.choice(alphabet) for _ in range(length - len(chars))]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


class MockADProvisioner:
    def __init__(self) -> None:
        self._accounts: set[str] = set()
        self._lock = threading.Lock()

    def create_account(self, request: CreateAccountRequest) -> ProvisionResult:
        validate_username(request.username)
        target = target_for(request.department)

        if request.last_name.lower().startswith("fail"):
            return ProvisionResult(
                status=ADOperationStatus.FAILED,
                steps=(StepResult("create_user", False, "Simulated directory error"),),
                error_summary="Simulated failure while creating the AD user",
            )

        with self._lock:
            if request.username in self._accounts:
                return ProvisionResult(
                    status=ADOperationStatus.FAILED,
                    steps=(StepResult("create_user", False, "Account already exists"),),
                    error_summary="An AD account with this username already exists",
                )
            self._accounts.add(request.username)

        steps = [StepResult("create_user", True, f"Created in {target.ou_dn}")]

        if request.last_name.lower().startswith("partial"):
            steps.append(StepResult("add_to_group", False, f"Could not add to {target.group}"))
            return ProvisionResult(
                status=ADOperationStatus.PARTIAL,
                steps=tuple(steps),
                error_summary=(
                    f"Account created but group membership failed ({target.group}); "
                    "manual review in Active Directory required"
                ),
            )

        steps.append(StepResult("add_to_group", True, target.group))
        steps.append(StepResult("add_to_group", True, BASE_GROUP))
        return ProvisionResult(
            status=ADOperationStatus.SUCCEEDED,
            steps=tuple(steps),
            temporary_password=SecretStr(generate_temporary_password()),
        )

    def disable_account(self, request: DisableAccountRequest) -> ProvisionResult:
        validate_username(request.username)
        name = request.username.lower()

        if "fail" in name:
            return ProvisionResult(
                status=ADOperationStatus.FAILED,
                steps=(StepResult("disable_user", False, "Simulated directory error"),),
                error_summary="Simulated failure while disabling the AD user",
            )

        steps = [StepResult("disable_user", True, "Account disabled")]
        if "partial" in name:
            steps.append(StepResult("remove_groups", False, "Could not remove group memberships"))
            return ProvisionResult(
                status=ADOperationStatus.PARTIAL,
                steps=tuple(steps),
                error_summary=(
                    "Account disabled but group memberships were not removed; "
                    "manual review in Active Directory required"
                ),
            )

        with self._lock:
            self._accounts.discard(request.username)
        steps.append(StepResult("remove_groups", True, "Removed from department and base groups"))
        return ProvisionResult(status=ADOperationStatus.SUCCEEDED, steps=tuple(steps))
