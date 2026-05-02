"""
Conversion webhook endpoint - HARDENED with HMAC signature verification.
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.conversion import Conversion
from app.models.link import AffiliateLink
from app.models.agent import Agent
from app.services.tracking import process_conversion
from app.core.database import get_db
from app.core.webhook_security import verify_webhook_signature
from app.core.rate_limiter import check_rate_limit
from app.core.audit import log_audit, AuditAction
from app.core.config import settings
from app.api.deps import get_client_ip
from sqlalchemy import select
import pydantic, json

router = APIRouter()

class ConversionWebhook(pydantic.BaseModel):
    event_id: str
    link_code: str
    amount_cents: int
    click_timestamp: str | None = None

@router.post("/webhook")
async def receive_conversion(request: Request, background_tasks: BackgroundTasks,
                              db: AsyncSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    await check_rate_limit(client_ip, "webhook")
    body = await request.body()
    sig = request.headers.get("X-Webhook-Signature", "")
    ts = request.headers.get("X-Webhook-Timestamp", "")
    if not sig or not ts:
        await log_audit(db, AuditAction.WEBHOOK_SIGNATURE_INVALID, actor_type="webhook",
                        ip_address=client_ip, details={"reason": "missing_headers"}, severity="critical")
        await db.commit()
        raise HTTPException(status_code=401, detail="Missing signature headers")
    webhook_secret = getattr(settings, "WEBHOOK_SECRET", settings.SECRET_KEY)
    try:
        verify_webhook_signature(body, sig, ts, webhook_secret)
    except HTTPException:
        await log_audit(db, AuditAction.WEBHOOK_SIGNATURE_INVALID, actor_type="webhook",
                        ip_address=client_ip, details={"reason": "invalid_sig"}, severity="critical")
        await db.commit()
        raise
    webhook = ConversionWebhook(**json.loads(body))
    link_r = await db.execute(select(AffiliateLink).where(AffiliateLink.unique_code == webhook.link_code))
    link = link_r.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Link not found")
    dup = await db.execute(select(Conversion).where(Conversion.advertiser_event_id == webhook.event_id))
    if dup.scalar_one_or_none():
        return {"status": "duplicate"}
    conv = Conversion(link_id=link.id, agent_id=link.agent_id, advertiser_event_id=webhook.event_id,
                      amount_cents=webhook.amount_cents, click_timestamp=webhook.click_timestamp, status="pending")
    db.add(conv)
    await log_audit(db, AuditAction.CONVERSION_RECEIVED, actor_type="webhook", resource_type="conversion",
                    resource_id=str(conv.id), ip_address=client_ip,
                    details={"event_id": webhook.event_id, "amount": webhook.amount_cents})
    await db.commit()
    background_tasks.add_task(process_conversion, conv.id)
    return {"status": "received", "conversion_id": str(conv.id)}

@router.get("/")
async def list_conversions(
    db: AsyncSession = Depends(get_db),
    dev = Depends(get_current_developer)
):
    """List conversions for the current developer's agents."""
    result = await db.execute(
        select(Conversion)
        .join(Agent, Conversion.agent_id == Agent.id)
        .where(Agent.developer_id == dev.id)
        .order_by(Conversion.conversion_timestamp.desc())
    )
    return result.scalars().all()
