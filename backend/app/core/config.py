from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "postgresql+psycopg://innovatech:innovatech@localhost:5432/innovatech"
    cors_origins: list[str] = ["http://localhost:5173"]

    # Authentication ---------------------------------------------------------
    auth_mode: Literal["dev", "oidc"] = "dev"
    jwt_secret: SecretStr = SecretStr("")  # dev tokens only
    access_token_minutes: int = 60
    dev_hr_password: SecretStr = SecretStr("")
    dev_it_password: SecretStr = SecretStr("")
    oidc_issuer: str | None = None
    oidc_audience: str | None = None
    oidc_jwks_url: str | None = None

    # Active Directory -------------------------------------------------------
    ad_mode: Literal["mock", "real"] = "mock"
    reveal_temp_password: bool = True

    # Active Directory - WinRM / JEA
    ad_winrm_server: str = "dc01.innovatech.local"
    ad_winrm_port: int = 5986
    ad_winrm_username: str = r"INNOVATECH\svc_adprovisioner"
    ad_winrm_password: SecretStr = SecretStr("")
    ad_winrm_configuration_name: str = "InnovatechADProvisioning"
    ad_winrm_ca_cert: str = "/etc/ssl/certs/dc01-winrm-ca.crt"

    @model_validator(mode="after")
    def _check_auth_config(self) -> "Settings":
        if self.auth_mode == "dev":
            if self.environment == "production":
                raise ValueError("AUTH_MODE=dev is not allowed when ENVIRONMENT=production")
            if len(self.jwt_secret.get_secret_value()) < 32:
                raise ValueError("JWT_SECRET must be at least 32 characters when AUTH_MODE=dev")
            for name in ("dev_hr_password", "dev_it_password"):
                if len(getattr(self, name).get_secret_value()) < 12:
                    raise ValueError(f"{name.upper()} must be at least 12 characters")
        else:
            missing = [
                n for n in ("oidc_issuer", "oidc_audience", "oidc_jwks_url") if not getattr(self, n)
            ]
            if missing:
                raise ValueError(f"AUTH_MODE=oidc requires: {', '.join(m.upper() for m in missing)}")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
