"""The only places in the codebase that know AD names. Everything is a fixed constant.

Callers pass a `Department` enum member, never a free-text OU or group name, so a
request can only ever target the four approved OUs and their groups.
"""
import re
from dataclasses import dataclass

from app.models.enums import ADOperationType, Department

BASE_GROUP = "GG_Employees"
_OU_SUFFIX = "OU=Employees,OU=Innovatech,DC=innovatech,DC=local"

# sAMAccountName: lowercase letters, dots, digits; max 20 chars (AD limit).
USERNAME_RE = re.compile(r"^[a-z][a-z0-9.]{1,19}$")


@dataclass(frozen=True)
class DepartmentTarget:
    ou_dn: str
    group: str


DEPARTMENT_TARGETS: dict[Department, DepartmentTarget] = {
    Department.IT: DepartmentTarget(f"OU=IT,{_OU_SUFFIX}", "GG_IT"),
    Department.HR: DepartmentTarget(f"OU=HR,{_OU_SUFFIX}", "GG_HR"),
    Department.FINANCE: DepartmentTarget(f"OU=Finance,{_OU_SUFFIX}", "GG_Finance"),
    Department.SALES: DepartmentTarget(f"OU=Sales,{_OU_SUFFIX}", "GG_Sales"),
}

ALLOWED_OPERATIONS = frozenset(ADOperationType)


def validate_username(username: str) -> str:
    if not USERNAME_RE.fullmatch(username):
        raise ValueError("username is not a valid, approved account name")
    return username


def target_for(department: Department) -> DepartmentTarget:
    try:
        return DEPARTMENT_TARGETS[Department(department)]
    except (KeyError, ValueError):
        raise ValueError("department is not approved for provisioning") from None
