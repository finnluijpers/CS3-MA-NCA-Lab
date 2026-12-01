from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.security import ALL_ROLES, InvalidToken, Principal, Role
from app.integrations.ad.base import ADProvisioner

_bearer = HTTPBearer(auto_error=False)


def get_provisioner(request: Request) -> ADProvisioner:
    return request.app.state.provisioner


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_current_principal(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Principal:
    if credentials is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return request.app.state.verifier.verify(credentials.credentials)
    except InvalidToken:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


def require_roles(*roles: Role):
    allowed = frozenset(roles)

    def checker(principal: Principal = Depends(get_current_principal)) -> Principal:
        if not principal.roles & allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions")
        return principal

    return checker


# Convenience dependencies used by the routes.
require_any_admin = require_roles(*ALL_ROLES)
require_writer = require_roles(Role.HR_ADMIN, Role.IT_ADMIN)
