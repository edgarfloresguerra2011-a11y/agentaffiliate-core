"""
Auth endpoints with full security:
  - Rate-limited login/signup
  - Account lockout after failed attempts
  - MFA setup and verification
  - Audit logging
"""
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.auth import SignupRequest, Token
from app.models.developer import Developer
from app.core.security import hash_password, verify_password, create_access_token
from app.core.database import get_db
from app.core.rate_limiter import check_rate_limit, block_ip
from app.core.audit import log_audit, AuditAction
from app.core.mfa import (
    generate_totp_secret, encrypt_totp_secret, verify_totp_code,
    generate_provisioning_uri, generate_qr_code_base64
)
from app.api.deps import get_current_developer, get_client_ip
from sqlalchemy import select
from pydantic import BaseModel

router = APIRouter()

# Max failed login attempts before lockout
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_MINUTES = 30


@router.post("/signup", response_model=Token)
async def signup(data: SignupRequest, request: Request, db: AsyncSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    await check_rate_limit(client_ip, "signup")

    result = await db.execute(select(Developer).where(Developer.email == data.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    dev = Developer(
        email=data.email,
        hashed_password=hash_password(data.password),
        legal_name=data.legal_name,
        is_company=data.is_company,
        ein=data.ein
    )
    db.add(dev)
    await db.commit()

    await log_audit(
        db, AuditAction.SIGNUP,
        actor_id=str(dev.id),
        ip_address=client_ip,
        user_agent=request.headers.get("User-Agent"),
        details={"email": data.email}
    )
    await db.commit()

    token = create_access_token({"sub": str(dev.id)})
    return Token(access_token=token, token_type="bearer")


@router.post("/login", response_model=Token)
async def login(email: str, password: str, request: Request,
                db: AsyncSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    await check_rate_limit(client_ip, "login")

    result = await db.execute(select(Developer).where(Developer.email == email))
    dev = result.scalar_one_or_none()

    if not dev:
        await log_audit(
            db, AuditAction.LOGIN_FAILED,
            ip_address=client_ip,
            details={"email": email, "reason": "email_not_found"},
            severity="warning"
        )
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Check account lockout
    if dev.locked_until and dev.locked_until > datetime.now(timezone.utc):
        remaining = (dev.locked_until - datetime.now(timezone.utc)).seconds // 60
        raise HTTPException(
            status_code=423,
            detail=f"Account locked. Try again in {remaining} minutes."
        )

    if not verify_password(password, dev.hashed_password):
        # Increment failed attempts
        dev.failed_login_attempts += 1

        if dev.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            dev.locked_until = datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_DURATION_MINUTES)
            await block_ip(client_ip, LOCKOUT_DURATION_MINUTES * 60)

            await log_audit(
                db, AuditAction.LOGIN_FAILED,
                actor_id=str(dev.id),
                ip_address=client_ip,
                details={
                    "reason": "account_locked",
                    "attempts": dev.failed_login_attempts
                },
                severity="critical"
            )

        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Successful login - reset failed attempts
    dev.failed_login_attempts = 0
    dev.locked_until = None
    dev.last_login_at = datetime.now(timezone.utc)
    dev.last_login_ip = client_ip

    await log_audit(
        db, AuditAction.LOGIN_SUCCESS,
        actor_id=str(dev.id),
        ip_address=client_ip,
        user_agent=request.headers.get("User-Agent")
    )
    await db.commit()

    token = create_access_token({"sub": str(dev.id)})
    return Token(access_token=token, token_type="bearer")


# ────────────────────────── MFA Endpoints ──────────────────────────

class MFASetupResponse(BaseModel):
    secret: str
    qr_code_base64: str
    provisioning_uri: str

class MFAVerifyRequest(BaseModel):
    code: str

class MFAStatusResponse(BaseModel):
    mfa_enabled: bool


@router.post("/mfa/setup", response_model=MFASetupResponse)
async def setup_mfa(
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """
    Generate a new TOTP secret and QR code for the developer.
    The secret is NOT saved yet - the developer must verify a code first.
    """
    if dev.mfa_enabled:
        raise HTTPException(status_code=400, detail="MFA is already enabled")

    secret = generate_totp_secret()
    provisioning_uri = generate_provisioning_uri(secret, dev.email)
    qr_code = generate_qr_code_base64(provisioning_uri)

    # Temporarily store the secret (encrypted) - will be confirmed on verify
    dev_obj = await db.get(Developer, dev.id)
    dev_obj.mfa_secret_encrypted = encrypt_totp_secret(secret)
    await db.commit()

    return MFASetupResponse(
        secret=secret,
        qr_code_base64=qr_code,
        provisioning_uri=provisioning_uri
    )


@router.post("/mfa/verify")
async def verify_and_enable_mfa(
    data: MFAVerifyRequest,
    request: Request,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """
    Verify the TOTP code from the authenticator app and enable MFA.
    This confirms the developer has correctly set up their authenticator.
    """
    dev_obj = await db.get(Developer, dev.id)

    if not dev_obj.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="Run /mfa/setup first")

    if not verify_totp_code(dev_obj.mfa_secret_encrypted, data.code):
        raise HTTPException(status_code=400, detail="Invalid TOTP code")

    dev_obj.mfa_enabled = True

    await log_audit(
        db, AuditAction.MFA_ENABLED,
        actor_id=str(dev.id),
        ip_address=get_client_ip(request),
        severity="info"
    )
    await db.commit()

    return {"status": "MFA enabled successfully"}


@router.get("/me")
async def get_me(dev: Developer = Depends(get_current_developer), db: AsyncSession = Depends(get_db)):
    """Get current developer profile."""
    # Re-fetch to get latest wallet balance
    dev_obj = await db.get(Developer, dev.id)
    return dev_obj

@router.post("/logout")
async def logout():
    return {"message": "Successfully logged out"}


@router.post("/mfa/validate")
async def validate_mfa_code(
    data: MFAVerifyRequest,
    request: Request,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """
    Validate a TOTP code for sensitive operations.
    Returns a short-lived MFA session token.
    """
    dev_obj = await db.get(Developer, dev.id)

    if not dev_obj.mfa_enabled or not dev_obj.mfa_secret_encrypted:
        raise HTTPException(status_code=400, detail="MFA is not enabled")

    if not verify_totp_code(dev_obj.mfa_secret_encrypted, data.code):
        await log_audit(
            db, AuditAction.MFA_FAILED,
            actor_id=str(dev.id),
            ip_address=get_client_ip(request),
            severity="warning"
        )
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid TOTP code")

    await log_audit(
        db, AuditAction.MFA_VERIFIED,
        actor_id=str(dev.id),
        ip_address=get_client_ip(request)
    )
    await db.commit()

    # Return a short-lived token that proves MFA was verified
    mfa_token = create_access_token({
        "sub": str(dev.id),
        "mfa_verified": True,
        "type": "mfa_session"
    })
    return {"mfa_token": mfa_token, "expires_in": 300}


@router.get("/mfa/status", response_model=MFAStatusResponse)
async def mfa_status(dev: Developer = Depends(get_current_developer)):
    return MFAStatusResponse(mfa_enabled=dev.mfa_enabled)
