from enum import StrEnum


class Department(StrEnum):
    IT = "IT"
    HR = "HR"
    FINANCE = "Finance"
    SALES = "Sales"


class EmployeeStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    PROVISIONING_FAILED = "provisioning_failed"
    OFFBOARDING = "offboarding"
    OFFBOARDED = "offboarded"
    OFFBOARDING_FAILED = "offboarding_failed"


class ADOperationType(StrEnum):
    CREATE_ACCOUNT = "create_account"
    DISABLE_ACCOUNT = "disable_account"


class ADOperationStatus(StrEnum):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    PARTIAL = "partial"


class Outcome(StrEnum):
    SUCCESS = "success"
    FAILURE = "failure"
