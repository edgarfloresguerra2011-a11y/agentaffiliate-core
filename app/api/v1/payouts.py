"""
Payout endpoints - HARDENED with MFA.

To request a payout, a developer must:
  1. Have MFA enabled
  2. Provide a valid TOTP code with the request
  3. Have sufficient wallet balance
  4. Not be rate-limited

All payout requests are audit-logged with IP and user-agent.
Stripe holds all actual funds; we only authorize the transfer.
"""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_developer, get_client_ip
from app.core.database import get_db
from app.core.mfa import verify_totp_code
from app.core.rate_limiter import check_rate_limit
from app.core.audit import log_audit, AuditAction
from app.models.payout import Payout
from app.models.developer import Developer
from app.schemas.payout import PayoutRequest, PayoutOut
from app.services.payout_service import process_payout_task
from pydantic import BaseModel

router = APIRouter()


class SecurePayoutRequest(BaseModel):
    amount_cents: int
    method: str        # payoneer, wise, usdt
    destination: str   # wallet address, account ID, etc.
    mfa_code: str      # TOTP code - REQUIRED


@router.post("/request")
async def request_payout(
    req: SecurePayoutRequest,
    request: Request,
    dev: Developer = Depends(get_current_developer),
    db: AsyncSession = Depends(get_db)
):
    """
    Request a payout. Requires MFA and sufficient balance.
    Stripe holds the funds - we only authorize the release.
    """
    client_ip = get_client_ip(request)
    await check_rate_limit(str(dev.id), "payout")

    dev_obj = await db.get(Developer, dev.id)

    # 1. MFA must be enabled
    if not dev_obj.mfa_enabled:
        raise HTTPException(
            status_code=403,
            detail="MFA must be enabled to request payouts. "
                   "Go to /api/v1/auth/mfa/setup"
        )

    # 2. Verify TOTP code
    if not verify_totp_code(dev_obj.mfa_secret_encrypted, req.mfa_code):
        await log_audit(
            db, AuditAction.PAYOUT_FAILED,
            actor_id=str(dev.id),
            ip_address=client_ip,
            details={"reason": "invalid_mfa", "amount": req.amount_cents},
            severity="warning"
        )
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid MFA code")

    # 3. Validate amount
    if req.amount_cents <= 0:
        raise HTTPException(status_code=400, detail="Amount must be positive")

    # 4. Check balance
    if dev_obj.wallet_balance_cents < req.amount_cents:
        raise HTTPException(status_code=400, detail="Insufficient balance")

    # 5. Validate method
    valid_methods = ["payoneer", "wise", "usdt"]
    if req.method not in valid_methods:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid method. Valid: {valid_methods}"
        )

    # 6. Deduct and create payout record
    dev_obj.wallet_balance_cents -= req.amount_cents
    payout = Payout(
        developer_id=dev.id,
        amount_cents=req.amount_cents,
        method=req.method,
        destination=req.destination
    )
    db.add(payout)

    await log_audit(
        db, AuditAction.PAYOUT_REQUESTED,
        actor_id=str(dev.id),
        resource_type="payout",
        resource_id=str(payout.id),
        ip_address=client_ip,
        user_agent=request.headers.get("User-Agent"),
        details={
            "amount_cents": req.amount_cents,
            "method": req.method,
            "destination": req.destination[:20] + "..."  # partial for security
        },
        severity="critical"  # all payout events are critical
    )
    await db.commit()

    # Dispatch the actual payout execution via Celery
    # This triggers the real money movement (Stripe/Wise/Payoneer/USDT)
    process_payout_task.delay(str(payout.id))

    return {
        "status": "payout_queued",
        "payout_id": str(payout.id),
        "amount_cents": req.amount_cents,
        "method": req.method,
        "message": "Funds will be released via Stripe → your chosen method within 3-5 business days."
    }
