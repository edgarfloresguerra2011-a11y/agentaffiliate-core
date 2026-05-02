"""
Stripe Webhook Endpoint.
Receives payment confirmations and updates our database.
"""
from fastapi import APIRouter, Request, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.config import settings
from app.core.audit import log_audit, AuditAction
from app.services.stripe_service import verify_stripe_webhook_signature
from app.models.marketplace import MarketplaceOrder
from app.models.developer import Developer
from fastapi import Depends

router = APIRouter()

STRIPE_WEBHOOK_SECRET = getattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test")

@router.post("/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    payload = await request.body()
    sig_header = request.headers.get("Stripe-Signature", "")
    event = verify_stripe_webhook_signature(payload, sig_header, STRIPE_WEBHOOK_SECRET)
    if not event:
        raise HTTPException(status_code=400, detail="Invalid Stripe signature")

    event_type = event.get("type", "")
    data = event.get("data", {}).get("object", {})

    if event_type == "checkout.session.completed":
        order_id = data.get("metadata", {}).get("order_id")
        if order_id:
            result = await db.execute(
                select(MarketplaceOrder).where(MarketplaceOrder.id == order_id))
            order = result.scalar_one_or_none()
            if order:
                order.status = "completed"
                await log_audit(db, AuditAction.PURCHASE_COMPLETED,
                    actor_id=str(order.developer_id), resource_type="order",
                    resource_id=order_id, details={"stripe_event": event_type})
                await db.commit()

    elif event_type == "transfer.paid":
        payout_id = data.get("metadata", {}).get("payout_id")
        if payout_id:
            await log_audit(db, AuditAction.PAYOUT_PROCESSED,
                resource_type="payout", resource_id=payout_id,
                details={"stripe_event": event_type})
            await db.commit()

    return {"status": "ok"}
