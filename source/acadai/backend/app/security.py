"""Supabase JWT verification for protected routes.

Supabase signs access tokens either with an asymmetric key (RS256/ES256, public
keys published at the project's JWKS endpoint) or, on older projects, with a
shared HS256 secret. Both are supported. The accepted algorithms are pinned per
branch to prevent algorithm-confusion attacks.
"""
import logging
from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient, PyJWTError

from .config import Settings, get_settings

log = logging.getLogger("acadai.auth")
bearer_scheme = HTTPBearer(auto_error=False)
ASYMMETRIC_ALGORITHMS = {"RS256", "ES256"}


@dataclass(frozen=True)
class CurrentUser:
    id: str
    email: str | None
    token: str  # forwarded to Supabase so Row Level Security applies


@lru_cache
def _jwks_client(supabase_url: str) -> PyJWKClient:
    return PyJWKClient(
        f"{supabase_url}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=600
    )


def _unauthorized(detail: str = "Invalid or expired token") -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def decode_token(token: str, settings: Settings) -> dict:
    """Verify signature, expiry, audience and issuer. Raises PyJWTError on failure."""
    algorithm = jwt.get_unverified_header(token).get("alg")
    if algorithm == "HS256":
        if not settings.supabase_jwt_secret:
            raise PyJWTError("HS256 token received but SUPABASE_JWT_SECRET is not configured")
        key: object = settings.supabase_jwt_secret
    elif algorithm in ASYMMETRIC_ALGORITHMS:
        key = _jwks_client(settings.supabase_url).get_signing_key_from_jwt(token).key
    else:
        raise PyJWTError(f"Unsupported token algorithm: {algorithm}")

    return jwt.decode(
        token,
        key,  # type: ignore[arg-type]
        algorithms=[algorithm],
        audience="authenticated",
        issuer=f"{settings.supabase_url}/auth/v1",
        options={"require": ["exp", "sub"]},
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Missing bearer token")
    try:
        # PyJWKClient does blocking network I/O on a cache miss.
        claims = await run_in_threadpool(decode_token, credentials.credentials, settings)
    except PyJWTError as exc:
        log.info("Rejected token: %s", exc)
        raise _unauthorized() from exc
    return CurrentUser(id=claims["sub"], email=claims.get("email"), token=credentials.credentials)
