"""
Authentication Dependencies.

This module provides two authentication paths:
  1. JWT (for developers using the web dashboard)
  2. API Key (for agents making programmatic requests)

Both paths extract the actor identity and attach it to the request.
API Key auth also enforces:
  - Key expiration
  - IP whitelist
  - Scope verification
  - Usage tracking
"""
from datetime import datetime, timezone
from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import OAuth2PasswordBearer, APIKeyHeader
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import decode_token
from app.core.api_keys import hash_api_key, validate_key_format
from app.core.rate_limiter import is_ip_blocked
from app.models.developer import Developer
from app.models.api_key import APIKey
from app.models.agent import Agent
from sqlalchemy import select

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_client_ip(request: Request) -> str:
    """Extract the real client IP, considering proxies."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _check_ip_blocked(request: Request):
    """Middleware-like check for blocked IPs."""
    ip = get_client_ip(request)
    if await is_ip_blocked(ip):
        raise HTTPException(
            status_code=403,
            detail="Your IP has been temporarily blocked due to suspicious activity"
        )


async def get_current_developer(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> Developer:
    """
    Authenticate a developer via JWT token.
    Used for dashboard/web interactions.
    """
    await _check_ip_blocked(request)

    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    payload = decode_token(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    developer_id = payload["sub"]
    result = await db.execute(select(Developer).where(Developer.id == developer_id))
    dev = result.scalar_one_or_none()

    if not dev:
        raise HTTPException(status_code=401, detail="Developer not found")

    # Check if account is locked
    if dev.locked_until and dev.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=423,
            detail="Account is temporarily locked. Try again later."
        )

    return dev


async def get_current_developer_via_api_key(
    request: Request,
    raw_key: str | None = Security(api_key_header),
    db: AsyncSession = Depends(get_db)
) -> tuple[Developer, APIKey]:
    """
    Authenticate via API Key.
    Used by agents making programmatic requests.
    Returns both the developer and the API key record.
    """
    await _check_ip_blocked(request)

    if not raw_key:
        raise HTTPException(status_code=401, detail="API Key required")

    if not validate_key_format(raw_key):
        raise HTTPException(status_code=401, detail="Invalid API Key format")

    # Hash the key and look it up
    key_hash = hash_api_key(raw_key)
    result = await db.execute(select(APIKey).where(APIKey.key_hash == key_hash))
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API Key")

    # Check if key is active
    if not api_key.is_active:
        raise HTTPException(status_code=401, detail="API Key has been revoked")

    # Check expiration
    if api_key.expires_at and api_key.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="API Key has expired")

    # Check IP whitelist
    client_ip = get_client_ip(request)
    if api_key.allowed_ips and len(api_key.allowed_ips) > 0:
        if client_ip not in api_key.allowed_ips:
            raise HTTPException(
                status_code=403,
                detail=f"IP {client_ip} not allowed for this API Key"
            )

    # Update usage tracking
    api_key.last_used_at = datetime.now(timezone.utc)
    api_key.last_used_ip = client_ip
    api_key.total_requests += 1

    # Fetch the developer
    dev = await db.get(Developer, api_key.developer_id)
    if not dev:
        raise HTTPException(status_code=401, detail="Developer not found for this API Key")

    await db.commit()
    return dev, api_key


def require_scope(required_scope: str):
    """
    Dependency factory that checks if the API key has the required scope.
    Usage: Depends(require_scope("purchase"))
    """
    async def _check_scope(
        auth: tuple[Developer, APIKey] = Depends(get_current_developer_via_api_key)
    ) -> tuple[Developer, APIKey]:
        dev, api_key = auth
        if required_scope not in api_key.scopes and "admin" not in api_key.scopes:
            raise HTTPException(
                status_code=403,
                detail=f"API Key does not have '{required_scope}' permission"
            )
        return dev, api_key
    return _check_scope


def require_mfa(
    dev: Developer = Depends(get_current_developer),
):
    """
    Dependency that ensures the developer has MFA enabled.
    Used for sensitive operations like payouts.
    """
    if not dev.mfa_enabled:
        raise HTTPException(
            status_code=403,
            detail="MFA must be enabled for this operation. "
                   "Enable it at /api/v1/auth/mfa/setup"
        )
    return dev
