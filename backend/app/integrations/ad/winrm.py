
"""Active Directory provisioner backed by the restricted JEA WinRM endpoint."""

import json

from pydantic import SecretStr
from pypsrp.client import Client
from pypsrp.powershell import PowerShell, RunspacePool

from app.core.config import Settings
from app.integrations.ad.base import (
    CreateAccountRequest,
    DisableAccountRequest,
    ProvisionResult,
    StepResult,
)
from app.models.enums import ADOperationStatus


class WinRMADProvisioner:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _execute(self, command: str, parameters: dict) -> dict:
        client = Client(
            self.settings.ad_winrm_server,
            username=self.settings.ad_winrm_username,
            password=self.settings.ad_winrm_password.get_secret_value(),
            ssl=True,
            port=self.settings.ad_winrm_port,
            auth="negotiate",
            cert_validation=True,
            connection_timeout=10,
            read_timeout=30,
        )

        with RunspacePool(
            client.wsman,
            configuration_name=self.settings.ad_winrm_configuration_name,
        ) as pool:
            powershell = PowerShell(pool)
            powershell.add_cmdlet(command)

            for name, value in parameters.items():
                powershell.add_parameter(name, value)

            powershell.invoke()

        if powershell.had_errors:
            error_messages = [
                str(error) for error in powershell.streams.error
            ]
            raise RuntimeError(
                "JEA execution failed: " + "; ".join(error_messages)[:300]
            )

        raw = "\n".join(str(item) for item in powershell.output).strip()

        if not raw:
            raise RuntimeError("The JEA endpoint returned an empty response.")

        try:
            result = json.loads(raw)
        except json.JSONDecodeError:
            raise RuntimeError(
                "The JEA endpoint returned an invalid response."
            ) from None

        if not isinstance(result, dict):
            raise RuntimeError(
                "The JEA endpoint returned an unexpected response."
            )

        return result

    @staticmethod
    def _to_result(data: dict) -> ProvisionResult:
        try:
            status = ADOperationStatus(data["status"])
            steps = tuple(
                StepResult(
                    step=str(item["step"]),
                    ok=bool(item["ok"]),
                    message=str(item.get("message", ""))[:200],
                )
                for item in data.get("steps", [])
            )
        except (KeyError, TypeError, ValueError):
            raise RuntimeError(
                "The JEA response did not match the expected format."
            ) from None

        password = data.get("temporary_password")

        return ProvisionResult(
            status=status,
            steps=steps,
            error_summary=(
                str(data["error_summary"])[:200]
                if data.get("error_summary")
                else None
            ),
            temporary_password=SecretStr(password) if password else None,
        )

    def create_account(self, request: CreateAccountRequest) -> ProvisionResult:
        data = self._execute(
            "New-InnovatechEmployee",
            {
                "Username": request.username,
                "FirstName": request.first_name,
                "LastName": request.last_name,
                "Department": request.department.value,
                "JobTitle": request.job_title,
            },
        )
        return self._to_result(data)

    def disable_account(self, request: DisableAccountRequest) -> ProvisionResult:
        data = self._execute(
            "Disable-InnovatechEmployee",
            {
                "Username": request.username,
            },
        )
        return self._to_result(data)
