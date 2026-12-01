"""Authentication building blocks.

Business logic only ever sees a `Principal` (username + roles). *How* a token is
verified is hidden behind the `TokenVerifier` protocol:

  * DevTokenVerifier   - HS256 tokens minted by the built-in dev login.
  * OIDCTokenVerifier  - RS256 tokens issued by Keycloak, checked against its JWKS.

Switching from dev to Keycloak is therefore an AUTH_MODE / OIDC_* configuration
change; routes, services and tests do not change.
"""
import hmac
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Any, Protocol

import jwt

from app.core.config import Settings

DEV_ISSUER = "innovatech-portal-dev"


class Role(StrEnum):
    HR_ADMIN = "hr_admin"
    IT_ADMIN = "it_admin"


ALL_ROLES = (Role.HR_ADMIN, Role.IT_ADMIN)


class InvalidToken(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    username: str
    roles: frozenset[Role]


class TokenVerifier(Protocol):
    def verify(self, token: str) -> Principal: ...


def extract_roles(claims: dict[str, Any]) -> frozenset[Role]:
    """Accepts both our flat `roles` claim and Keycloak's `realm_access.roles`."""
    raw: list[str] = list(claims.get("roles") or [])
    raw += list((claims.get("realm_access") or {}).get("roles") or [])
    known = {r.value: r for r in Role}
    return frozenset(known[r] for r in raw if r in known)  # unknown roles are ignored


def _principal_from_claims(claims: dict[str, Any]) -> Principal:
    username = claims.get("preferred_username") or claims.get("sub")
    if not username or not isinstance(username, str):
        raise InvalidToken("token has no usable subject")
    return Principal(username=username[:128], roles=extract_roles(claims))


class DevTokenVerifier:
    def __init__(self, secret: str):
        self._secret = secret

    def issue(self, username: str, roles: list[Role], minutes: int) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "iss": DEV_ISSUER,
                "sub": username,
                "preferred_username": username,
                "roles": [r.value for r in roles],
                "iat": now,
                "exp": now + timedelta(minutes=minutes),
            },
            self._secret,
            algorithm="HS256",
        )

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],  # pinned: never trust the token's own "alg"
                issuer=DEV_ISSUER,
                options={"require": ["exp", "iss", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise InvalidToken(str(exc)) from exc
        return _principal_from_claims(claims)


class OIDCTokenVerifier:
    def __init__(self, issuer: str, audience: str, jwks_url: str):
        self._issuer = issuer
        self._audience = audience
        self._jwks = jwt.PyJWKClient(jwks_url, cache_keys=True)

    def verify(self, token: str) -> Principal:
        try:
            key = self._jwks.get_signing_key_from_jwt(token).key
            claims = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["exp", "iss", "sub"]},
            )
        except jwt.PyJWTError as exc:
            raise InvalidToken(str(exc)) from exc
        return _principal_from_claims(claims)


def build_verifier(settings: Settings) -> TokenVerifier:
    if settings.auth_mode == "dev":
        return DevTokenVerifier(settings.jwt_secret.get_secret_value())
    return OIDCTokenVerifier(
        settings.oidc_issuer or "", settings.oidc_audience or "", settings.oidc_jwks_url or ""
    )


# --- Development-only user store ------------------------------------------------

def dev_users(settings: Settings) -> dict[str, tuple[str, list[Role]]]:
    return {
        "hr.admin": (settings.dev_hr_password.get_secret_value(), [Role.HR_ADMIN]),
        "it.admin": (settings.dev_it_password.get_secret_value(), [Role.IT_ADMIN]),
    }


def authenticate_dev_user(settings: Settings, username: str, password: str) -> list[Role] | None:
    entry = dev_users(settings).get(username)
    expected = entry[0] if entry else ""
    # Compare even for unknown users so response time does not reveal valid usernames.
    ok = hmac.compare_digest(password.encode(), expected.encode()) and entry is not None
    return entry[1] if ok and entry else None
