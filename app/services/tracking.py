"""
Conversion processing service.

BUG FIX:
  - Bug 3: payout_amount_cents was hardcoded to 12% of amount.
    Now reads the developer_payout_pct from the Offer model associated
    with the conversion's campaign, so each program has its own rate.
  - Fixed: click_timestamp now comes from our Click model, not from
    the advertiser's webhook payload.
"""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session
from app.models.conversion import Conversion
from app.models.agent import Agent
from app.models.link import AffiliateLink
from app.models.offer import Offer
from app.models.click import Click
from app.core.antifraud import calculate_quality_score, should_pause_agent, AgentStatus
from app.core.audit import log_audit, AuditAction


async def process_conversion(conversion_id: str):
    async with async_session() as db:
        conv = await db.get(Conversion, conversion_id)
        if not conv:
            return

        agent = await db.get(Agent, conv.agent_id)
        if not agent:
            return

        # ─── Get the REAL click timestamp from our system ───
        # Find the most recent click for this link (our timestamp, not the advertiser's)
        if conv.link_id:
            click_result = await db.execute(
                select(Click)
                .where(Click.link_id == conv.link_id)
                .order_by(Click.clicked_at.desc())
                .limit(1)
            )
            our_click = click_result.scalar_one_or_none()

            if our_click:
                # Use OUR click timestamp for antifraud, overriding whatever
                # the advertiser sent in their webhook
                conv.click_timestamp = our_click.clicked_at

        # ─── Antifraud: click-to-conversion delta ───
        if conv.click_timestamp:
            delta_seconds = (
                conv.conversion_timestamp - conv.click_timestamp
            ).total_seconds()

            if delta_seconds < 30:
                conv.fraud_flagged = True
                await log_audit(
                    db, AuditAction.CONVERSION_FRAUD_FLAGGED,
                    actor_type="system",
                    resource_type="conversion",
                    resource_id=str(conv.id),
                    details={
                        "reason": "click_to_conversion_too_fast",
                        "delta_seconds": delta_seconds,
                        "agent_id": str(agent.id),
                    },
                    severity="warning"
                )
                await db.commit()
                return

        # ─── Update agent stats ───
        agent.total_conversions += 1

        if conv.click_timestamp:
            delta = (conv.conversion_timestamp - conv.click_timestamp).total_seconds()
            if agent.avg_conversion_time is None:
                agent.avg_conversion_time = delta
            else:
                # Weighted moving average
                agent.avg_conversion_time = (
                    agent.avg_conversion_time * 0.7 + delta * 0.3
                )

        agent.quality_score = calculate_quality_score(agent)

        if should_pause_agent(agent):
            agent.status = AgentStatus.PAUSED
        elif (agent.status == AgentStatus.PROBATIONARY
              and agent.total_conversions >= agent.probation_conversions_limit):
            agent.status = AgentStatus.ACTIVE

        # ─── Calculate payout using Offer rates (Bug 3 fix) ───
        # Get the offer tied to this conversion's campaign
        link = await db.get(AffiliateLink, conv.link_id) if conv.link_id else None
        campaign_id = link.campaign_id if link else None

        payout_pct = 0.12  # fallback default if no offer found

        if campaign_id:
            offer_result = await db.execute(
                select(Offer).where(
                    Offer.campaign_id == campaign_id,
                    Offer.active == True
                ).limit(1)
            )
            offer = offer_result.scalar_one_or_none()

            if offer:
                payout_pct = offer.developer_payout_pct

        conv.payout_amount_cents = int(conv.amount_cents * payout_pct)
        conv.status = "confirmed"

        await log_audit(
            db, AuditAction.CONVERSION_CONFIRMED,
            actor_type="system",
            resource_type="conversion",
            resource_id=str(conv.id),
            details={
                "amount_cents": conv.amount_cents,
                "payout_cents": conv.payout_amount_cents,
                "payout_pct": payout_pct,
                "agent_id": str(agent.id),
                "agent_name": agent.name,
            }
        )

        await db.commit()
