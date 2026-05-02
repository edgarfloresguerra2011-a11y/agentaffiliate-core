"""
API Key Management Endpoints.

Developers use these endpoints to:
  - Create API keys for their agents
  - List their active keys (only showing prefix, not full key)
  - Revoke keys
  - Update key permissions and IP whitelists
"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, UUID4
from app.api.deps import get_current_developer, get_client_ip
from app.core.database import get_db
from app.core.api_keys import generate_api_key, get_key_prefix_for_display
from app.core.rate_limiter import check_rate_limit
from app.core.audit import log_audit, AuditAction
from app.core.mfa import verify_totp_code
from app.models.api_key import APIKey
from app.models.developer import Developer

router = APIRouter()


class CreateAPIKeyRequest(BaseModel):
    name: str
    agent_id: UUID4 | None = None
    scopes: list[str] = ["read"]
    allowed_ips: list[str] = []
    mfa_code: str  # MFA is REQUIRED to create API keys


class APIKeyOut(BaseModel):
    id: UUID4
    name: str
    key_prefix: str
    agent_id: UUID4 | None
    scopes: list[str]
    allowed_ips: list[str]
    is_active: bool
    last_used_at: datetime | None
    total_requests: int
    created_at: datetime


class CreateAPIKeyResponse(BaseModel):
    api_key: str  # The FULL key - shown only once
    key_info: APIKeyOut
    warning: str = "Save this key now. It will NEVER be shown again."


class RevokeAPIKeyRequest(BaseModel):
    key_id: UUID4
    mfa_code: str


class UpdateAPIKeyRequest(BaseModel):
    key_id: UUID4
    scopes: list[str] | None = None
    allowed_ips: list[str] | None = None
    name: str | None = None


VALID_SCOPES = ["read", "create_agent", "create_link", "purchase", "webhook", "admin"]


@router.post("/", response_model=CreateAPIKeyResponse)
async def create_api_key(
    data: CreateAPIKeyRequest,
    request: Request,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new API key. Requires MFA verification.
    The full key is returned ONCE. Store it securely.
    """
    client_ip = get_client_ip(request)
    await check_rate_limit(client_ip, "api_key")

    # Verify MFA
    dev_obj = await db.get(Developer, dev.id)
    if not dev_obj.mfa_enabled:
        raise HTTPException(
            status_code=403,
            detail="MFA must be enabled before creating API keys"
        )
    if not verify_totp_code(dev_obj.mfa_secret_encrypted, data.mfa_code):
        raise HTTPException(status_code=401, detail="Invalid MFA code")

    # Validate scopes
    for scope in data.scopes:
        if scope not in VALID_SCOPES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid scope: {scope}. Valid scopes: {VALID_SCOPES}"
            )

    # Generate the key
    raw_key, hashed_key = generate_api_key()
    prefix = get_key_prefix_for_display(raw_key)

    api_key = APIKey(
        developer_id=dev.id,
        key_hash=hashed_key,
        key_prefix=prefix,
        name=data.name,
        agent_id=data.agent_id,
        scopes=data.scopes,
        allowed_ips=data.allowed_ips
    )
    db.add(api_key)

    await log_audit(
        db, AuditAction.API_KEY_CREATED,
        actor_id=str(dev.id),
        resource_type="api_key",
        resource_id=str(api_key.id),
        ip_address=client_ip,
        details={"name": data.name, "scopes": data.scopes}
    )
    await db.commit()

    key_info = APIKeyOut(
        id=api_key.id,
        name=api_key.name,
        key_prefix=prefix,
        agent_id=api_key.agent_id,
        scopes=api_key.scopes,
        allowed_ips=api_key.allowed_ips,
        is_active=True,
        last_used_at=None,
        total_requests=0,
        created_at=api_key.created_at
    )

    return CreateAPIKeyResponse(
        api_key=raw_key,
        key_info=key_info,
        warning="Save this key now. It will NEVER be shown again."
    )


@router.get("/", response_model=list[APIKeyOut])
async def list_api_keys(
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """List all API keys for the current developer (without the actual key)."""
    result = await db.execute(
        select(APIKey)
        .where(APIKey.developer_id == dev.id)
        .where(APIKey.is_active == True)
    )
    keys = result.scalars().all()
    return [
        APIKeyOut(
            id=k.id,
            name=k.name,
            key_prefix=k.key_prefix,
            agent_id=k.agent_id,
            scopes=k.scopes,
            allowed_ips=k.allowed_ips,
            is_active=k.is_active,
            last_used_at=k.last_used_at,
            total_requests=k.total_requests,
            created_at=k.created_at
        )
        for k in keys
    ]


@router.post("/revoke")
async def revoke_api_key(
    data: RevokeAPIKeyRequest,
    request: Request,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """Revoke an API key. Requires MFA verification."""
    dev_obj = await db.get(Developer, dev.id)
    if not verify_totp_code(dev_obj.mfa_secret_encrypted, data.mfa_code):
        raise HTTPException(status_code=401, detail="Invalid MFA code")

    api_key = await db.get(APIKey, data.key_id)
    if not api_key or api_key.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="API Key not found")

    api_key.is_active = False
    api_key.revoked_at = datetime.now(timezone.utc)

    await log_audit(
        db, AuditAction.API_KEY_REVOKED,
        actor_id=str(dev.id),
        resource_type="api_key",
        resource_id=str(api_key.id),
        ip_address=get_client_ip(request),
        severity="warning"
    )
    await db.commit()

    return {"status": "API Key revoked successfully"}


@router.put("/update")
async def update_api_key(
    data: UpdateAPIKeyRequest,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """Update API key scopes, IP whitelist, or name."""
    api_key = await db.get(APIKey, data.key_id)
    if not api_key or api_key.developer_id != dev.id:
        raise HTTPException(status_code=404, detail="API Key not found")
    if not api_key.is_active:
        raise HTTPException(status_code=400, detail="Cannot update a revoked key")

    if data.scopes is not None:
        for scope in data.scopes:
            if scope not in VALID_SCOPES:
                raise HTTPException(status_code=400, detail=f"Invalid scope: {scope}")
        api_key.scopes = data.scopes

    if data.allowed_ips is not None:
        api_key.allowed_ips = data.allowed_ips

    if data.name is not None:
        api_key.name = data.name

    await db.commit()
    return {"status": "API Key updated"}
