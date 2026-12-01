"""Development-only login. Mounted only when AUTH_MODE=dev (see app/main.py)."""
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import require_any_admin
from app.core.security import DevTokenVerifier, Principal, authenticate_dev_user

router = APIRouter(prefix="/api/auth", tags=["auth"])  # dev login (dev mode only)
me_router = APIRouter(prefix="/api/auth", tags=["auth"])  # always available


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MeResponse(BaseModel):
    username: str
    roles: list[str]


@router.post("/dev-login", response_model=TokenResponse)
def dev_login(body: LoginRequest, request: Request) -> TokenResponse:
    settings = request.app.state.settings
    roles = authenticate_dev_user(settings, body.username, body.password)
    if roles is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username or password")
    verifier: DevTokenVerifier = request.app.state.verifier
    token = verifier.issue(body.username, roles, settings.access_token_minutes)
    return TokenResponse(access_token=token, expires_in=settings.access_token_minutes * 60)


@me_router.get("/me", response_model=MeResponse)
def me(principal: Principal = Depends(require_any_admin)) -> MeResponse:
    return MeResponse(username=principal.username, roles=sorted(r.value for r in principal.roles))
